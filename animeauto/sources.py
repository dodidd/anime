# -*- coding: utf-8 -*-
"""Network sources: Mikan Project, DMHY, Nyaa and Bangumi."""
import os
import re
import threading
from datetime import datetime
from difflib import SequenceMatcher
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .matcher import (
    detect_languages,
    detect_resolution,
    extract_episode,
    is_batch_title,
    is_extra_title,
    is_season_pack_title,
    parse_size,
    parse_subgroup,
)
from .util import (
    CN_TZ,
    clean_text,
    hash_text,
    iso_now,
    normalize_text,
    parse_rss_date,
    strip_html,
    utcnow,
)


class SourceError(RuntimeError):
    pass


SOURCE_INFO = {
    "mikan": {
        "name": "蜜柑计划",
        "short": "蜜柑",
        "base": "https://mikanani.me",
        "home": "https://mikanani.me/",
        "description": "中文新番字幕组资源最全，支持按番剧 RSS 精准订阅",
    },
    "dmhy": {
        "name": "动漫花园",
        "short": "花园",
        "base": "https://www.dmhy.org",
        "home": "https://www.dmhy.org/",
        "description": "老牌动漫资源站，RSS 更新快，种子需从详情页解析",
    },
    "nyaa": {
        "name": "Nyaa",
        "short": "Nyaa",
        "base": "https://nyaa.si",
        "home": "https://nyaa.si/",
        "description": "国际资源站，生肉与多语字幕较多",
    },
}

SOURCE_ORDER = ["mikan", "dmhy", "nyaa"]

UA_BROWSER = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


# --------------------------------------------------------------------------- HTTP client
class SourceClient:
    """Thread-safe-ish HTTP client with per-thread Sessions and configurable proxying.

    Requests' default Session is not shared across threads. Each thread gets its own
    Session via thread-local storage and rebuilds it whenever proxy settings change.
    """

    def __init__(self, proxy_mode="auto", proxy_url=""):
        self._local = threading.local()
        self._lock = threading.RLock()
        self._mode = "auto"
        self._url = ""
        self._proxies = {}
        self._generation = 0
        self.configure(proxy_mode, proxy_url)

    # -- proxy resolution ---------------------------------------------------
    @staticmethod
    def _windows_registry_proxy():
        try:
            import winreg  # type: ignore
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
            )
            try:
                enabled, _ = winreg.QueryValueEx(key, "ProxyEnable")
                server, _ = winreg.QueryValueEx(key, "ProxyServer")
            finally:
                winreg.CloseKey(key)
            if not enabled or not server:
                return {}
            server = str(server).strip()
            if not server:
                return {}
            if "=" in server:
                proxies = {}
                for part in server.split(";"):
                    if "=" not in part:
                        continue
                    scheme, address = part.split("=", 1)
                    scheme = scheme.strip().lower()
                    address = address.strip()
                    if scheme in ("http", "https") and address:
                        proxies[scheme] = address if "://" in address else "http://" + address
                return proxies
            address = server if "://" in server else "http://" + server
            return {"http": address, "https": address}
        except Exception:
            return {}

    @staticmethod
    def _normalize_proxy_url(value):
        value = str(value or "").strip()
        if not value:
            return ""
        if "://" not in value:
            value = "http://" + value
        parsed = urlparse(value)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("代理地址只支持 http:// 或 https://，例如 http://127.0.0.1:7890")
        return value

    def configure(self, proxy_mode="auto", proxy_url=""):
        proxy_mode = proxy_mode if proxy_mode in ("auto", "direct", "custom") else "auto"
        proxies = {}
        if proxy_mode == "custom":
            url = self._normalize_proxy_url(proxy_url)
            if url:
                proxies = {"http": url, "https": url}
        elif proxy_mode == "auto":
            env_http = os.environ.get("HTTP_PROXY") or os.environ.get("http_proxy")
            env_https = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
            if env_http or env_https:
                proxies = {}
                if env_http:
                    proxies["http"] = env_http
                if env_https:
                    proxies["https"] = env_https
            elif os.name == "nt":
                proxies = self._windows_registry_proxy()
        with self._lock:
            self._mode = proxy_mode
            self._url = str(proxy_url or "")
            self._proxies = proxies
            self._generation += 1

    # -- sessions -----------------------------------------------------------
    def _make_session(self):
        session = requests.Session()
        session.trust_env = False
        session.headers.update({"User-Agent": UA_BROWSER, "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.7"})
        retry = Retry(
            total=2,
            connect=2,
            read=1,
            status=1,
            backoff_factor=0.5,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=frozenset(["GET", "HEAD"]),
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry, pool_connections=8, pool_maxsize=8)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        if self._proxies:
            session.proxies.update(self._proxies)
        return session

    def session(self):
        generation = self._generation
        local = self._local
        if getattr(local, "generation", None) != generation or getattr(local, "session", None) is None:
            local.session = self._make_session()
            local.generation = generation
        return local.session

    def request(self, method, url, **kwargs):
        kwargs.setdefault("timeout", (12, 35))
        return self.session().request(method, url, **kwargs)

    def get(self, url, **kwargs):
        return self.request("GET", url, **kwargs)

    def close_thread_session(self):
        session = getattr(self._local, "session", None)
        if session is not None:
            try:
                session.close()
            except Exception:
                pass
            self._local.session = None

    def proxy_label(self):
        if self._mode == "direct" or not self._proxies:
            return "直连" if self._mode != "auto" else "自动（未检测到代理）"
        if self._mode == "custom":
            return "自定义代理"
        return "自动（系统代理）"


