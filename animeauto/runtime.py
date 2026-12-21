# -*- coding: utf-8 -*-
"""Application runtime object: settings, storage, sources, download client and scheduler."""
import json
import logging
import os
import re
from pathlib import Path

from .clients import client_status, detect_clients, resolve_client
from .matcher import LANGUAGE_ORDER, RESOLUTION_ORDER, split_keywords
from .store import Database
from .sources import SOURCE_INFO, SOURCE_ORDER, SourceClient
from .util import ensure_dir, json_loads, safe_int
from .sender import ClientSender
from .scheduler import Scheduler

log = logging.getLogger("animeauto")

DEFAULT_SETTINGS = {
    "scheduler_enabled": "1",
    "poll_interval_minutes": "15",
    "feed_refresh_minutes": "30",
    "auto_download": "1",
    "proxy_mode": "auto",
    "proxy_url": "",
    "enabled_sources": json.dumps(SOURCE_ORDER),
    "bgm_enrich": "1",
    "max_backfill_episodes": "24",
    "download_client": "auto",
    "client_path": "",
}

BOOL_SETTINGS = {"scheduler_enabled", "auto_download", "bgm_enrich"}
INT_SETTINGS = {
    "poll_interval_minutes": (1, 1440),
    "feed_refresh_minutes": (5, 1440),
    "max_backfill_episodes": (1, 200),
}


def _truthy(value):
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("1", "true", "yes", "on", "是")


