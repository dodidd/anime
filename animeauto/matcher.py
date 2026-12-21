# -*- coding: utf-8 -*-
"""Release title parsing, subscription filtering and ranking.

The functions in this module are deliberately pure (no I/O) so that they can be
unit-tested against representative torrent titles from all supported sources.
"""
import re

from .util import normalize_text, parse_iso

LANGUAGE_ORDER = ["简体", "繁体", "双语", "日语"]
RESOLUTION_ORDER = ["1080p", "4K", "720p", "480p"]
SOURCE_ORDER = {"mikan": 3, "dmhy": 2, "nyaa": 1}

_RESOLUTION_PATTERNS = [
    ("4K", re.compile(r"(?i)(?<![a-z0-9])(?:2160p|3840\s*[x×]\s*2160|4k|uhd)(?![a-z0-9])")),
    ("1080p", re.compile(r"(?i)(?<![a-z0-9])(?:1080p|1920\s*[x×]\s*1080|fhd|full\s*hd)(?![a-z0-9])")),
    ("720p", re.compile(r"(?i)(?<![a-z0-9])(?:720p|1280\s*[x×]\s*720)(?![a-z0-9])")),
    ("480p", re.compile(r"(?i)(?<![a-z0-9])(?:480p|854\s*[x×]\s*480|848\s*[x×]\s*480|sd)(?![a-z0-9])")),
]

_SIMPLIFIED_RE = re.compile(
    r"(?i)(?:简体|簡體|简中|簡中|简日|簡日|简繁|簡繁|简英|簡英|简内|簡內|简字|簡字"
    r"|(?<![A-Za-z])CHS(?![A-Za-z])|(?<![A-Za-z])GB(?![A-Za-z])|GB_JP)"
)
_TRADITIONAL_RE = re.compile(
    r"(?i)(?:繁體|繁体|繁中|繁日|繁英|繁内|繁內|繁简|繁簡|繁字"
    r"|(?<![A-Za-z])CHT(?![A-Za-z])|BIG5|(?<![A-Za-z])TC(?![A-Za-z]))"
)
_BILINGUAL_RE = re.compile(
    r"(?i)(?:双语|雙語|简繁|簡繁|简日|簡日|繁日|简英|簡英|繁英|简繁日|简繁英|简繁日英"
    r"|GB_JP|BIG5_JP|GB_BIG5|CHS\s*[&/+]\s*CHT|CHT\s*[&/+]\s*CHS|MultiSub|Multi[- ]?Sub)"
)
_RAW_RE = re.compile(r"(?i)(?:生肉|无字幕|無字幕|日文|日語|日语|無字|无字|(?<![A-Za-z])RAW(?![A-Za-z]))")

_GROUP_RE = re.compile(r"^\s*[\[【]([^\]】]{1,60})[\]】]")
_LEADING_BRACKETS_RE = re.compile(r"^(?:\s*[\[【][^\]】]{1,60}[\]】])+")
_ALL_BRACKETS_RE = re.compile(r"[\[【][^\]】]*[\]】]")

_SEASON_RE = re.compile(
    r"(?i)(?:第\s*[一二三四五六七八九十\d]{1,3}\s*[季期部]"
    r"|第\s*[一二三四五六七八九十\d]{1,2}\s*クール"
    r"|season\s*\d{1,2}(?!\s*e(?:p)?\d)"
    r"|\d{1,2}(?:st|nd|rd|th)\s+season"
    r"|final\s+season"
    r"|(?<![a-z0-9])s\d{1,2}(?:v\d)?(?![a-z0-9]))"
)
_BATCH_RE = re.compile(
    r"(?i)(?:合集|全集|\bbatch\b|\bcomplete\b|全\s*\d{1,4}\s*[话話集]"
    r"|(?<![\d.\-])\d{1,3}\s*[-~]\s*\d{1,3}(?![\d.\-]))"
)
# Extra materials (subtitle/font packs, soundtracks, scans) should not be picked up
# as new episodes by a subscription. They are treated like batch releases.
_EXTRA_RE = re.compile(
    r"(?i)(?:subs?\s*[+&]\s*fonts?|subs?\s+and\s+fonts?|\bfonts?\b|\bost\b"
    r"|original\s+soundtrack|soundtrack|字幕包|字体包|字體包|原声带|原聲帶|原声集|原聲集"
    r"|scans?\b|artbook|画集|畫集|設定集|设定集"
    r"|\.(?:zip|rar|7z)(?=$|[\]\)\s]))"
)