# --------------------------------------------------------------------------- release parsing
def _source_urls(source, query="", mikan_id=""):
    if source == "mikan":
        if mikan_id:
            return "https://mikanani.me/RSS/Bangumi", {"bangumiId": str(mikan_id)}
        if query:
            return "https://mikanani.me/RSS/Search", {"searchstr": query}
        return "https://mikanani.me/RSS/Classic", {}
    if source == "dmhy":
        if query:
            return "https://www.dmhy.org/topics/rss/rss.xml", {"keyword": query}
        return "https://www.dmhy.org/topics/rss/rss.xml", {}
    if source == "nyaa":
        if query:
            return "https://nyaa.si/", {"page": "rss", "q": query, "c": "1_2", "f": "0"}
        return "https://nyaa.si/", {"page": "rss"}
    raise SourceError("未知资源源: {}".format(source))


def fetch_xml(client, source, query="", mikan_id=""):
    if source not in SOURCE_INFO:
        raise SourceError("未知资源源: {}".format(source))
    url, params = _source_urls(source, query=query, mikan_id=mikan_id)
    headers = {
        "User-Agent": UA_BROWSER,
        "Accept": "application/rss+xml,application/xml,text/xml;q=0.9,*/*;q=0.8",
    }
    if source == "mikan":
        headers["Referer"] = "https://mikanani.me/"
    elif source == "dmhy":
        headers["Referer"] = "https://www.dmhy.org/"
    else:
        headers["Referer"] = "https://nyaa.si/"
    try:
        response = client.get(url, params=params, headers=headers)
    except requests.RequestException as exc:
        raise SourceError("网络请求失败: {}".format(_short_error(exc)))
    if response.status_code != 200:
        raise SourceError("HTTP {}: {}".format(response.status_code, url))
    data = response.content
    head = data[:600].lstrip().lower()
    if not (head.startswith(b"<?xml") or head.startswith(b"<rss") or b"<rss" in head):
        raise SourceError("返回内容不是 RSS（可能被站点拦截）")
    return data


def _short_error(exc):
    text = str(exc)
    text = re.sub(r"https?://[^\s'\")\]]+", "<url>", text)
    return text[:240]


def _release(source, title, link, torrent_url, guid_raw, pub_date=None, mikan_id="", anime_title="", size="", fetched_at=None):
    title = clean_text(title)
    if not title:
        return None
    batch = is_batch_title(title)
    episode = None if batch else extract_episode(title)
    if not batch and episode is None and (is_season_pack_title(title) or is_extra_title(title)):
        # A "S01"/"Season 1"/"第1季" title without an episode marker is a season pack,
        # and subtitle/font/OST packs are extras — neither is a single new episode.
        # Keep them out of automatic downloads unless the subscription allows batches.
        batch = True
    raw_guid = guid_raw or link or torrent_url or (title + "|" + (pub_date or ""))
    guid = "{}:{}".format(source, hash_text(raw_guid, 24))
    languages = detect_languages(title)
    resolution = detect_resolution(title)
    subgroup = parse_subgroup(title)
    return {
        "source": source,
        "guid": guid,
        "title": title,
        "link": link or "",
        "torrent_url": torrent_url or "",
        "pub_date": parse_rss_date(pub_date) or iso_now(),
        "fetched_at": fetched_at or iso_now(),
        "anime_title": anime_title or "",
        "mikan_id": str(mikan_id or ""),
        "episode": episode,
        "subgroup": subgroup,
        "resolution": resolution,
        "languages": languages,
        "size": size or parse_size(title),
        "is_batch": batch,
    }