class Runtime:
    def __init__(self, root_dir, data_dir=None):
        self.root_dir = Path(root_dir).resolve()
        self.data_dir = ensure_dir(Path(data_dir).resolve() if data_dir else (self.root_dir / "data"))
        self.torrent_cache_dir = ensure_dir(self.data_dir / "torrent_cache")
        self.db = Database(self.data_dir / "animeauto.db")
        # Interrupted tasks from a previous process cannot resume; surface them instead.
        self.db.reset_stale_downloads()
        self._settings = {}
        self._reload_settings()
        self.sources = SourceClient(self._settings.get("proxy_mode", "auto"), self._settings.get("proxy_url", ""))
        self.sender = ClientSender(self)
        self.scheduler = Scheduler(self)
        log.info("Runtime initialized: data=%s", self.data_dir)

    # ------------------------------------------------------------------ settings helpers
    def _reload_settings(self):
        merged = dict(DEFAULT_SETTINGS)
        merged.update(self.db.all_settings())
        self._settings = merged

    def get_settings(self):
        return dict(self._settings)

    def setting(self, key, default=None):
        return self._settings.get(key, DEFAULT_SETTINGS.get(key, default))

    def bool_setting(self, key):
        return _truthy(self._settings.get(key, DEFAULT_SETTINGS.get(key, "0")))

    def int_setting(self, key):
        low, high = INT_SETTINGS.get(key, (0, 10 ** 9))
        return safe_int(self._settings.get(key), safe_int(DEFAULT_SETTINGS.get(key), low, low, high), low, high)

    def enabled_sources(self):
        raw = self._settings.get("enabled_sources", "[]")
        parsed = json_loads(raw, [])
        if not isinstance(parsed, list):
            parsed = []
        result = []
        for source in parsed:
            if source in SOURCE_INFO and source not in result:
                result.append(source)
        return result

    def detect_download_clients(self):
        return detect_clients()

    def client_status(self):
        return client_status(self.get_settings())

    def resolve_client_checked(self):
        """Return the active client or raise ClientError with a user-facing message."""
        return resolve_client(self.get_settings())

    def public_settings(self):
        data = {}
        for key in DEFAULT_SETTINGS:
            if key in BOOL_SETTINGS:
                data[key] = self.bool_setting(key)
            elif key in INT_SETTINGS:
                data[key] = self.int_setting(key)
            elif key == "enabled_sources":
                data[key] = self.enabled_sources()
            else:
                data[key] = self._settings.get(key, DEFAULT_SETTINGS[key])
        data["proxy_label"] = self.sources.proxy_label()
        return data

    def update_settings(self, updates):
        """Validate and persist settings. Raises ValueError with a user-facing message."""
        if not isinstance(updates, dict):
            raise ValueError("设置数据格式不正确")
        old_settings = dict(self._settings)
        changed = {}

        for key in ("scheduler_enabled", "auto_download", "bgm_enrich"):
            if key in updates:
                changed[key] = "1" if _truthy(updates[key]) else "0"
        for key, (low, high) in INT_SETTINGS.items():
            if key in updates:
                try:
                    value = int(updates[key])
                except (TypeError, ValueError):
                    raise ValueError("{} 需为整数".format(key))
                if value < low or value > high:
                    raise ValueError("参数 {} 需在 {}–{} 之间".format(key, low, high))
                changed[key] = str(value)
        if "enabled_sources" in updates:
            raw = updates["enabled_sources"]
            if not isinstance(raw, list):
                raise ValueError("资源源格式不正确")
            selected = []
            for source in SOURCE_ORDER:
                if source in raw:
                    selected.append(source)
            if not selected:
                raise ValueError("至少保留一个启用的资源源")
            changed["enabled_sources"] = json.dumps(selected, ensure_ascii=False)
        if "proxy_mode" in updates:
            mode = str(updates["proxy_mode"] or "auto")
            if mode not in ("auto", "direct", "custom"):
                raise ValueError("代理模式无效")
            changed["proxy_mode"] = mode
        if "proxy_url" in updates:
            changed["proxy_url"] = str(updates["proxy_url"] or "").strip()
        if "download_client" in updates:
            client_key = str(updates["download_client"] or "auto").strip()
            if client_key not in ("auto", "thunder", "bitcomet"):
                raise ValueError("下载客户端选项无效")
            changed["download_client"] = client_key
        if "client_path" in updates:
            raw = str(updates["client_path"] or "").strip()
            if raw:
                path = Path(os.path.expandvars(os.path.expanduser(raw)))
                try:
                    path = path.resolve()
                except OSError as exc:
                    raise ValueError("客户端程序路径无效: {}".format(exc))
                if not path.is_file():
                    raise ValueError("客户端程序路径不存在: {}".format(path))
                changed["client_path"] = str(path)
            else:
                changed["client_path"] = ""

        # Validate effective proxy settings before persisting anything.
        effective_mode = changed.get("proxy_mode", self._settings.get("proxy_mode", "auto"))
        effective_url = changed.get("proxy_url", self._settings.get("proxy_url", ""))
        if effective_mode == "custom":
            try:
                SourceClient._normalize_proxy_url(effective_url)
            except ValueError:
                raise
            if not str(effective_url or "").strip():
                raise ValueError("使用自定义代理时需要填写代理地址")

        if not changed:
            return self.public_settings()

        self.db.set_settings(changed)
        self._reload_settings()
        actual_changes = {key: value for key, value in changed.items() if old_settings.get(key) != value}
        try:
            self.sources.configure(self._settings.get("proxy_mode", "auto"), self._settings.get("proxy_url", ""))
        except ValueError:
            # Should be unreachable after validation; keep settings consistent.
            raise
        if hasattr(self, "scheduler") and actual_changes:
            self.scheduler.on_settings_changed(actual_changes)
        log.info("Settings updated: %s", ", ".join(sorted(changed.keys())))
        return self.public_settings()

    # ------------------------------------------------------------------ subscriptions
    @staticmethod
    def _clean_bool(value, default=True):
        if value is None:
            return default
        return 1 if _truthy(value) else 0

    def validate_subscription(self, payload, existing=None, partial=False):
        """Return a clean payload for Database.create/update_subscription."""
        payload = payload or {}
        existing = existing or {}
        data = {}

        def pick(key, fallback=""):
            if key in payload:
                return payload[key]
            if key in existing:
                return existing[key]
            return fallback

        title = str(pick("title", "") or "").strip()
        keyword = str(pick("keyword", "") or "").strip()
        mikan_id = str(pick("mikan_id", "") or "").strip()
        cover = str(pick("cover", "") or "").strip()

        if "title" in payload or not existing:
            data["title"] = title
        if "keyword" in payload or not existing:
            data["keyword"] = keyword
        if "mikan_id" in payload or not existing:
            data["mikan_id"] = mikan_id
        if "cover" in payload or not existing:
            data["cover"] = cover

        effective_title = data.get("title", existing.get("title", ""))
        effective_keyword = data.get("keyword", existing.get("keyword", ""))
        effective_mikan = data.get("mikan_id", existing.get("mikan_id", ""))
        if not effective_title:
            raise ValueError("请填写订阅标题")
        if len(effective_title) > 200:
            raise ValueError("订阅标题过长")
        if len(effective_keyword) > 1000:
            raise ValueError("关键词过长")
        if effective_mikan and not re.fullmatch(r"\d{1,12}", str(effective_mikan)):
            raise ValueError("蜜柑条目 ID 应为数字")
        if not effective_mikan and not effective_keyword:
            raise ValueError("关键词订阅至少填写一个关键词")
        if len(cover) > 2000 or (cover and not (cover.startswith("http://") or cover.startswith("https://"))):
            raise ValueError("封面地址无效")

        # Source selection
        if "sources" in payload or not existing:
            raw_sources = pick("sources", ["mikan"])
            if isinstance(raw_sources, str):
                raw_sources = [s.strip() for s in raw_sources.split(",") if s.strip()]
            if not isinstance(raw_sources, list):
                raw_sources = []
            selected = [s for s in SOURCE_ORDER if s in raw_sources]
            if not selected:
                raise ValueError("请至少选择一个资源来源")
            enabled = self.enabled_sources()
            if enabled and not any(s in enabled for s in selected):
                raise ValueError("所选资源来源均已在设置中停用")
            data["sources"] = selected

        # Filters
        if "resolutions" in payload or not existing:
            raw = pick("resolutions", ["1080p", "4K"])
            if not isinstance(raw, list):
                raw = []
            data["resolutions"] = [r for r in RESOLUTION_ORDER if r in raw]
        if "languages" in payload or not existing:
            raw = pick("languages", ["简体", "繁体", "双语"])
            if not isinstance(raw, list):
                raw = []
            data["languages"] = [l for l in LANGUAGE_ORDER if l in raw]
        if "preferred_groups" in payload or not existing:
            data["preferred_groups"] = split_keywords(pick("preferred_groups", []))[:30]
        if "exclude_keywords" in payload or not existing:
            data["exclude_keywords"] = split_keywords(pick("exclude_keywords", []))[:30]

        bool_defaults = {
            "auto_download": True,
            "active": True,
            "one_per_episode": True,
            "allow_batch": False,
            "backfill": True,
        }
        for key, default in bool_defaults.items():
            if key in payload or not existing:
                data[key] = self._clean_bool(pick(key, default), default)
        # `backfill` only acts on creation, but preserving it is harmless.
        return data

    def create_subscription(self, payload):
        data = self.validate_subscription(payload)
        if data.get("mikan_id"):
            duplicate = self.db.find_subscription_by_mikan_id(data["mikan_id"])
            if duplicate:
                raise ValueError("这部番剧已经在订阅列表中（《{}》），可直接编辑原订阅".format(duplicate["title"]))
        data["active"] = 1
        sub = self.db.create_subscription(data)
        log.info("Subscription created: #%s %s", sub["id"], sub["title"])
        self.scheduler.request_scan(sub_id=sub["id"])
        return sub

    def update_subscription(self, sub_id, payload):
        existing = self.db.get_subscription(sub_id)
        if not existing:
            raise KeyError("订阅不存在")
        data = self.validate_subscription(payload, existing=existing, partial=True)
        new_mikan_id = str(data.get("mikan_id", existing.get("mikan_id") or ""))
        mikan_changed = new_mikan_id != str(existing.get("mikan_id") or "")
        keyword_changed = "keyword" in data and str(data.get("keyword") or "") != str(existing.get("keyword") or "")
        sources_changed = "sources" in data and list(data.get("sources") or []) != list(existing.get("sources") or [])
        # Prevent moving a subscription onto another subscription's Mikan entry.
        if new_mikan_id and mikan_changed:
            duplicate = self.db.find_subscription_by_mikan_id(new_mikan_id)
            if duplicate and int(duplicate["id"]) != int(sub_id):
                raise ValueError("另一条订阅已经关联了这个蜜柑条目（《{}》），请先检查重复".format(duplicate["title"]))
            # A new Mikan RSS may contain episodes this subscription has never seen.
            data["backfill_done"] = 0
        # backfill_done is otherwise controlled by the scheduler, not by the edit form.
        sub = self.db.update_subscription(sub_id, data)
        if mikan_changed:
            self.db.clear_subscription_catalog(sub_id)
            self.db.clear_subscription_claims(sub_id)
        elif keyword_changed or sources_changed:
            self.db.clear_subscription_catalog(sub_id)
        log.info("Subscription updated: #%s %s", sub_id, sub.get("title"))
        if sub and sub.get("active"):
            self.scheduler.request_scan(sub_id=sub_id)
        return sub

    def delete_subscription(self, sub_id):
        existing = self.db.get_subscription(sub_id)
        if not existing:
            raise KeyError("订阅不存在")
        self.db.delete_subscription(sub_id)
        log.info("Subscription deleted: #%s %s", sub_id, existing.get("title"))
        return True
