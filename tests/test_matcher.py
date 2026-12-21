# -*- coding: utf-8 -*-
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from animeauto import matcher
from animeauto.util import parse_rss_date, safe_filename


class EpisodeParsingTests(unittest.TestCase):
    def test_common_release_titles(self):
        cases = [
            ("[LoliHouse] 桃源暗鬼 日光·华严瀑布篇 / TOUGEN ANKI - 12 [WebRip 1080p HEVC-10bit AAC][简繁内封字幕]", 12),
            ("[ANi] Sora wa Akai Kawa no Hotori / 赤河恋影 - 24 [1080P][Baha][WEB-DL][AAC AVC][CHT][MP4]", 24),
            ("[SubsPlease] Sousou no Frieren - 12 (1080p) [ABCD1234].mkv", 12),
            ("[Shridhuu][1080p] Snow Stride - S01E01", 1),
            ("[喵萌奶茶屋] 某番 第12话 [1080p][简日双语]", 12),
            ("[Group] Show Name [05][1080p][CHS]", 5),
            ("[Group] Show - 12v2 [1080p][CHS]", 12),
            ("[Group] Show - 12.5 [1080p][CHS]", 12.5),
        ]
        for title, expected in cases:
            with self.subTest(title=title):
                self.assertEqual(matcher.extract_episode(title), expected)

    def test_batch_is_not_an_episode(self):
        title = "【喵萌奶茶屋】★01月新番★[葬送的芙莉蓮 / Sousou no Frieren][29-38][BDRip][1080p][繁日雙語]"
        self.assertTrue(matcher.is_batch_title(title))
        self.assertIsNone(matcher.extract_episode(title))
        self.assertIsNone(matcher.extract_episode("[Group] Movie Title (2026) [1080p][简繁]"))
        self.assertTrue(matcher.is_batch_title("[Group] Show Complete [1080p]"))

    def test_season_pack_marker(self):
        self.assertTrue(matcher.is_season_pack_title("[AUTISM] Sousou no Frieren - S01v2 (BD Remux 1080p)"))
        self.assertTrue(matcher.is_season_pack_title("[Group] Show Season 1 [1080p]"))
        self.assertTrue(matcher.is_season_pack_title("[Group] Show 第1季 [1080p]"))
        self.assertTrue(matcher.is_season_pack_title("[H-Enc] 葬送的芙莉莲 第二季 Sousou no Frieren 2nd Season (BDRip 1080p)"))
        self.assertTrue(matcher.is_season_pack_title("[Group] Show Final Season [1080p]"))
        self.assertFalse(matcher.is_season_pack_title("[Group] Show S01E01 [1080p]"))
        self.assertFalse(matcher.is_season_pack_title("[Group] Show - 12 [1080p]"))

    def test_extra_material_marker(self):
        self.assertTrue(matcher.is_extra_title("[KOTEX] Sousou no Frieren I-II Subs+Fonts for ReinForce [BD].zip"))
        self.assertTrue(matcher.is_extra_title("[Group] Show Original Soundtrack [FLAC]"))
        self.assertTrue(matcher.is_extra_title("[Group] Show 字幕包 [BD]"))
        self.assertTrue(matcher.is_extra_title("[Group] Show Artbook [Scans]"))
        self.assertFalse(matcher.is_extra_title("[LoliHouse] Show - 12 [1080p][简繁内封字幕]"))

    def test_languages_and_resolution(self):
        langs = matcher.detect_languages("[LoliHouse] Show - 12 [WebRip 1080p][简繁内封字幕]")
        self.assertIn("简体", langs)
        self.assertIn("繁体", langs)
        self.assertIn("双语", langs)
        self.assertEqual(matcher.detect_resolution("[LoliHouse] Show - 12 [WebRip 1080p]"), "1080p")
        self.assertEqual(matcher.detect_resolution("[Group] Show [4K HEVC]"), "4K")
        self.assertEqual(matcher.detect_languages("[Group] Show - 12 (1920x1080)"), [])
        self.assertIn("日语", matcher.detect_languages("[Group] Show - 12 [生肉]"))

    def test_subgroup_and_size(self):
        self.assertEqual(matcher.parse_subgroup("[LoliHouse] Show - 12 [1080p]"), "LoliHouse")
        self.assertEqual(matcher.parse_subgroup("【喵萌奶茶屋】★01月新番★[Show][01]"), "喵萌奶茶屋")
        self.assertEqual(matcher.parse_size("[Group] Show - 12 [1080p][603.8MB]"), "603.8MB")
        self.assertEqual(matcher.parse_size("[Group] Show - 12 [1080p]", "大小 1.2 GB"), "1.2 GB")

    def test_episode_key(self):
        self.assertEqual(matcher.build_episode_key("Show - 12", 12), "ep:12")
        self.assertEqual(matcher.build_episode_key("Show - 12", 12.0), "ep:12")

    def test_safe_filename(self):
        self.assertEqual(safe_filename('a/b:c*?"<>| . ', 50), "a b c")
        self.assertTrue(safe_filename("CON", 20).startswith("_"))