def _find_text(node, name):
    child = node.find(name)
    if child is None:
        return ""
    return child.get_text(strip=True) if hasattr(child, "get_text") else str(child)


def parse_mikan_rss(xml_bytes, mikan_id="", anime_title=""):
    soup = BeautifulSoup(xml_bytes, "xml")
    releases = []
    for item in soup.find_all("item"):
        title = clean_text(_find_text(item, "title"))
        link = _find_text(item, "link")
        enclosure = item.find("enclosure")
        torrent_url = enclosure.get("url", "") if enclosure is not None else ""
        pub_date = _find_text(item, "pubDate")
        guid_raw = link or torrent_url or _find_text(item, "guid") or title
        description = strip_html(_find_text(item, "description"))
        size = parse_size(title, description)
        rel = _release(
            "mikan", title, link, torrent_url, guid_raw, pub_date,
            mikan_id=mikan_id, anime_title=anime_title, size=size,
        )
        if rel:
            releases.append(rel)
    return releases


def parse_dmhy_rss(xml_bytes):
    soup = BeautifulSoup(xml_bytes, "xml")
    releases = []
    for item in soup.find_all("item"):
        title = clean_text(_find_text(item, "title"))
        link = _find_text(item, "link")
        enclosure = item.find("enclosure")
        torrent_url = enclosure.get("url", "") if enclosure is not None else ""
        pub_date = _find_text(item, "pubDate")
        guid_raw = _find_text(item, "guid") or link or title
        description = strip_html(_find_text(item, "description"))
        size = parse_size(title, description)
        rel = _release("dmhy", title, link, torrent_url, guid_raw, pub_date, size=size)
        if rel:
            releases.append(rel)
    return releases


def parse_nyaa_rss(xml_bytes):
    soup = BeautifulSoup(xml_bytes, "xml")
    releases = []
    for item in soup.find_all("item"):
        title = clean_text(_find_text(item, "title"))
        link = _find_text(item, "link")
        guid_raw = _find_text(item, "guid") or link or title
        pub_date = _find_text(item, "pubDate")
        size = clean_text(_find_text(item, "size"))
        torrent_url = link if link.lower().split("?")[0].endswith(".torrent") else ""
        rel = _release("nyaa", title, link, torrent_url, guid_raw, pub_date, size=size)
        if rel:
            releases.append(rel)
    return releases


def fetch_releases(client, source, query="", mikan_id="", mikan_title=""):
    data = fetch_xml(client, source, query=query, mikan_id=mikan_id)
    if source == "mikan":
        return parse_mikan_rss(data, mikan_id=mikan_id, anime_title=mikan_title)
    if source == "dmhy":
        return parse_dmhy_rss(data)
    if source == "nyaa":
        return parse_nyaa_rss(data)
    raise SourceError("未知资源源: {}".format(source))


# --------------------------------------------------------------------------- seasonal anime
SEASONS = ["冬", "春", "夏", "秋"]
SEASON_LABELS = {"冬": "冬季", "春": "春季", "夏": "夏季", "秋": "秋季"}


def current_season(now=None):
    now = now or utcnow()
    local = now.astimezone(CN_TZ)
    month = local.month
    if month <= 3:
        return local.year, "冬"
    if month <= 6:
        return local.year, "春"
    if month <= 9:
        return local.year, "夏"
    return local.year, "秋"


def next_season(year=None, season=None):
    if year is None or season is None:
        year, season = current_season()
    index = SEASONS.index(season) if season in SEASONS else 0
    if index >= len(SEASONS) - 1:
        return year + 1, SEASONS[0]
    return year, SEASONS[index + 1]


def season_date_range(year, season):
    year = int(year)
    if season == "冬":
        return "{:04d}-01-01".format(year), "{:04d}-03-31".format(year)
    if season == "春":
        return "{:04d}-04-01".format(year), "{:04d}-06-30".format(year)
    if season == "夏":
        return "{:04d}-07-01".format(year), "{:04d}-09-30".format(year)
    return "{:04d}-10-01".format(year), "{:04d}-12-31".format(year)


