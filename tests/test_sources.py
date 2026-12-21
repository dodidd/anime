# -*- coding: utf-8 -*-
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from animeauto.sources import (
    current_season,
    merge_anime_lists,
    next_season,
    parse_dmhy_rss,
    parse_mikan_rss,
    parse_mikan_season_html,
    parse_nyaa_rss,
)


MIKAN_RSS = b"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0"><channel><title>Mikan</title>
<item>
  <title>[LoliHouse] Show - 12 [WebRip 1080p HEVC-10bit AAC][\xe7\xae\x80\xe7\xb9\x81\xe5\x86\x85\xe5\xb0\x81\xe5\xad\x97\xe5\xb9\x95]</title>
  <link>https://mikanani.me/Home/Episode/abc</link>
  <enclosure url="https://mikanani.me/Download/20261216/abc.torrent" type="application/x-bittorrent" />
  <pubDate>2026-12-16T01:35:37.99049</pubDate>
  <guid isPermaLink="false">guid-1</guid>
  <description><![CDATA[[LoliHouse] Show - 12 [601.8MB]]]></description>
</item>
</channel></rss>"""

DMHY_RSS = b"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0" xmlns:nyaa="https://nyaa.si/xmlns/nyaa"><channel><title>DMHY</title>
<item>
  <title>[\xe5\xad\x97\xe5\xb9\x95\xe7\xbb\x84] Show - 12 [1080P][\xe7\xae\x80\xe4\xbd\x93]</title>
  <link>https://share.dmhy.org/topics/view/123.html</link>
  <pubDate>Mon, 21 Dec 2026 21:42:36 +0800</pubDate>
  <enclosure url="magnet:?xt=urn:btih:ABC&amp;dn=Show" length="1" type="application/x-bittorrent" />
  <guid>guid-dmhy</guid>
  <description>&lt;p&gt;Size: 1.1 GB&lt;/p&gt;</description>
</item>
</channel></rss>"""