_EPISODE_PATTERNS = [
    re.compile(r"(?i)(?:^|[^a-z0-9])s\d{1,2}\s*e(?:p)?\s*(\d{1,4}(?:\.\d)?)(?:v\d)?(?!\d)"),
    re.compile(r"(?i)(?:^|[^a-z0-9])(?:ep|e)\.?\s*(\d{1,4}(?:\.\d)?)(?:v\d)?(?!\d)"),
    re.compile(r"第\s*(\d{1,4}(?:\.\d)?)\s*[话話集回]"),
    re.compile(r"[-–—]\s*(\d{1,4}(?:\.\d)?)(?:v\d)?(?=\s|$|\[|\(|（|【|\.(?!\d))"),
    re.compile(r"[\[\(【]\s*(\d{1,4}(?:\.\d)?)(?:v\d)?\s*[\]\)】]"),
    re.compile(r"(?<!\d)(\d{1,4}(?:\.\d)?)(?:v\d)?\s*[话話集回]"),
]


def split_keywords(value):
    """Split user keyword input on common delimiters (commas / semicolons / newlines)."""
    if isinstance(value, (list, tuple)):
        parts = value
    else:
        parts = re.split(r"[,，;；\n\r]+", str(value or ""))
    result = []
    seen = set()
    for part in parts:
        item = str(part or "").strip()
        if not item:
            continue
        key = item.casefold()
        if key not in seen:
            seen.add(key)
            result.append(item)
    return result


def split_groups(value):
    return split_keywords(value)


def detect_resolution(title):
    for label, pattern in _RESOLUTION_PATTERNS:
        if pattern.search(title or ""):
            return label
    return ""


def detect_languages(title):
    title = title or ""
    found = set()
    simplified = bool(_SIMPLIFIED_RE.search(title))
    traditional = bool(_TRADITIONAL_RE.search(title))
    bilingual = bool(_BILINGUAL_RE.search(title))
    if simplified:
        found.add("简体")
    if traditional:
        found.add("繁体")
    if bilingual:
        found.add("双语")
    if _RAW_RE.search(title) and not (simplified or traditional or bilingual):
        found.add("日语")
    return [label for label in LANGUAGE_ORDER if label in found]


def parse_size(title, description=""):
    for text in (title or "", description or ""):
        match = re.search(r"(?i)(?:\[|\b)(\d+(?:\.\d+)?\s*(?:GiB|GB|MiB|MB|KiB|KB|G|M))(?:\]|\b)", text)
        if match:
            return re.sub(r"\s+", " ", match.group(1)).replace("GiB", "GB").replace("MiB", "MB").replace("KiB", "KB")
    return ""


def is_batch_title(title):
    return bool(_BATCH_RE.search(title or ""))


def is_season_pack_title(title):
    """True for season/complete-pack titles that carry no episode number (e.g. 'Show - S01v2')."""
    return bool(_SEASON_RE.search(title or ""))


def is_extra_title(title):
    """True for non-episode extras such as subtitle/font packs, OSTs and scans."""
    return bool(_EXTRA_RE.search(title or ""))


def parse_subgroup(title):
    """Extract the leading fansub group from a release title."""
    text = str(title or "").strip()
    if not text:
        return ""
    # Look at the first (and occasionally second) leading bracket; skip obvious labels.
    for match in list(re.finditer(r"^\s*[\[【]([^\]】]{1,60})[\]】]", text))[:2]:
        group = match.group(1).strip()
        if not group or re.fullmatch(r"\d{1,4}", group):
            continue
        if re.search(r"(?i)(?:新番|月新番|合集|全集|简|繁|字幕|GB|CHS|CHT|1080|720|480|2160|4K|WEB|BDRip)", group):
            continue
        return group.strip()
    return ""