def parse_mikan_season_html(html_text):
    soup = BeautifulSoup(html_text, "html.parser")
    items = []
    seen = set()
    for group in soup.select(".sk-bangumi"):
        day_raw = group.get("data-dayofweek")
        try:
            weekday = int(day_raw)
        except (TypeError, ValueError):
            weekday = None
        for span in group.select(".js-expand_bangumi[data-bangumiid]"):
            bangumi_id = str(span.get("data-bangumiid") or "").strip()
            if not bangumi_id or bangumi_id in seen:
                continue
            holder = span.find_parent("li") or span.parent
            anchor = holder.select_one(".an-text") if holder else None
            title = ""
            if anchor is not None:
                title = clean_text(anchor.get("title") or anchor.get_text())
            if not title:
                continue
            date_holder = holder.select_one(".date-text") if holder else None
            update_date = ""
            if date_holder is not None:
                match = re.search(r"(\d{4})/(\d{1,2})/(\d{1,2})", date_holder.get_text(" ", strip=True))
                if match:
                    update_date = "{:04d}-{:02d}-{:02d}".format(int(match.group(1)), int(match.group(2)), int(match.group(3)))
            cover = span.get("data-src") or ""
            if cover:
                cover = urljoin("https://mikanani.me/", cover)
            seen.add(bangumi_id)
            items.append({
                "mikan_id": bangumi_id,
                "title": title,
                "title_original": "",
                "cover": cover,
                "weekday": weekday,
                "update_date": update_date,
                "source": "mikan",
                "mikan_url": "https://mikanani.me/Home/Bangumi/{}".format(bangumi_id),
                "rss_url": "https://mikanani.me/RSS/Bangumi?bangumiId={}".format(bangumi_id),
                "bgm_id": None,
                "score": None,
                "rating_total": None,
                "doing": None,
                "summary": "",
                "air_date": "",
                "bgm_url": "",
            })
    # Homepage markup has one .sk-bangumi per weekday; the AJAX fragment may also
    # wrap the same day in a single container. Sorting keeps the UI predictable.
    items.sort(key=lambda item: (item.get("weekday") or 99, item.get("title") or ""))
    return items


def fetch_mikan_season(client, year, season):
    year = int(year)
    if season not in SEASONS:
        raise SourceError("无效的季度: {}".format(season))
    url = "https://mikanani.me/Home/BangumiCoverFlowByDayOfWeek"
    headers = {
        "User-Agent": UA_BROWSER,
        "Referer": "https://mikanani.me/",
        "X-Requested-With": "XMLHttpRequest",
        "Accept": "text/html, */*; q=0.01",
    }
    try:
        response = client.get(url, params={"year": year, "seasonStr": season}, headers=headers, timeout=(12, 35))
    except requests.RequestException as exc:
        raise SourceError("蜜柑新番列表请求失败: {}".format(_short_error(exc)))
    if response.status_code != 200:
        raise SourceError("蜜柑新番列表 HTTP {}".format(response.status_code))
    try:
        response.encoding = "utf-8"
        html = response.text
    except Exception:
        html = response.content.decode("utf-8", "replace")
    items = parse_mikan_season_html(html)
    if not items:
        # Be explicit if Mikan changed markup or the season isn't published yet.
        if "bangumi" not in html.lower() and "an-box" not in html.lower():
            raise SourceError("蜜柑新番列表返回为空或格式异常")
    return items


def _image_url(images, size="large"):
    if not isinstance(images, dict):
        return ""
    return images.get(size) or images.get("common") or images.get("medium") or images.get("small") or ""


