# -*- coding: utf-8 -*-
"""General helpers used across the app."""
import hashlib
import html
import json
import os
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlparse

UTC = timezone.utc
CN_TZ = timezone(timedelta(hours=8))

WINDOWS_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
}


def utcnow():
    return datetime.now(UTC)


def to_iso(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def iso_now():
    return to_iso(utcnow())


def _normalize_fractional_seconds(text):
    """Python 3.9's fromisoformat only accepts exactly 3 or 6 fractional digits.

    Feeds in the wild emit all sorts of precisions (e.g. .99049), so normalize to
    six digits before parsing.
    """
    # Only touch fractional seconds immediately before a timezone/end, not decimals
    # inside episode numbers or dates.
    return re.sub(r"\.(\d+)(?=[+-]\d{2}:?\d{2}$|Z$|$)", lambda m: "." + (m.group(1) + "000000")[:6], text)


def parse_iso(value):
    """Parse an ISO timestamp coming from the DB or API. Returns an aware UTC datetime or None."""
    if not value:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        try:
            dt = datetime.fromisoformat(_normalize_fractional_seconds(str(value).strip().replace("Z", "+00:00")))
        except (ValueError, TypeError):
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def parse_rss_date(value):
    """Parse RFC-822 / ISO-ish feed dates into a UTC ISO string.

    Mikan RSS emits local Chinese timestamps without a zone, so naive ISO values are
    treated as Asia/Shanghai time.
    """
    if not value:
        return None
    text = str(value).strip()
    dt = None
    try:
        dt = parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError):
        dt = None
    if dt is None:
        try:
            dt = datetime.fromisoformat(_normalize_fractional_seconds(text.replace("Z", "+00:00")))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=CN_TZ)
        except (ValueError, TypeError):
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return to_iso(dt)


def strip_html(value):
    if not value:
        return ""
    text = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", value)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def clean_text(value, limit=None):
    text = html.unescape(str(value or "")).replace("\u00a0", " ")
    text = re.sub(r"\s+", " ", text).strip()
    if limit and len(text) > limit:
        text = text[:limit].rstrip()
    return text


def normalize_text(value):
    """Normalize a title for loose matching (case, width, punctuation, spaces)."""
    text = unicodedata.normalize("NFKC", html.unescape(str(value or ""))).casefold()
    text = re.sub(r"[\s\u3000]+", "", text)
    text = re.sub(r"[·•・:：\-–—_/\\|,，.。!！?？'\"“”‘’()（）\[\]【】<>《》~～☆★]+", "", text)
    return text


def sanitize_filename(name, max_len=120, default="download"):
    """Make a string safe to use as a Windows / POSIX file name."""
    name = html.unescape(str(name or ""))
    name = unicodedata.normalize("NFKC", name)
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f\x7f]', " ", name)
    name = re.sub(r"\s+", " ", name).strip(" .")
    if not name:
        name = default
    stem = name.split(".")[0].upper()
    if stem in WINDOWS_RESERVED:
        name = "_" + name
    # Leave room for an extension while keeping names readable.
    if len(name) > max_len:
        name = name[:max_len].rstrip(" .")
    if not name:
        name = default
    return name


safe_filename = sanitize_filename


def hash_text(value, length=16):
    return hashlib.sha1(str(value).encode("utf-8", "replace")).hexdigest()[:length]


def resolve_under(base, *parts):
    base_path = Path(base).resolve()
    target = base_path.joinpath(*parts).resolve()
    try:
        target.relative_to(base_path)
    except ValueError:
        raise ValueError("非法路径")
    return target


def is_torrent_bytes(data):
    if not isinstance(data, (bytes, bytearray)) or len(data) < 20:
        return False
    head = bytes(data[:4096])
    return head.lstrip()[:1] == b"d" and (b"announce" in head or b"info" in head)


def ensure_dir(path):
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def json_loads(value, default):
    try:
        parsed = json.loads(value)
    except (ValueError, TypeError):
        return default
    return parsed if parsed is not None else default


def truncate(text, limit=180):
    text = str(text or "")
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 1)].rstrip() + "…"


def is_probably_url(value):
    try:
        parsed = urlparse(str(value))
        return parsed.scheme in ("http", "https") and bool(parsed.netloc)
    except Exception:
        return False


def safe_int(value, default, minimum=None, maximum=None):
    try:
        result = int(value)
    except (TypeError, ValueError):
        result = default
    if minimum is not None:
        result = max(minimum, result)
    if maximum is not None:
        result = min(maximum, result)
    return result