def _valid_episode(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number < 0 or number > 1500:
        return None
    if 1900 <= number <= 2100:
        # Almost certainly a year, not an episode number.
        return None
    return int(number) if number.is_integer() else number


def extract_episode(title):
    """Try to pull an episode number out of a release title. Returns int/float or None."""
    text = str(title or "")
    if not text or is_batch_title(text):
        return None
    for pattern in _EPISODE_PATTERNS:
        match = pattern.search(text)
        if match:
            value = _valid_episode(match.group(1))
            if value is not None:
                return value
    return None


def core_title(title):
    """A tag-stripped, normalized title used as a fallback dedupe key."""
    text = str(title or "")
    text = _LEADING_BRACKETS_RE.sub("", text)
    text = _ALL_BRACKETS_RE.sub(" ", text)
    # Remove a leading fansub group if any remains after tag removal.
    text = re.sub(r"(?i)\b(?:1080p|720p|480p|2160p|webrip|web-dl|webdl|bdrip|hevc|avc|aac|x265|x264|10bit|8bit)\b", " ", text)
    norm = normalize_text(text)
    if not norm:
        norm = normalize_text(title)
    return norm


def build_episode_key(title, episode, is_batch=False):
    if is_batch:
        return "batch:" + (core_title(title) or normalize_text(title))
    if episode is not None:
        return "ep:{:g}".format(float(episode))
    return "core:" + (core_title(title) or normalize_text(title))


def release_dedupe_key(release, one_per_episode=True):
    if not one_per_episode:
        return "release:" + str(release.get("guid") or release.get("id") or release.get("torrent_url") or "")
    return build_episode_key(
        release.get("title", ""),
        release.get("episode"),
        bool(release.get("is_batch")),
    )


def keywords_for(sub):
    words = split_keywords(sub.get("keyword", ""))
    if not words:
        words = split_keywords(sub.get("title", ""))
    return words


def _keyword_match(title, words):
    if not words:
        return False
    title_cf = (title or "").casefold()
    title_norm = normalize_text(title)
    for word in words:
        if word.casefold() in title_cf or normalize_text(word) in title_norm:
            return True
    return False


def release_matches(sub, release, linked=False):
    """Decide whether a release satisfies a subscription's filters.

    ``linked`` means the release comes from the Mikan RSS feed for the
    subscription's own Mikan bangumi ID, so no keyword match is required.
    """
    title = release.get("title", "") or ""
    if release.get("is_batch") and not sub.get("allow_batch"):
        return False

    if not linked and not _keyword_match(title, keywords_for(sub)):
        return False

    resolution = release.get("resolution") or detect_resolution(title)
    allowed_resolutions = sub.get("resolutions") or []
    if allowed_resolutions and resolution and resolution not in allowed_resolutions:
        return False

    langs = release.get("languages") or detect_languages(title)
    allowed_langs = sub.get("languages") or []
    if allowed_langs:
        if not langs:
            return False
        if not any(lang in allowed_langs for lang in langs):
            return False

    preferred_groups = sub.get("preferred_groups") or []
    if preferred_groups:
        title_cf = title.casefold()
        if not any(group.casefold() in title_cf for group in preferred_groups):
            return False

    for excluded in sub.get("exclude_keywords") or []:
        if excluded.casefold() in title.casefold() or normalize_text(excluded) in normalize_text(title):
            return False
    return True


def _language_rank(langs):
    if "简体" in langs:
        return 5
    if "双语" in langs:
        return 3.5
    if "繁体" in langs:
        return 3
    if "日语" in langs:
        return 0.5
    return 2


def _resolution_rank(resolution):
    return {"1080p": 5, "4K": 4, "720p": 3, "480p": 2}.get(resolution, 1)


def _publication_rank(pub_date):
    dt = parse_iso(pub_date)
    return dt.timestamp() if dt else 0.0


def rank_release(sub, release, used_groups=None):
    """Larger scores are better. Stable across calls for deterministic picks."""
    title = release.get("title", "") or ""
    used_groups = {g.casefold() for g in (used_groups or [])}
    score = 0.0

    group = (release.get("subgroup") or "").casefold()
    if group and group in used_groups:
        score += 25
    preferred_groups = sub.get("preferred_groups") or []
    if preferred_groups:
        title_cf = title.casefold()
        if any(g.casefold() in title_cf for g in preferred_groups):
            score += 60

    langs = release.get("languages") or []
    score += _language_rank(langs) * 10
    resolution = release.get("resolution") or ""
    score += _resolution_rank(resolution) * 4
    score += SOURCE_ORDER.get(release.get("source"), 0) * 2
    # A small recency bonus; tie-breaking should prefer the newer release.
    score += _publication_rank(release.get("pub_date")) / 1e11
    return score


def subscription_summary(sub):
    """Short Chinese description of filters, used in the UI/API if needed."""
    parts = []
    if sub.get("resolutions"):
        parts.append("分辨率 " + "/".join(sub["resolutions"]))
    else:
        parts.append("分辨率不限")
    if sub.get("languages"):
        parts.append("字幕 " + "/".join(sub["languages"]))
    else:
        parts.append("字幕不限")
    if sub.get("preferred_groups"):
        parts.append("偏好 " + "、".join(sub["preferred_groups"][:3]))
    if sub.get("exclude_keywords"):
        parts.append("排除 " + "、".join(sub["exclude_keywords"][:3]))
    if sub.get("allow_batch"):
        parts.append("包含合集")
    return " · ".join(parts)
