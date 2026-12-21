# -*- coding: utf-8 -*-
"""SQLite persistence layer.

All methods are short and guarded by a re-entrant lock around one connection.
The scheduler, Flask request threads and sender workers share this store.
"""
import json
import sqlite3
import threading
from pathlib import Path

from .models import (
    download_from_row,
    normalize_release_payload,
    release_from_row,
    subscription_from_row,
)
from .util import iso_now, json_loads, utcnow

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS subscriptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    keyword TEXT NOT NULL DEFAULT '',
    mikan_id TEXT NOT NULL DEFAULT '',
    cover TEXT NOT NULL DEFAULT '',
    sources TEXT NOT NULL DEFAULT '["mikan"]',
    resolutions TEXT NOT NULL DEFAULT '["1080p","4K"]',
    languages TEXT NOT NULL DEFAULT '["简体","繁体","双语"]',
    preferred_groups TEXT NOT NULL DEFAULT '[]',
    exclude_keywords TEXT NOT NULL DEFAULT '[]',
    auto_download INTEGER NOT NULL DEFAULT 1,
    active INTEGER NOT NULL DEFAULT 1,
    one_per_episode INTEGER NOT NULL DEFAULT 1,
    allow_batch INTEGER NOT NULL DEFAULT 0,
    backfill INTEGER NOT NULL DEFAULT 1,
    backfill_done INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    last_checked TEXT,
    last_match_at TEXT,
    last_error TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS releases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    guid TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    link TEXT NOT NULL DEFAULT '',
    torrent_url TEXT NOT NULL DEFAULT '',
    pub_date TEXT,
    fetched_at TEXT NOT NULL,
    anime_title TEXT NOT NULL DEFAULT '',
    mikan_id TEXT NOT NULL DEFAULT '',
    episode REAL,
    subgroup TEXT NOT NULL DEFAULT '',
    resolution TEXT NOT NULL DEFAULT '',
    languages TEXT NOT NULL DEFAULT '[]',
    size TEXT NOT NULL DEFAULT '',
    is_batch INTEGER NOT NULL DEFAULT 0,
    feed_visible INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_releases_pub ON releases(feed_visible, pub_date DESC);
CREATE INDEX IF NOT EXISTS idx_releases_source ON releases(source, feed_visible);
CREATE INDEX IF NOT EXISTS idx_releases_mikan ON releases(mikan_id);

CREATE TABLE IF NOT EXISTS subscription_releases (
    subscription_id INTEGER NOT NULL REFERENCES subscriptions(id) ON DELETE CASCADE,
    release_id INTEGER NOT NULL REFERENCES releases(id) ON DELETE CASCADE,
    matched_at TEXT NOT NULL,
    downloaded INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (subscription_id, release_id)
);

CREATE TABLE IF NOT EXISTS subscription_catalog (
    subscription_id INTEGER NOT NULL REFERENCES subscriptions(id) ON DELETE CASCADE,
    release_id INTEGER NOT NULL REFERENCES releases(id) ON DELETE CASCADE,
    seen_at TEXT NOT NULL,
    PRIMARY KEY (subscription_id, release_id)
);
CREATE INDEX IF NOT EXISTS idx_catalog_sub ON subscription_catalog(subscription_id);

CREATE TABLE IF NOT EXISTS subscription_episodes (
    subscription_id INTEGER NOT NULL REFERENCES subscriptions(id) ON DELETE CASCADE,
    episode_key TEXT NOT NULL,
    episode REAL,
    release_id INTEGER,
    created_at TEXT NOT NULL,
    PRIMARY KEY (subscription_id, episode_key)
);

