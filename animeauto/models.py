# -*- coding: utf-8 -*-
"""Row-to-API conversion helpers."""
import json

from .matcher import LANGUAGE_ORDER, detect_languages, parse_subgroup, parse_size
from .util import json_loads

SUB_BOOL_FIELDS = ("auto_download", "active", "one_per_episode", "allow_batch", "backfill", "backfill_done")
SUB_LIST_FIELDS = ("sources", "resolutions", "languages", "preferred_groups", "exclude_keywords")
RELEASE_BOOL_FIELDS = ("is_batch",)


def _json_list(value):
    if isinstance(value, list):
        return [str(x) for x in value]
    parsed = json_loads(value, [])
    if isinstance(parsed, list):
        return [str(x) for x in parsed]
    return []


def parse_languages_field(value):
    return _json_list(value)


def release_from_row(row):
    if row is None:
        return None
    data = dict(row)
    data["languages"] = _json_list(data.get("languages"))
    for field in RELEASE_BOOL_FIELDS:
        if field in data:
            data[field] = bool(data[field])
    if "feed_visible" in data:
        data["feed_visible"] = bool(data["feed_visible"])
    return data


def normalize_release_payload(release):
    """Normalize a freshly-fetched release dict ready for Database.upsert_release."""
    title = str(release.get("title") or "").strip()
    langs = release.get("languages")
    if not isinstance(langs, list):
        langs = parse_languages_field(langs) or detect_languages(title)
    ordered = [label for label in LANGUAGE_ORDER if label in langs]
    return {
        "source": release.get("source") or "",
        "guid": release.get("guid") or "",
        "title": title,
        "link": release.get("link") or "",
        "torrent_url": release.get("torrent_url") or "",
        "pub_date": release.get("pub_date"),
        "fetched_at": release.get("fetched_at"),
        "anime_title": release.get("anime_title") or "",
        "mikan_id": str(release.get("mikan_id") or ""),
        "episode": release.get("episode"),
        "subgroup": release.get("subgroup") or parse_subgroup(title),
        "resolution": release.get("resolution") or "",
        "languages": json.dumps(ordered, ensure_ascii=False),
        "size": release.get("size") or parse_size(title),
        "is_batch": 1 if release.get("is_batch") else 0,
        "feed_visible": 1 if release.get("feed_visible") else 0,
    }


def subscription_from_row(row):
    if row is None:
        return None
    data = dict(row)
    for field in SUB_LIST_FIELDS:
        data[field] = _json_list(data.get(field))
    for field in SUB_BOOL_FIELDS:
        if field in data:
            data[field] = bool(data[field])
    return data


def download_from_row(row):
    return dict(row) if row is not None else None