class FilterTests(unittest.TestCase):
    def make_sub(self, **overrides):
        sub = {
            "title": "测试番",
            "keyword": "测试番, Test Show",
            "sources": ["mikan"],
            "resolutions": ["1080p", "4K"],
            "languages": ["简体", "繁体", "双语"],
            "preferred_groups": [],
            "exclude_keywords": [],
            "allow_batch": False,
        }
        sub.update(overrides)
        return sub

    def make_release(self, title, **overrides):
        data = {
            "title": title,
            "source": "mikan",
            "resolution": matcher.detect_resolution(title),
            "languages": matcher.detect_languages(title),
            "is_batch": matcher.is_batch_title(title),
            "episode": matcher.extract_episode(title),
            "subgroup": matcher.parse_subgroup(title),
            "pub_date": "2026-12-21T12:00:00Z",
        }
        data.update(overrides)
        return data

    def test_keyword_and_language(self):
        sub = self.make_sub()
        good = self.make_release("[LoliHouse] 测试番 - 12 [1080p][简体]")
        self.assertTrue(matcher.release_matches(sub, good))
        english_only = self.make_release("[SubsPlease] Test Show - 12 [1080p]", languages=[])
        self.assertFalse(matcher.release_matches(sub, english_only))
        # linked skips the keyword check, but the language filter still applies
        linked = self.make_release("[No Keyword In Title] - 12 [1080p][简体]", languages=["简体"])
        self.assertFalse(matcher.release_matches(sub, linked))
        self.assertTrue(matcher.release_matches(sub, linked, linked=True))

    def test_resolution_unknown_is_permissive(self):
        sub = self.make_sub(resolutions=["1080p"])
        unknown = self.make_release("[Group] 测试番 - 12 [简体]", resolution="")
        self.assertTrue(matcher.release_matches(sub, unknown))
        bad = self.make_release("[Group] 测试番 - 12 [720p][简体]")
        self.assertFalse(matcher.release_matches(sub, bad))

    def test_groups_exclude_and_batch(self):
        sub = self.make_sub(preferred_groups=["LoliHouse"], exclude_keywords=["合集"])
        good = self.make_release("[LoliHouse] 测试番 - 12 [1080p][简体]")
        self.assertTrue(matcher.release_matches(sub, good))
        other = self.make_release("[ANi] 测试番 - 12 [1080p][简体]")
        self.assertFalse(matcher.release_matches(sub, other))
        batch = self.make_release("[LoliHouse] 测试番 01-12 [1080p][简体]")
        self.assertFalse(matcher.release_matches(sub, batch))
        self.assertTrue(matcher.release_matches(self.make_sub(preferred_groups=["LoliHouse"], allow_batch=True, exclude_keywords=[]), batch))

    def test_rank_prefers_language_resolution_and_group_history(self):
        sub = self.make_sub()
        simplified = self.make_release("[ANi] 测试番 - 12 [1080p][简体]", subgroup="ANi")
        traditional = self.make_release("[ANi] 测试番 - 12 [1080p][CHT]", subgroup="ANi")
        self.assertGreater(matcher.rank_release(sub, simplified), matcher.rank_release(sub, traditional))
        preferred = self.make_release("[LoliHouse] 测试番 - 12 [1080p][简体]", subgroup="LoliHouse")
        self.assertGreater(matcher.rank_release(sub, preferred, used_groups=["LoliHouse"]), matcher.rank_release(sub, preferred))


class DateTests(unittest.TestCase):
    def test_mikan_fractional_seconds(self):
        self.assertEqual(parse_rss_date("2026-12-16T01:35:37.99049"), "2026-12-15T17:35:37Z")
        self.assertEqual(parse_rss_date("2026-12-16T01:35:37.990491"), "2026-12-15T17:35:37Z")

    def test_other_formats(self):
        self.assertEqual(parse_rss_date("Tue, 16 Dec 2026 01:35:37 +0800"), "2026-12-15T17:35:37Z")
        self.assertIsNone(parse_rss_date("not a date"))


if __name__ == "__main__":
    unittest.main()