CREATE TABLE IF NOT EXISTS downloads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subscription_id INTEGER REFERENCES subscriptions(id) ON DELETE SET NULL,
    release_id INTEGER REFERENCES releases(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT '',
    torrent_url TEXT NOT NULL DEFAULT '',
    file_path TEXT NOT NULL DEFAULT '',
    file_name TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','downloading','completed','failed')),
    delivered INTEGER NOT NULL DEFAULT 0,
    error TEXT NOT NULL DEFAULT '',
    note TEXT NOT NULL DEFAULT '',
    size_bytes INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    started_at TEXT,
    completed_at TEXT,
    UNIQUE (subscription_id, release_id)
);
CREATE INDEX IF NOT EXISTS idx_downloads_created ON downloads(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_downloads_status ON downloads(status);
CREATE INDEX IF NOT EXISTS idx_downloads_release ON downloads(release_id);

CREATE TABLE IF NOT EXISTS cache (
    key TEXT PRIMARY KEY,
    data TEXT NOT NULL,
    fetched_at TEXT NOT NULL
);
"""

SUB_CREATE_FIELDS = [
    "title", "keyword", "mikan_id", "cover", "sources", "resolutions", "languages",
    "preferred_groups", "exclude_keywords", "auto_download", "active", "one_per_episode",
    "allow_batch", "backfill",
]
SUB_UPDATE_FIELDS = SUB_CREATE_FIELDS + [
    "backfill_done", "last_checked", "last_match_at", "last_error",
]
SUB_JSON_FIELDS = {"sources", "resolutions", "languages", "preferred_groups", "exclude_keywords"}
SUB_BOOL_FIELDS = {"auto_download", "active", "one_per_episode", "allow_batch", "backfill", "backfill_done"}

SUB_DEFAULTS = {
    "title": "",
    "keyword": "",
    "mikan_id": "",
    "cover": "",
    "sources": ["mikan"],
    "resolutions": ["1080p", "4K"],
    "languages": ["简体", "繁体", "双语"],
    "preferred_groups": [],
    "exclude_keywords": [],
    "auto_download": 1,
    "active": 1,
    "one_per_episode": 1,
    "allow_batch": 0,
    "backfill": 1,
}

DOWNLOAD_UPDATE_FIELDS = {
    "status", "error", "size_bytes", "file_path", "file_name", "started_at", "completed_at",
    "note", "torrent_url", "title", "delivered",
}


def _like_escape(value):
    return str(value).replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class Database:
    def __init__(self, path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False, timeout=30.0)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._conn.execute("PRAGMA busy_timeout=30000")
        self._conn.executescript(SCHEMA)
        self._migrate()
        self._conn.commit()

    def _migrate(self):
        # v1.0 saved .torrent files locally; v1.1 hands tasks to a download client.
        # `delivered` distinguishes real client handoffs from legacy local files so
        # old rows are not shown as already sent in the episode list.
        columns = {row[1] for row in self._conn.execute("PRAGMA table_info(downloads)")}
        if "delivered" not in columns:
            self._conn.execute("ALTER TABLE downloads ADD COLUMN delivered INTEGER NOT NULL DEFAULT 0")

    def close(self):
        with self._lock:
            try:
                self._conn.close()
            except Exception:
                pass

    # ------------------------------------------------------------------ settings
    def all_settings(self):
        with self._lock:
            rows = self._conn.execute("SELECT key, value FROM settings").fetchall()
        return {row["key"]: row["value"] for row in rows}

    def get_setting(self, key, default=None):
        with self._lock:
            row = self._conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

    def set_setting(self, key, value):
        self.set_settings({key: value})

    def set_settings(self, mapping):
        if not mapping:
            return
        with self._lock:
            with self._conn:
                for key, value in mapping.items():
                    if value is None:
                        self._conn.execute("DELETE FROM settings WHERE key=?", (key,))
                    else:
                        self._conn.execute(
                            "INSERT INTO settings (key, value) VALUES (?, ?) "
                            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                            (str(key), str(value)),
                        )

    # ------------------------------------------------------------------ subscriptions
    def _ready_sub_payload(self, data, *, updating=False):
        payload = {}
        for key, value in data.items():
            if key not in (SUB_UPDATE_FIELDS if updating else SUB_CREATE_FIELDS):
                continue
            if key in SUB_JSON_FIELDS:
                if isinstance(value, str):
                    parsed = json_loads(value, [])
                    value = parsed if isinstance(parsed, list) else []
                payload[key] = json.dumps(list(value or []), ensure_ascii=False)
            elif key in SUB_BOOL_FIELDS:
                payload[key] = 1 if value else 0
            elif value is None and key in ("last_checked", "last_match_at"):
                payload[key] = None
            else:
                payload[key] = "" if value is None else str(value)
        return payload

    def create_subscription(self, data):
        payload = self._ready_sub_payload(data)
        for key, value in SUB_DEFAULTS.items():
            if key not in payload:
                if key in SUB_JSON_FIELDS:
                    payload[key] = json.dumps(value, ensure_ascii=False)
                else:
                    payload[key] = value
        now = iso_now()
        payload.setdefault("backfill", 1)
        payload["created_at"] = now
        payload["updated_at"] = now
        columns = ", ".join(payload.keys())
        placeholders = ", ".join(["?"] * len(payload))
        with self._lock:
            with self._conn:
                cursor = self._conn.execute(
                    "INSERT INTO subscriptions ({}) VALUES ({})".format(columns, placeholders),
                    list(payload.values()),
                )
                new_id = cursor.lastrowid
        return self.get_subscription(new_id)

    def update_subscription(self, sub_id, data):
        payload = self._ready_sub_payload(data, updating=True)
        payload.pop("created_at", None)
        if not payload:
            return self.get_subscription(sub_id)
        payload["updated_at"] = iso_now()
        assignments = ", ".join("{} = ?".format(key) for key in payload)
        values = list(payload.values()) + [int(sub_id)]
        with self._lock:
            with self._conn:
                self._conn.execute("UPDATE subscriptions SET {} WHERE id = ?".format(assignments), values)
        return self.get_subscription(sub_id)

    _SUB_SELECT = """
        SELECT s.*,
            (SELECT COUNT(*) FROM subscription_releases sr WHERE sr.subscription_id = s.id) AS matched_count,
            (SELECT COUNT(*) FROM subscription_releases sr WHERE sr.subscription_id = s.id AND sr.downloaded = 1) AS handled_count,
            (SELECT COUNT(DISTINCT d.release_id) FROM downloads d
                JOIN subscription_catalog c ON c.release_id = d.release_id
                WHERE c.subscription_id = s.id AND d.status = 'completed' AND d.delivered = 1) AS downloaded_count,
            (SELECT COUNT(*) FROM downloads d WHERE d.subscription_id = s.id AND d.status = 'failed') AS failed_count,
            (SELECT COUNT(*) FROM downloads d WHERE d.subscription_id = s.id AND d.status IN ('queued','downloading')) AS pending_count
        FROM subscriptions s
    """

    def get_subscription(self, sub_id):
        with self._lock:
            row = self._conn.execute(self._SUB_SELECT + " WHERE s.id = ?", (int(sub_id),)).fetchone()
        return subscription_from_row(row)

    def find_subscription_by_mikan_id(self, mikan_id):
        if not mikan_id:
            return None
        with self._lock:
            row = self._conn.execute(self._SUB_SELECT + " WHERE s.mikan_id = ? LIMIT 1", (str(mikan_id),)).fetchone()
        return subscription_from_row(row)

    def list_subscriptions(self):
        with self._lock:
            rows = self._conn.execute(self._SUB_SELECT + " ORDER BY s.active DESC, s.id DESC").fetchall()
        return [subscription_from_row(row) for row in rows]

    def list_active_subscriptions(self):
        with self._lock:
            rows = self._conn.execute(
                self._SUB_SELECT + " WHERE s.active = 1 ORDER BY s.id ASC"
            ).fetchall()
        return [subscription_from_row(row) for row in rows]

    def delete_subscription(self, sub_id):
        with self._lock:
            with self._conn:
                cursor = self._conn.execute("DELETE FROM subscriptions WHERE id = ?", (int(sub_id),))
                return cursor.rowcount > 0

    def subscription_used_groups(self, sub_id):
        with self._lock:
            rows = self._conn.execute(
                "SELECT DISTINCT r.subgroup FROM downloads d JOIN releases r ON r.id = d.release_id "
                "WHERE d.subscription_id = ? AND d.status IN ('queued','downloading','completed') "
                "AND r.subgroup != ''",
                (int(sub_id),),
            ).fetchall()
        return [row["subgroup"] for row in rows]

    def episode_claimed(self, sub_id, episode_key):
        with self._lock:
            row = self._conn.execute(
                "SELECT 1 FROM subscription_episodes WHERE subscription_id = ? AND episode_key = ?",
                (int(sub_id), episode_key),
            ).fetchone()
        return row is not None

    def claim_episode(self, sub_id, episode_key, episode, release_id):
        with self._lock:
            with self._conn:
                cursor = self._conn.execute(
                    "INSERT OR IGNORE INTO subscription_episodes "
                    "(subscription_id, episode_key, episode, release_id, created_at) VALUES (?, ?, ?, ?, ?)",
                    (int(sub_id), episode_key, episode, release_id, iso_now()),
                )
                return cursor.rowcount > 0

    def record_subscription_release(self, sub_id, release_id, downloaded=False):
        with self._lock:
            with self._conn:
                cursor = self._conn.execute(
                    "INSERT OR IGNORE INTO subscription_releases "
                    "(subscription_id, release_id, matched_at, downloaded) VALUES (?, ?, ?, ?)",
                    (int(sub_id), int(release_id), iso_now(), 1 if downloaded else 0),
                )
                return cursor.rowcount > 0

    def mark_subscription_release_downloaded(self, sub_id, release_id):
        with self._lock:
            with self._conn:
                self._conn.execute(
                    "UPDATE subscription_releases SET downloaded = 1 "
                    "WHERE subscription_id = ? AND release_id = ?",
                    (int(sub_id), int(release_id)),
                )

    def record_catalog_releases(self, sub_id, release_ids):
        """Remember every release fetched for a subscription so its episode list can be browsed."""
        ids = [int(rid) for rid in (release_ids or []) if rid is not None]
        if not ids:
            return 0
        now = iso_now()
        with self._lock:
            with self._conn:
                self._conn.executemany(
                    "INSERT INTO subscription_catalog (subscription_id, release_id, seen_at) VALUES (?, ?, ?) "
                    "ON CONFLICT(subscription_id, release_id) DO UPDATE SET seen_at = excluded.seen_at",
                    [(int(sub_id), rid, now) for rid in ids],
                )
        return len(ids)

    def catalog_count(self, sub_id):
        with self._lock:
            row = self._conn.execute(
                "SELECT COUNT(*) AS n FROM subscription_catalog WHERE subscription_id = ?",
                (int(sub_id),),
            ).fetchone()
        return row["n"]

    def list_catalog_releases(self, sub_id):
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT r.*,
                    (SELECT d.status FROM downloads d WHERE d.release_id = r.id
                        AND (d.status != 'completed' OR d.delivered = 1)
                        ORDER BY CASE d.status WHEN 'completed' THEN 0 WHEN 'downloading' THEN 1
                            WHEN 'queued' THEN 1 ELSE 2 END, d.id DESC LIMIT 1) AS send_status
                FROM subscription_catalog c JOIN releases r ON r.id = c.release_id
                WHERE c.subscription_id = ?
                ORDER BY COALESCE(r.pub_date, r.fetched_at) DESC, r.id DESC
                """,
                (int(sub_id),),
            ).fetchall()
        return [release_from_row(row) for row in rows]

    def clear_subscription_catalog(self, sub_id):
        with self._lock:
            with self._conn:
                self._conn.execute("DELETE FROM subscription_catalog WHERE subscription_id = ?", (int(sub_id),))

    def clear_subscription_claims(self, sub_id):
        with self._lock:
            with self._conn:
                self._conn.execute("DELETE FROM subscription_episodes WHERE subscription_id = ?", (int(sub_id),))

    def subscription_release_downloaded(self, sub_id, release_id):
        with self._lock:
            row = self._conn.execute(
                "SELECT downloaded FROM subscription_releases WHERE subscription_id = ? AND release_id = ?",
                (int(sub_id), int(release_id)),
            ).fetchone()
        return bool(row and row["downloaded"])

    # ------------------------------------------------------------------ releases
    def upsert_release(self, release):
        data = normalize_release_payload(release)
        if not data.get("source") or not data.get("guid") or not data.get("title"):
            raise ValueError("release 缺少 source/guid/title")
        data["fetched_at"] = data.get("fetched_at") or iso_now()
        with self._lock:
            with self._conn:
                self._conn.execute(
                    """
                    INSERT INTO releases
                        (source, guid, title, link, torrent_url, pub_date, fetched_at, anime_title,
                         mikan_id, episode, subgroup, resolution, languages, size, is_batch, feed_visible)
                    VALUES
                        (:source, :guid, :title, :link, :torrent_url, :pub_date, :fetched_at, :anime_title,
                         :mikan_id, :episode, :subgroup, :resolution, :languages, :size, :is_batch, :feed_visible)
                    ON CONFLICT(guid) DO UPDATE SET
                        title = excluded.title,
                        link = CASE WHEN excluded.link != '' THEN excluded.link ELSE releases.link END,
                        torrent_url = CASE WHEN excluded.torrent_url != '' THEN excluded.torrent_url ELSE releases.torrent_url END,
                        pub_date = COALESCE(excluded.pub_date, releases.pub_date),
                        fetched_at = excluded.fetched_at,
                        anime_title = CASE WHEN excluded.anime_title != '' THEN excluded.anime_title ELSE releases.anime_title END,
                        mikan_id = CASE WHEN excluded.mikan_id != '' THEN excluded.mikan_id ELSE releases.mikan_id END,
                        episode = COALESCE(excluded.episode, releases.episode),
                        subgroup = CASE WHEN excluded.subgroup != '' THEN excluded.subgroup ELSE releases.subgroup END,
                        resolution = CASE WHEN excluded.resolution != '' THEN excluded.resolution ELSE releases.resolution END,
                        languages = CASE WHEN excluded.languages != '[]' THEN excluded.languages ELSE releases.languages END,
                        size = CASE WHEN excluded.size != '' THEN excluded.size ELSE releases.size END,
                        is_batch = excluded.is_batch,
                        feed_visible = CASE WHEN excluded.feed_visible = 1 THEN 1 ELSE releases.feed_visible END
                    """,
                    data,
                )
            row = self._conn.execute("SELECT id FROM releases WHERE guid = ?", (data["guid"],)).fetchone()
        return row["id"] if row else None

    def get_release(self, release_id):
        with self._lock:
            row = self._conn.execute("SELECT * FROM releases WHERE id = ?", (int(release_id),)).fetchone()
        return release_from_row(row)

    _RELEASE_SELECT = """
        SELECT r.*,
            (SELECT d.id FROM downloads d WHERE d.release_id = r.id
                AND (d.status != 'completed' OR d.delivered = 1)
                ORDER BY CASE d.status WHEN 'completed' THEN 0 WHEN 'downloading' THEN 1
                    WHEN 'queued' THEN 1 ELSE 2 END, d.id DESC LIMIT 1) AS download_id,
            (SELECT d.status FROM downloads d WHERE d.release_id = r.id
                AND (d.status != 'completed' OR d.delivered = 1)
                ORDER BY CASE d.status WHEN 'completed' THEN 0 WHEN 'downloading' THEN 1
                    WHEN 'queued' THEN 1 ELSE 2 END, d.id DESC LIMIT 1) AS download_status
        FROM releases r
    """

    def list_releases(self, query="", source="", limit=30, offset=0, feed_only=True):
        limit = max(1, min(int(limit or 30), 200))
        offset = max(0, int(offset or 0))
        conditions = []
        params = []
        if feed_only:
            conditions.append("r.feed_visible = 1")
        if source:
            conditions.append("r.source = ?")
            params.append(source)
        if query:
            pattern = "%" + _like_escape(query) + "%"
            conditions.append(
                "(r.title LIKE ? ESCAPE '\\' OR r.subgroup LIKE ? ESCAPE '\\' OR r.anime_title LIKE ? ESCAPE '\\')"
            )
            params.extend([pattern, pattern, pattern])
        where = (" WHERE " + " AND ".join(conditions)) if conditions else ""
        with self._lock:
            total = self._conn.execute(
                "SELECT COUNT(*) AS n FROM releases r" + where, params
            ).fetchone()["n"]
            rows = self._conn.execute(
                self._RELEASE_SELECT + where + " ORDER BY COALESCE(r.pub_date, r.fetched_at) DESC, r.id DESC LIMIT ? OFFSET ?",
                params + [limit, offset],
            ).fetchall()
        return [release_from_row(row) for row in rows], total

    def count_releases_since(self, iso_time, feed_only=True):
        sql = "SELECT COUNT(*) AS n FROM releases WHERE COALESCE(pub_date, fetched_at) >= ?"
        if feed_only:
            sql += " AND feed_visible = 1"
        with self._lock:
            return self._conn.execute(sql, (iso_time,)).fetchone()["n"]

    def release_count(self, feed_only=True):
        sql = "SELECT COUNT(*) AS n FROM releases"
        if feed_only:
            sql += " WHERE feed_visible = 1"
        with self._lock:
            return self._conn.execute(sql).fetchone()["n"]

    # ------------------------------------------------------------------ downloads
    def find_download(self, release_id, subscription_id):
        if subscription_id is None:
            sql = "SELECT * FROM downloads WHERE release_id = ? AND subscription_id IS NULL ORDER BY id DESC LIMIT 1"
            params = (int(release_id),)
        else:
            sql = "SELECT * FROM downloads WHERE release_id = ? AND subscription_id = ? ORDER BY id DESC LIMIT 1"
            params = (int(release_id), int(subscription_id))
        with self._lock:
            row = self._conn.execute(sql, params).fetchone()
        return download_from_row(row)

    def find_completed_download_for_release(self, release_id):
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM downloads WHERE release_id = ? AND status = 'completed' ORDER BY id DESC LIMIT 1",
                (int(release_id),),
            ).fetchone()
        return download_from_row(row)

    def create_download(self, subscription_id, release_id, title, source, torrent_url):
        now = iso_now()
        with self._lock:
            with self._conn:
                cursor = self._conn.execute(
                    "INSERT INTO downloads (subscription_id, release_id, title, source, torrent_url, status, created_at) "
                    "VALUES (?, ?, ?, ?, ?, 'queued', ?)",
                    (
                        int(subscription_id) if subscription_id is not None else None,
                        int(release_id) if release_id is not None else None,
                        title,
                        source,
                        torrent_url,
                        now,
                    ),
                )
                new_id = cursor.lastrowid
        return self.get_download(new_id)

    def get_download(self, download_id):
        with self._lock:
            row = self._conn.execute(
                "SELECT d.*, s.title AS subscription_title, r.subgroup AS subgroup, r.resolution AS resolution, "
                "r.languages AS languages, r.pub_date AS pub_date "
                "FROM downloads d LEFT JOIN subscriptions s ON s.id = d.subscription_id "
                "LEFT JOIN releases r ON r.id = d.release_id WHERE d.id = ?",
                (int(download_id),),
            ).fetchone()
        return download_from_row(row)

    def update_download(self, download_id, fields):
        payload = {key: value for key, value in fields.items() if key in DOWNLOAD_UPDATE_FIELDS}
        if not payload:
            return self.get_download(download_id)
        assignments = ", ".join("{} = ?".format(key) for key in payload)
        with self._lock:
            with self._conn:
                self._conn.execute(
                    "UPDATE downloads SET {} WHERE id = ?".format(assignments),
                    list(payload.values()) + [int(download_id)],
                )
        return self.get_download(download_id)

    def list_downloads(self, status="", limit=50, offset=0):
        limit = max(1, min(int(limit or 50), 200))
        offset = max(0, int(offset or 0))
        params = []
        where = ""
        if status == "pending":
            where = " WHERE d.status IN ('queued','downloading')"
        elif status:
            where = " WHERE d.status = ?"
            params.append(status)
        with self._lock:
            total = self._conn.execute("SELECT COUNT(*) AS n FROM downloads d" + where, params).fetchone()["n"]
            rows = self._conn.execute(
                "SELECT d.*, s.title AS subscription_title, r.subgroup AS subgroup, r.resolution AS resolution, "
                "r.languages AS languages, r.pub_date AS pub_date "
                "FROM downloads d LEFT JOIN subscriptions s ON s.id = d.subscription_id "
                "LEFT JOIN releases r ON r.id = d.release_id" + where +
                " ORDER BY d.created_at DESC, d.id DESC LIMIT ? OFFSET ?",
                params + [limit, offset],
            ).fetchall()
        return [download_from_row(row) for row in rows], total

    def download_status_counts(self):
        with self._lock:
            rows = self._conn.execute(
                "SELECT status, delivered, COUNT(*) AS n FROM downloads GROUP BY status, delivered"
            ).fetchall()
        counts = {"queued": 0, "downloading": 0, "completed": 0, "failed": 0, "legacy": 0}
        for row in rows:
            status = row["status"]
            if status == "completed" and not row["delivered"]:
                # v1.0 local .torrent files are kept on disk but are not client handoffs.
                counts["legacy"] += row["n"]
            else:
                counts[status] = counts.get(status, 0) + row["n"]
        counts["pending"] = counts["queued"] + counts["downloading"]
        counts["total"] = sum(counts[key] for key in ("queued", "downloading", "completed", "failed", "legacy"))
        return counts

    def reset_stale_downloads(self):
        with self._lock:
            with self._conn:
                cursor = self._conn.execute(
                    "UPDATE downloads SET status = 'failed', error = ?, completed_at = ? "
                    "WHERE status IN ('queued','downloading')",
                    ("服务重启，任务已中断，可点击重试", iso_now()),
                )
                return cursor.rowcount

    def count_subscriptions(self):
        with self._lock:
            total = self._conn.execute("SELECT COUNT(*) AS n FROM subscriptions").fetchone()["n"]
            active = self._conn.execute("SELECT COUNT(*) AS n FROM subscriptions WHERE active = 1").fetchone()["n"]
        return {"total": total, "active": active}

    # ------------------------------------------------------------------ cache
    def get_cache(self, key):
        with self._lock:
            row = self._conn.execute("SELECT data, fetched_at FROM cache WHERE key = ?", (key,)).fetchone()
        if not row:
            return None
        return {"data": json_loads(row["data"], None), "fetched_at": row["fetched_at"]}

    def set_cache(self, key, data, fetched_at=None):
        fetched_at = fetched_at or iso_now()
        with self._lock:
            with self._conn:
                self._conn.execute(
                    "INSERT INTO cache (key, data, fetched_at) VALUES (?, ?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET data = excluded.data, fetched_at = excluded.fetched_at",
                    (key, json.dumps(data, ensure_ascii=False), fetched_at),
                )
        return fetched_at

    def clear_cache(self, key):
        with self._lock:
            with self._conn:
                self._conn.execute("DELETE FROM cache WHERE key = ?", (key,))

    def ping(self):
        with self._lock:
            return self._conn.execute("SELECT 1").fetchone()[0] == 1
