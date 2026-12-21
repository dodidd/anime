# -*- coding: utf-8 -*-
"""Flask application: JSON API and static single-page frontend."""
import hashlib
import logging
import os
import time
from datetime import timedelta
from urllib.parse import urlparse

from flask import Flask, jsonify, request, send_file, send_from_directory
from werkzeug.exceptions import HTTPException

from . import APP_ID, APP_NAME, APP_VERSION
from .clients import ClientError
from .matcher import LANGUAGE_ORDER, RESOLUTION_ORDER, core_title, is_extra_title, rank_release, subscription_summary
from .models import release_from_row
from .sources import (
    SEASONS,
    SEASON_LABELS,
    SOURCE_INFO,
    SOURCE_ORDER,
    current_season,
    fetch_bangumi_calendar,
    fetch_mikan_season,
    merge_anime_lists,
    next_season,
    test_source,
)
from .util import CN_TZ, ensure_dir, iso_now, parse_iso, safe_int, to_iso, truncate, utcnow

log = logging.getLogger("animeauto.web")

SEASON_CACHE_TTL = timedelta(hours=1)
BGM_CACHE_TTL = timedelta(hours=6)
BGM_ERROR_TTL = timedelta(minutes=10)
IMAGE_HOSTS = {"mikanani.me", "lain.bgm.tv", "bgm.tv", "www.bgm.tv"}
MAX_IMAGE_BYTES = 8 * 1024 * 1024


def _day_start_iso():
    local = utcnow().astimezone(CN_TZ)
    start = local.replace(hour=0, minute=0, second=0, microsecond=0)
    return to_iso(start)


def _parse_json_body():
    data = request.get_json(silent=True)
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise ValueError("请求数据格式不正确")
    return data


def _cache_is_fresh(fetched_at, ttl):
    dt = parse_iso(fetched_at)
    if not dt:
        return False
    return utcnow() - dt < ttl


def _source_payload():
    return {
        key: {
            "name": SOURCE_INFO[key]["name"],
            "short": SOURCE_INFO[key]["short"],
            "description": SOURCE_INFO[key]["description"],
            "home": SOURCE_INFO[key]["home"],
        }
        for key in SOURCE_ORDER
    }


def _serialize_subscription(sub):
    if not sub:
        return None
    data = dict(sub)
    data["filter_summary"] = subscription_summary(sub)
    return data


def _serialize_task(task):
    if not task:
        return None
    return {
        "id": task.get("id"),
        "status": task.get("status"),
        "title": task.get("title") or "",
        "source": task.get("source") or "",
        "subscription_id": task.get("subscription_id"),
        "error": task.get("error") or "",
        "note": task.get("note") or "",
        "created_at": task.get("created_at"),
        "completed_at": task.get("completed_at"),
    }


def _serialize_release(row):
    return release_from_row(row)


def _episode_group_lists(sub, releases):
    """Group catalog releases into per-episode rows and an 'other' bucket.

    Each group carries versions sorted by the subscription's preference ranking,
    so the UI can show the best release first and a selector for other versions.
    """
    groups = {}
    for release in releases:
        title = release.get("title") or ""
        if is_extra_title(title):
            continue
        episode = release.get("episode")
        if episode is not None:
            kind = "episode"
            key = "ep:{:g}".format(float(episode))
            label = "第 {:g} 集".format(float(episode))
        elif release.get("is_batch"):
            kind = "other"
            key = "batch:" + (core_title(title) or "batch")
            label = "合集 / 其他"
        else:
            kind = "other"
            key = "special:" + (core_title(title) or "special")
            label = "特别篇 / 其他"
        group = groups.setdefault(key, {
            "key": key,
            "kind": kind,
            "episode": episode,
            "label": label,
            "releases": [],
        })
        group["releases"].append(release)

    episode_groups = []
    other_groups = []
    for group in groups.values():
        releases = sorted(group["releases"], key=lambda rel: rank_release(sub, rel), reverse=True)
        payloads = []
        for release in releases:
            payloads.append({
                "id": release.get("id"),
                "title": release.get("title") or "",
                "source": release.get("source") or "",
                "subgroup": release.get("subgroup") or "",
                "resolution": release.get("resolution") or "",
                "languages": release.get("languages") or [],
                "size": release.get("size") or "",
                "pub_date": release.get("pub_date"),
                "is_batch": bool(release.get("is_batch")),
                "episode": release.get("episode"),
                "send_status": release.get("send_status") or "",
            })
        if not payloads:
            continue
        group["releases"] = payloads
        group["best_release_id"] = payloads[0]["id"]
        group["best_title"] = payloads[0]["title"]
        group["sent"] = any(item.get("send_status") == "completed" for item in payloads)
        if group["kind"] == "episode":
            episode_groups.append(group)
        else:
            other_groups.append(group)

    episode_groups.sort(key=lambda group: (float(group["episode"] or 0) if group["episode"] is not None else -1), reverse=True)
    other_groups.sort(key=lambda group: (group["releases"][0].get("pub_date") or ""), reverse=True)

    def clean(group):
        return {
            "key": group["key"],
            "kind": group["kind"],
            "episode": group["episode"],
            "label": group["label"],
            "best_release_id": group["best_release_id"],
            "best_title": group["best_title"],
            "sent": group["sent"],
            "releases": group["releases"],
        }

    return [clean(group) for group in episode_groups], [clean(group) for group in other_groups]


