# -*- coding: utf-8 -*-
"""Hand torrent releases to the configured download client (Thunder / BitComet)."""
import logging
import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import parse_qsl, quote, urlencode, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from .clients import ClientError, launch_client, resolve_client
from .util import (
    ensure_dir,
    hash_text,
    is_torrent_bytes,
    iso_now,
    resolve_under,
    safe_filename,
)

log = logging.getLogger("animeauto.sender")

REFERERS = {
    "mikan": "https://mikanani.me/",
    "dmhy": "https://www.dmhy.org/",
    "nyaa": "https://nyaa.si/",
}


class SendError(RuntimeError):
    pass


class ClientSender:
    def __init__(self, runtime):
        self.rt = runtime
        self._lock = threading.RLock()
        self._executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="anime-send")
        self._inflight = set()

    # ------------------------------------------------------------------ public API
    def submit(self, release_id, subscription_id=None, retry_failed=False):
        """Queue a release for handoff to the download client.

        Manual sends (subscription_id=None) always create a new task unless an
        identical manual task is still active. Automatic sends are de-duplicated
        per subscription + release.
        """
        release = self.rt.db.get_release(release_id)
        if not release:
            raise ValueError("资源不存在")

        # Fail fast with a clear message when no client is available.
        self.rt.resolve_client_checked()

        with self._lock:
            if subscription_id is None:
                existing = self.rt.db.find_download(release_id, None)
                if existing and existing["status"] in ("queued", "downloading"):
                    return existing, False
                try:
                    task = self.rt.db.create_download(
                        None, release_id, release["title"], release["source"], release["torrent_url"]
                    )
                except Exception:
                    existing = self.rt.db.find_download(release_id, None)
                    if existing:
                        return existing, False
                    raise
                self._enqueue(task["id"])
                return task, True

            existing = self.rt.db.find_download(release_id, subscription_id)
            if existing:
                if existing["status"] in ("queued", "downloading", "completed"):
                    return existing, False
                if existing["status"] == "failed":
                    if not retry_failed:
                        return existing, False
                    task = self.rt.db.update_download(existing["id"], {
                        "status": "queued",
                        "delivered": 0,
                        "error": "",
                        "note": "",
                        "completed_at": None,
                    })
                    self._enqueue(task["id"])
                    return task, True
            try:
                task = self.rt.db.create_download(
                    subscription_id, release_id, release["title"], release["source"], release["torrent_url"]
                )
            except Exception:
                existing = self.rt.db.find_download(release_id, subscription_id)
                if existing:
                    return existing, False
                raise
            self._enqueue(task["id"])
            return task, True

    def retry(self, download_id):
        with self._lock:
            task = self.rt.db.get_download(download_id)
            if not task:
                raise ValueError("发送任务不存在")
            if task["status"] in ("queued", "downloading"):
                return task
            if task["status"] == "completed":
                raise ValueError("该任务已经发送完成")
            task = self.rt.db.update_download(
                download_id,
                {"status": "queued", "delivered": 0, "error": "", "note": "", "completed_at": None},
            )
            self._enqueue(download_id)
            return task

    def shutdown(self):
        self._executor.shutdown(wait=False, cancel_futures=True)

    # ------------------------------------------------------------------ internals
    def _enqueue(self, download_id):
        with self._lock:
            if download_id in self._inflight:
                return
            self._inflight.add(download_id)
        self._executor.submit(self._run_guarded, download_id)

    def _run_guarded(self, download_id):
        try:
            self._run(download_id)
        except Exception as exc:  # pragma: no cover - last-resort guard
            log.exception("Unexpected sender failure for #%s", download_id)
            try:
                self.rt.db.update_download(
                    download_id,
                    {
                        "status": "failed",
                        "error": "内部错误: {}".format(str(exc)[:300]),
                        "completed_at": iso_now(),
                    },
                )
            except Exception:
                log.exception("Could not persist sender failure for #%s", download_id)
        finally:
            with self._lock:
                self._inflight.discard(download_id)

    def _run(self, download_id):
        task = self.rt.db.get_download(download_id)
        if not task:
            return
        if task["status"] == "completed":
            return
        self.rt.db.update_download(download_id, {
            "status": "downloading",
            "delivered": 0,
            "started_at": iso_now(),
            "error": "",
            "note": "",
        })
        try:
            client = self.rt.resolve_client_checked()
            release = self.rt.db.get_release(task["release_id"]) if task.get("release_id") else None
            if release is None:
                raise SendError("资源记录不存在，无法发送")
            target, kind, cache_path = self._prepare_target(release)
            launch_client(client, target, is_magnet=(kind == "magnet"))
            self.rt.db.update_download(download_id, {
                "status": "completed",
                "delivered": 1,
                "error": "",
                "note": "已发送到{}".format(client["name"]),
                "size_bytes": len(cache_path.read_bytes()) if cache_path else 0,
                "file_path": str(cache_path) if cache_path else "",
                "file_name": cache_path.name if cache_path else "",
                "completed_at": iso_now(),
            })
            log.info("Sent #%s to %s: %s", download_id, client["name"], task.get("title", "")[:120])
        except Exception as exc:
            message = _error_text(exc)
            log.warning("Send #%s failed: %s", download_id, message)
            self.rt.db.update_download(download_id, {
                "status": "failed",
                "error": message,
                "completed_at": iso_now(),
            })

    def _cache_dir(self):
        path = self.rt.data_dir / "torrent_cache"
        ensure_dir(path)
        return path

    def _prepare_target(self, release):
        """Return (target, kind, cache_path) where target is a magnet URI or .torrent path."""
        source = release.get("source") or ""
        torrent_url = (release.get("torrent_url") or "").strip()
        link = (release.get("link") or "").strip()
        title = release.get("title") or "torrent"

        if torrent_url.startswith("magnet:"):
            # DMHY's magnet links can carry dozens of trackers and exceed the Windows
            # command-line limit. Resolve the detail page to a real .torrent first and
            # hand the local file to the download client instead.
            if source == "dmhy" and link:
                resolved = self._resolve_dmhy_torrent(link)
                if resolved:
                    try:
                        return self._cache_torrent(resolved, source, title, release)
                    except SendError:
                        pass
            return _trim_magnet(torrent_url), "magnet", None
        if torrent_url.startswith("http"):
            return self._cache_torrent(torrent_url, source, title, release)

        if link:
            if source == "dmhy":
                resolved = self._resolve_dmhy_torrent(link)
                if resolved:
                    return self._cache_torrent(resolved, source, title, release)
            if link.lower().split("?")[0].endswith(".torrent"):
                return self._cache_torrent(link, source, title, release)
        raise SendError("该资源没有可用的磁力或种子地址")

    def _cache_torrent(self, url, source, title, release):
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Referer": REFERERS.get(source) or "https://mikanani.me/",
            "Accept": "*/*",
        }
        try:
            response = self.rt.sources.get(url, headers=headers, timeout=(12, 45))
        except requests.RequestException as exc:
            raise SendError("种子获取失败: {}".format(_error_text(exc)))
        if response.status_code != 200:
            raise SendError("种子获取失败: HTTP {}".format(response.status_code))
        data = response.content
        if not is_torrent_bytes(data):
            raise SendError("下载内容不是有效的种子文件（可能被站点拦截）")
        cache_dir = self._cache_dir()
        suffix = hash_text(release.get("guid") or url, 8)
        name = "{} [{}].torrent".format(
            safe_filename(title, max_len=95, default="torrent"), suffix
        )
        path = resolve_under(cache_dir, name)
        tmp = path.with_suffix(path.suffix + ".part")
        with open(tmp, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
        return str(path), "torrent", path

    def _resolve_dmhy_torrent(self, link):
        if link.startswith("http://share.dmhy.org"):
            link = "https://" + link[len("http://"):]
        if link.startswith("http://www.dmhy.org"):
            link = "https://" + link[len("http://"):]
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Referer": "https://www.dmhy.org/",
        }
        try:
            response = self.rt.sources.get(link, headers=headers, timeout=(12, 35))
        except requests.RequestException:
            return ""
        if response.status_code != 200:
            return ""
        soup = BeautifulSoup(response.text, "html.parser")
        candidates = []
        for anchor in soup.find_all("a", href=True):
            href = anchor.get("href", "").strip()
            if not href:
                continue
            absolute = urljoin(response.url, href)
            parsed = urlparse(absolute)
            if parsed.scheme not in ("http", "https"):
                continue
            host = (parsed.hostname or "").lower()
            if parsed.path.lower().endswith(".torrent") and (host == "dmhy.org" or host.endswith(".dmhy.org")):
                candidates.append(absolute)
        if not candidates:
            return ""
        for candidate in candidates:
            if "dl.dmhy.org" in candidate:
                return candidate
        return candidates[0]


def _trim_magnet(magnet, max_trackers=8):
    """Keep xt/dn and a handful of trackers; avoids over-long command lines."""
    try:
        parsed = urlparse(magnet)
        if parsed.scheme.lower() != "magnet":
            return magnet
        params = parse_qsl(parsed.query, keep_blank_values=True)
        xts = [(key, value) for key, value in params if key.lower() == "xt"]
        names = [(key, value) for key, value in params if key.lower() in ("dn", "so")]
        trackers = [(key, value) for key, value in params if key.lower() == "tr"]
        if not xts:
            return magnet
        kept = xts + names + trackers[:max_trackers]
        return "magnet:?" + urlencode(kept, quote_via=quote, safe=":")
    except Exception:
        return magnet


def _error_text(exc):
    if isinstance(exc, (ClientError, SendError)):
        text = str(exc)
    elif isinstance(exc, requests.RequestException):
        text = "网络请求失败: {}".format(str(exc))
    else:
        text = str(exc) or exc.__class__.__name__
    text = re.sub(r"https?://[^\s'\")\]]+", "<url>", text)
    return text[:500]