def fetch_bangumi_calendar(client):
    url = "https://api.bgm.tv/calendar"
    headers = {
        "User-Agent": "BingePlan/1.0 (local anime subscription app)",
        "Accept": "application/json",
    }
    try:
        response = client.get(url, headers=headers, timeout=(12, 35))
    except requests.RequestException as exc:
        raise SourceError("Bangumi 日历请求失败: {}".format(_short_error(exc)))
    if response.status_code != 200:
        raise SourceError("Bangumi 日历 HTTP {}".format(response.status_code))
    try:
        payload = response.json()
    except ValueError:
        raise SourceError("Bangumi 日历返回格式异常")
    result = []
    seen = set()
    if not isinstance(payload, list):
        return result
    for group in payload:
        if not isinstance(group, dict):
            continue
        weekday_info = group.get("weekday") or {}
        weekday = weekday_info.get("id") if isinstance(weekday_info, dict) else None
        for raw in group.get("items") or []:
            if not isinstance(raw, dict):
                continue
            bid = raw.get("id")
            if bid in seen:
                continue
            seen.add(bid)
            rating = raw.get("rating") or {}
            collection = raw.get("collection") or {}
            name = clean_text(raw.get("name") or "")
            name_cn = clean_text(raw.get("name_cn") or "")
            if not name and not name_cn:
                continue
            result.append({
                "id": bid,
                "name": name,
                "name_cn": name_cn,
                "summary": clean_text(raw.get("summary") or ""),
                "air_date": raw.get("air_date") or "",
                "air_weekday": raw.get("air_weekday") or weekday,
                "score": rating.get("score"),
                "rating_total": rating.get("total"),
                "doing": collection.get("doing"),
                "rank": raw.get("rank"),
                "cover": _image_url(raw.get("images") or {}),
                "url": raw.get("url") or ("https://bgm.tv/subject/{}".format(bid) if bid else ""),
            })
    return result


def _match_score(a, b):
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if len(a) >= 4 and len(b) >= 4 and (a in b or b in a):
        return 0.95
    return SequenceMatcher(None, a, b).ratio()


def _bgm_best_match(title, bgm_items, used_ids):
    norm_title = normalize_text(title)
    best = None
    best_score = 0.0
    for bgm in bgm_items:
        if bgm.get("id") in used_ids:
            continue
        score = max(
            _match_score(norm_title, normalize_text(bgm.get("name") or "")),
            _match_score(norm_title, normalize_text(bgm.get("name_cn") or "")),
        )
        if score > best_score:
            best_score = score
            best = bgm
    return (best, best_score) if best_score >= 0.86 else (None, best_score)


def _enrich_mikan_item(item, bgm):
    item = dict(item)
    item["title_original"] = bgm.get("name") or item.get("title_original") or ""
    item["bgm_id"] = bgm.get("id")
    item["score"] = bgm.get("score")
    item["rating_total"] = bgm.get("rating_total")
    item["doing"] = bgm.get("doing")
    item["summary"] = bgm.get("summary") or ""
    item["air_date"] = bgm.get("air_date") or ""
    item["bgm_url"] = bgm.get("url") or ""
    if not item.get("cover"):
        item["cover"] = bgm.get("cover") or ""
    return item


def merge_anime_lists(mikan_items, bgm_items, year, season):
    bgm_items = bgm_items or []
    used_bgm_ids = set()
    served_ids = set()
    merged = []
    for item in mikan_items or []:
        bgm, score = _bgm_best_match(item.get("title") or "", bgm_items, used_bgm_ids)
        if bgm:
            used_bgm_ids.add(bgm.get("id"))
            served_ids.add(bgm.get("id"))
            merged.append(_enrich_mikan_item(item, bgm))
        else:
            merged.append(dict(item))

    start_date, end_date = season_date_range(year, season)
    extras = []
    for bgm in bgm_items:
        if bgm.get("id") in served_ids:
            continue
        air_date = str(bgm.get("air_date") or "")
        if not air_date or not (start_date <= air_date <= end_date):
            continue
        title = bgm.get("name_cn") or bgm.get("name") or ""
        if not title:
            continue
        extras.append({
            "mikan_id": "",
            "title": title,
            "title_original": bgm.get("name") or "",
            "cover": bgm.get("cover") or "",
            "weekday": bgm.get("air_weekday"),
            "update_date": air_date,
            "source": "bangumi",
            "mikan_url": "",
            "rss_url": "",
            "bgm_id": bgm.get("id"),
            "score": bgm.get("score"),
            "rating_total": bgm.get("rating_total"),
            "doing": bgm.get("doing"),
            "summary": bgm.get("summary") or "",
            "air_date": air_date,
            "bgm_url": bgm.get("url") or "",
        })
    extras.sort(key=lambda item: ((item.get("doing") or 0), (item.get("score") or 0)), reverse=True)
    return {"items": merged, "extras": extras}


def test_source(client, source):
    """Quick connectivity test for the settings page. Returns (ok, count, message)."""
    started = utcnow()
    try:
        releases = fetch_releases(client, source)
        elapsed = int((utcnow() - started).total_seconds() * 1000)
        return True, len(releases), "{} 条，{} ms".format(len(releases), elapsed)
    except Exception as exc:
        return False, 0, str(exc)