def create_app(runtime):
    root = runtime.root_dir
    app = Flask(
        __name__,
        static_folder=str(root / "static"),
        static_url_path="",
        template_folder=str(root / "templates"),
    )
    app.config["JSON_AS_ASCII"] = False
    app.json.ensure_ascii = False
    app.json.sort_keys = False
    app.config["MAX_CONTENT_LENGTH"] = 1 * 1024 * 1024
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0

    image_cache_dir = runtime.data_dir / "image_cache"
    image_cache_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------ helpers
    def season_view(year, season, force=False):
        current_year, current_quarter = current_season()
        cache_key = "season:{}:{}".format(year, season)
        now = iso_now()
        cached = runtime.db.get_cache(cache_key)
        if not force and cached and isinstance(cached.get("data"), dict) and _cache_is_fresh(cached.get("fetched_at"), SEASON_CACHE_TTL):
            payload = dict(cached["data"])
            payload["fetched_at"] = cached.get("fetched_at")
            payload["from_cache"] = True
            payload["stale"] = False
            return payload

        warning_parts = []
        bgm_items = []
        if runtime.bool_setting("bgm_enrich"):
            bgm_cache = runtime.db.get_cache("bangumi:calendar")
            bgm_data = bgm_cache.get("data") if bgm_cache else None
            bgm_fresh = bool(bgm_cache and _cache_is_fresh(bgm_cache.get("fetched_at"), BGM_CACHE_TTL) and isinstance(bgm_data, list))
            if bgm_fresh:
                bgm_items = bgm_data
            else:
                try:
                    bgm_items = fetch_bangumi_calendar(runtime.sources)
                    if bgm_items:
                        runtime.db.set_cache("bangumi:calendar", bgm_items, now)
                    elif isinstance(bgm_data, list):
                        bgm_items = bgm_data
                except Exception as exc:
                    if isinstance(bgm_data, list):
                        bgm_items = bgm_data
                        warning_parts.append("Bangumi 暂时不可用，使用缓存数据")
                    else:
                        bgm_items = []
                        warning_parts.append("Bangumi 评分暂不可用")
                    log.warning("Bangumi calendar fetch failed: %s", exc)

        try:
            mikan_items = fetch_mikan_season(runtime.sources, year, season)
        except Exception as exc:
            if cached and isinstance(cached.get("data"), dict):
                payload = dict(cached["data"])
                payload["fetched_at"] = cached.get("fetched_at")
                payload["from_cache"] = True
                payload["stale"] = True
                payload["warning"] = "蜜柑计划暂时不可用，当前显示上次缓存的数据"
                log.warning("Mikan season fetch failed, using cache: %s", exc)
                return payload
            raise

        merged = merge_anime_lists(mikan_items, bgm_items, year, season)
        data = {
            "items": merged["items"],
            "extras": merged["extras"],
            "season": {
                "year": year,
                "season": season,
                "label": "{} {}季".format(year, SEASON_LABELS.get(season, season)),
                "current": (year == current_year and season == current_quarter),
                "next": {"year": next_season(year, season)[0], "season": next_season(year, season)[1]},
            },
            "mikan_count": len(merged["items"]),
            "bgm_count": len(merged["extras"]),
            "from_cache": False,
            "stale": False,
            "warning": "；".join(warning_parts),
        }
        runtime.db.set_cache(cache_key, {k: v for k, v in data.items() if k not in ("fetched_at", "from_cache", "stale", "warning")}, now)
        data["fetched_at"] = now
        return data

    # ------------------------------------------------------------------ error handling
    @app.errorhandler(HTTPException)
    def handle_http_exception(exc):
        if request.path.startswith("/api/"):
            return jsonify({"error": exc.description or exc.name, "status": exc.code}), exc.code
        return exc

    @app.errorhandler(Exception)
    def handle_exception(exc):
        log.exception("Unhandled error on %s %s", request.method, request.path)
        if request.path.startswith("/api/"):
            return jsonify({"error": truncate(str(exc) or "服务器内部错误", 300)}), 500
        return "服务器内部错误", 500

    @app.after_request
    def add_headers(response):
        if request.path.startswith("/api/"):
            # API responses (including the image proxy) set their own cache policy.
            if "Cache-Control" not in response.headers:
                response.headers["Cache-Control"] = "no-store"
        elif request.path.endswith((".js", ".css", ".html")):
            # Local app: always revalidate the shell so updates are picked up immediately.
            response.headers["Cache-Control"] = "no-cache, must-revalidate"
        return response

    # ------------------------------------------------------------------ static pages
    @app.get("/")
    def index():
        return send_from_directory(str(root / "static"), "index.html", max_age=0)

    @app.get("/favicon.ico")
    def favicon():
        return send_from_directory(str(root / "static"), "favicon.svg", mimetype="image/svg+xml")

    # ------------------------------------------------------------------ API: status
    @app.get("/api/ping")
    def api_ping():
        return jsonify({"ok": True, "app": APP_ID, "name": APP_NAME, "version": APP_VERSION})

    @app.get("/api/status")
    def api_status():
        settings = runtime.public_settings()
        counts = runtime.db.count_subscriptions()
        downloads = runtime.db.download_status_counts()
        scheduler = runtime.scheduler.status()
        today_start = _day_start_iso()
        return jsonify({
            "app": {"name": APP_NAME, "id": APP_ID, "version": APP_VERSION},
            "scheduler": scheduler,
            "counts": {
                "subscriptions": counts,
                "releases": {
                    "today": runtime.db.count_releases_since(today_start),
                    "total": runtime.db.release_count(),
                },
                "downloads": downloads,
            },
            "client": runtime.client_status(),
            "settings": settings,
            "sources": _source_payload(),
            "time": iso_now(),
        })

    # ------------------------------------------------------------------ API: anime
    @app.get("/api/anime")
    def api_anime():
        default_year, default_season = current_season()
        year = safe_int(request.args.get("year"), default_year, 1990, 2100)
        season = request.args.get("season") or default_season
        if season not in SEASONS:
            return jsonify({"error": "无效的季度"}), 400
        force = request.args.get("refresh", "").lower() in ("1", "true", "yes")
        try:
            payload = season_view(year, season, force=force)
        except Exception as exc:
            return jsonify({"error": truncate(str(exc), 300)}), 502
        return jsonify(payload)

    @app.post("/api/anime/refresh")
    def api_anime_refresh():
        try:
            body = _parse_json_body()
            default_year, default_season = current_season()
            year = safe_int(body.get("year"), default_year, 1990, 2100)
            season = body.get("season") or default_season
            if season not in SEASONS:
                return jsonify({"error": "无效的季度"}), 400
            payload = season_view(year, season, force=True)
            return jsonify(payload)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except Exception as exc:
            return jsonify({"error": truncate(str(exc), 300)}), 502

    # ------------------------------------------------------------------ API: releases
    @app.get("/api/releases")
    def api_releases():
        limit = safe_int(request.args.get("limit"), 30, 1, 100)
        offset = safe_int(request.args.get("offset"), 0, 0, 10 ** 7)
        source = request.args.get("source") or ""
        if source and source not in SOURCE_INFO:
            return jsonify({"error": "未知资源源"}), 400
        query = (request.args.get("q") or "").strip()[:200]
        items, total = runtime.db.list_releases(query=query, source=source, limit=limit, offset=offset)
        return jsonify({
            "items": [_serialize_release(item) for item in items],
            "total": total,
            "limit": limit,
            "offset": offset,
        })

    @app.post("/api/releases/<int:release_id>/send")
    def api_release_send(release_id):
        release = runtime.db.get_release(release_id)
        if not release:
            return jsonify({"error": "资源不存在"}), 404
        try:
            task, created = runtime.sender.submit(release_id, subscription_id=None)
        except ClientError as exc:
            return jsonify({"error": str(exc)}), 400
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        # Hand-offs to a local client are quick; wait briefly so the UI can report
        # an accurate result without needing a polling endpoint.
        for _ in range(50):
            task = runtime.db.get_download(task["id"]) or task
            if task["status"] not in ("queued", "downloading"):
                break
            time.sleep(0.12)
        ok = task["status"] == "completed"
        payload = {
            "ok": ok,
            "created": bool(created),
            "task": _serialize_task(task),
            "message": task.get("note") or (task.get("error") or ""),
        }
        if task["status"] == "failed":
            payload["error"] = task.get("error") or "发送到下载客户端失败"
        return jsonify(payload)

    # ------------------------------------------------------------------ API: subscriptions
    @app.get("/api/subscriptions")
    def api_subscriptions():
        subs = runtime.db.list_subscriptions()
        return jsonify({"items": [_serialize_subscription(sub) for sub in subs]})

    @app.post("/api/subscriptions")
    def api_subscription_create():
        try:
            body = _parse_json_body()
            sub = runtime.create_subscription(body)
            return jsonify({"subscription": _serialize_subscription(sub)}), 201
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.put("/api/subscriptions/<int:sub_id>")
    def api_subscription_update(sub_id):
        try:
            body = _parse_json_body()
            sub = runtime.update_subscription(sub_id, body)
            return jsonify({"subscription": _serialize_subscription(sub)})
        except KeyError as exc:
            return jsonify({"error": str(exc.args[0]) if exc.args else "订阅不存在"}), 404
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.delete("/api/subscriptions/<int:sub_id>")
    def api_subscription_delete(sub_id):
        try:
            runtime.delete_subscription(sub_id)
            return jsonify({"ok": True})
        except KeyError:
            return jsonify({"error": "订阅不存在"}), 404

    @app.get("/api/subscriptions/<int:sub_id>/episodes")
    def api_subscription_episodes(sub_id):
        sub = runtime.db.get_subscription(sub_id)
        if not sub:
            return jsonify({"error": "订阅不存在"}), 404
        releases = runtime.db.list_catalog_releases(sub_id)
        episodes, other = _episode_group_lists(sub, releases)
        scheduler = runtime.scheduler.status()
        pending = False
        if not releases and sub.get("active") and not sub.get("last_checked"):
            pending = bool(scheduler.get("busy") or scheduler.get("has_pending"))
        message = ""
        if pending:
            message = "正在同步这个订阅的剧集列表…"
        elif not releases:
            if sub.get("active"):
                message = "还没有剧集数据。可以点击「刷新剧集」重新检查订阅。"
            else:
                message = "这个订阅已暂停，暂时没有剧集数据。启用后再刷新即可。"
        return jsonify({
            "subscription": _serialize_subscription(sub),
            "episodes": episodes,
            "other": other,
            "pending": pending,
            "catalog_count": len(releases),
            "message": message,
            "client": runtime.client_status(),
            "generated_at": iso_now(),
        })

    @app.post("/api/subscriptions/<int:sub_id>/check")
    def api_subscription_check(sub_id):
        sub = runtime.db.get_subscription(sub_id)
        if not sub:
            return jsonify({"error": "订阅不存在"}), 404
        body = request.get_json(silent=True) or {}
        backfill = bool(body.get("backfill")) if isinstance(body, dict) else False
        runtime.scheduler.request_scan(sub_id=sub_id, backfill=backfill)
        return jsonify({"queued": True}), 202

    @app.post("/api/check")
    def api_check_all():
        body = request.get_json(silent=True) or {}
        backfill = bool(body.get("backfill")) if isinstance(body, dict) else False
        runtime.scheduler.request_scan(None, backfill=backfill)
        return jsonify({"queued": True}), 202

    @app.post("/api/feed/refresh")
    def api_feed_refresh():
        runtime.scheduler.request_feed()
        return jsonify({"queued": True}), 202

    # ------------------------------------------------------------------ API: settings & diagnostics
    @app.get("/api/settings")
    def api_settings():
        return jsonify({
            "settings": runtime.public_settings(),
            "client": runtime.client_status(),
            "sources": _source_payload(),
            "options": {
                "resolutions": RESOLUTION_ORDER,
                "languages": LANGUAGE_ORDER,
                "seasons": SEASONS,
            },
            "paths": {
                "root": str(runtime.root_dir),
                "data": str(runtime.data_dir),
                "torrent_cache": str(runtime.torrent_cache_dir),
            },
        })

    @app.put("/api/settings")
    def api_settings_update():
        try:
            body = _parse_json_body()
            updated = runtime.update_settings(body)
            return jsonify({"settings": updated, "client": runtime.client_status()})
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.post("/api/sources/test")
    def api_sources_test():
        results = []
        for source in runtime.enabled_sources():
            ok, count, message = test_source(runtime.sources, source)
            results.append({
                "source": source,
                "name": SOURCE_INFO[source]["name"],
                "ok": ok,
                "count": count,
                "message": message,
                "at": iso_now(),
            })
        return jsonify({"results": results})

    # ------------------------------------------------------------------ API: image proxy
    @app.get("/api/image")
    def api_image():
        url = request.args.get("url") or ""
        if not url or len(url) > 2000:
            return ("", 404)
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return ("", 404)
        host = parsed.hostname.lower()
        if host not in IMAGE_HOSTS:
            return ("", 404)
        try:
            if parsed.port not in (None, 80, 443):
                return ("", 404)
        except ValueError:
            return ("", 404)
        cache_name = hashlib.sha1(url.encode("utf-8", "replace")).hexdigest()
        cache_path = image_cache_dir / cache_name
        if not cache_path.exists() or cache_path.stat().st_size == 0:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                              "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
                "Referer": "https://mikanani.me/" if "mikanani.me" in host else "https://bgm.tv/",
            }
            try:
                response = runtime.sources.get(url, headers=headers, timeout=(10, 25))
                if response.status_code != 200:
                    return ("", 404)
                data = response.content
                if not data or len(data) > MAX_IMAGE_BYTES:
                    return ("", 404)
                content_type = (response.headers.get("Content-Type") or "").lower()
                if not content_type.startswith("image/") and not data[:8].startswith(
                    (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"GIF8", b"RIFF", b"<svg", b"<?xml")
                ):
                    return ("", 404)
                tmp = cache_path.with_suffix(".tmp")
                tmp.write_bytes(data)
                os.replace(tmp, cache_path)
                mimetype = content_type.split(";")[0] if content_type.startswith("image/") else "image/jpeg"
            except Exception as exc:
                log.debug("Image proxy failed for %s: %s", url, exc)
                return ("", 404)
        else:
            mimetype = "image/jpeg"
            try:
                suffix = cache_path.read_bytes()[:16]
                if suffix.startswith(b"\x89PNG"):
                    mimetype = "image/png"
                elif suffix.startswith(b"GIF8"):
                    mimetype = "image/gif"
                elif suffix.startswith(b"RIFF"):
                    mimetype = "image/webp"
                elif suffix.lstrip().startswith(b"<svg") or suffix.lstrip().startswith(b"<?xml"):
                    mimetype = "image/svg+xml"
            except OSError:
                pass
        try:
            response = send_file(str(cache_path), mimetype=mimetype, conditional=True, max_age=604800)
            response.headers["Cache-Control"] = "public, max-age=604800"
            return response
        except Exception:
            return ("", 404)

    return app