NYAA_RSS = b"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0" xmlns:nyaa="https://nyaa.si/xmlns/nyaa"><channel><title>Nyaa</title>
<item>
  <title>[SubsPlease] Show - 12 (1080p) [ABCD].mkv</title>
  <link>https://nyaa.si/download/2199827.torrent</link>
  <guid isPermaLink="true">https://nyaa.si/view/2199827</guid>
  <pubDate>Mon, 21 Dec 2026 16:28:27 -0000</pubDate>
  <nyaa:seeders>10</nyaa:seeders>
  <nyaa:size>1.4 GiB</nyaa:size>
  <description><![CDATA[<a href="https://nyaa.si/view/2199827">#2199827</a>]]></description>
</item>
</channel></rss>"""

SEASON_HTML = """
<div class="sk-bangumi" data-dayofweek="1">
  <div class="row" id="data-row-1">星期一</div>
  <div class="an-box"><ul class="list-inline an-ul"><li>
    <span class="js-expand_bangumi b-lazy" data-bangumiid="4031" data-bangumiindex="1"
          data-src="/images/Bangumi/202607/abc.jpg?width=400"></span>
    <div class="an-info"><div class="an-info-group">
      <div class="date-text">2026/12/16 更新</div>
      <a class="an-text" href="/Home/Bangumi/4031" title="天是红河岸">天是红河岸</a>
    </div></div>
  </li></ul></div>
</div>
<div class="sk-bangumi" data-dayofweek="2">
  <div class="row">星期二</div>
  <div class="an-box"><ul class="list-inline an-ul"><li>
    <span class="js-expand_bangumi b-lazy" data-bangumiid="4058" data-src="/images/Bangumi/202610/def.jpg"></span>
    <div class="an-info"><div class="an-info-group">
      <div class="date-text">2026/12/19 更新</div>
      <a class="an-text" href="/Home/Bangumi/4058" title="乱世千金">乱世千金</a>
    </div></div>
  </li></ul></div>
</div>
"""


class RssParsingTests(unittest.TestCase):
    def test_mikan_item(self):
        items = parse_mikan_rss(MIKAN_RSS, mikan_id="1", anime_title="Show")
        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual(item["source"], "mikan")
        self.assertEqual(item["episode"], 12)
        self.assertEqual(item["resolution"], "1080p")
        self.assertIn("简体", item["languages"])
        self.assertEqual(item["pub_date"], "2026-12-15T17:35:37Z")
        self.assertEqual(item["size"], "601.8MB")
        self.assertTrue(item["torrent_url"].endswith(".torrent"))
        self.assertEqual(item["mikan_id"], "1")
        self.assertEqual(item["anime_title"], "Show")

    def test_dmhy_item(self):
        items = parse_dmhy_rss(DMHY_RSS)
        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual(item["source"], "dmhy")
        self.assertTrue(item["torrent_url"].startswith("magnet:"))
        self.assertEqual(item["episode"], 12)
        self.assertEqual(item["pub_date"], "2026-12-21T13:42:36Z")
        self.assertEqual(item["size"], "1.1 GB")

    def test_nyaa_item(self):
        items = parse_nyaa_rss(NYAA_RSS)
        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual(item["source"], "nyaa")
        self.assertTrue(item["torrent_url"].endswith(".torrent"))
        self.assertEqual(item["size"], "1.4 GiB")
        self.assertEqual(item["episode"], 12)
        self.assertEqual(item["pub_date"], "2026-12-21T16:28:27Z")
        self.assertEqual(item["subgroup"], "SubsPlease")


class SeasonalTests(unittest.TestCase):
    def test_season_html(self):
        items = parse_mikan_season_html(SEASON_HTML)
        self.assertEqual(len(items), 2)
        first = items[0]
        self.assertEqual(first["mikan_id"], "4031")
        self.assertEqual(first["title"], "天是红河岸")
        self.assertEqual(first["weekday"], 1)
        self.assertEqual(first["update_date"], "2026-12-16")
        self.assertTrue(first["cover"].startswith("https://mikanani.me/images/"))
        self.assertEqual(first["rss_url"], "https://mikanani.me/RSS/Bangumi?bangumiId=4031")

    def test_current_and_next_season(self):
        self.assertEqual(current_season(datetime(2026, 12, 22, 0, 26, tzinfo=timezone.utc)), (2026, "秋"))
        self.assertEqual(current_season(datetime(2026, 12, 31, 20, 0, tzinfo=timezone.utc)), (2027, "冬"))
        self.assertEqual(next_season(2026, "秋"), (2027, "冬"))
        self.assertEqual(next_season(2026, "冬"), (2026, "春"))

    def test_merge_lists_enriches_and_adds_extras(self):
        mikan_items = parse_mikan_season_html(SEASON_HTML)
        bgm_items = [
            {
                "id": 101,
                "name": "Sora wa Akai Kawa no Hotori",
                "name_cn": "天是红河岸",
                "summary": "summary",
                "air_date": "2026-10-01",
                "air_weekday": 4,
                "score": 7.2,
                "rating_total": 100,
                "doing": 200,
                "rank": 10,
                "cover": "https://lain.bgm.tv/a.jpg",
                "url": "https://bgm.tv/subject/101",
            },
            {
                "id": 202,
                "name": "Another Show",
                "name_cn": "另一部番",
                "summary": "",
                "air_date": "2026-11-01",
                "air_weekday": 5,
                "score": 6.5,
                "rating_total": 20,
                "doing": 30,
                "rank": 100,
                "cover": "https://lain.bgm.tv/b.jpg",
                "url": "https://bgm.tv/subject/202",
            },
            {
                "id": 303,
                "name": "Old Show",
                "name_cn": "老番",
                "summary": "",
                "air_date": "2020-01-01",
                "air_weekday": 1,
                "score": 8.0,
                "rating_total": 999,
                "doing": 999,
                "rank": 1,
                "cover": "",
                "url": "",
            },
        ]
        merged = merge_anime_lists(mikan_items, bgm_items, 2026, "秋")
        self.assertEqual(len(merged["items"]), 2)
        self.assertEqual(merged["items"][0]["bgm_id"], 101)
        self.assertEqual(merged["items"][0]["score"], 7.2)
        extras = merged["extras"]
        self.assertEqual([item["bgm_id"] for item in extras], [202])
        self.assertEqual(extras[0]["title"], "另一部番")
        self.assertEqual(extras[0]["source"], "bangumi")


if __name__ == "__main__":
    unittest.main()
