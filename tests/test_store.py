# -*- coding: utf-8 -*-
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from animeauto.matcher import detect_languages, detect_resolution, extract_episode, is_batch_title, parse_subgroup
from animeauto.store import Database
from animeauto.util import iso_now


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="binge-plan-test-")
        self.db = Database(Path(self.tmp.name) / "test.db")

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def make_release(self, title, guid, source="mikan", **extra):
        data = {
            "source": source,
            "guid": guid,
            "title": title,
            "link": "https://example.test/" + guid,
            "torrent_url": "https://example.test/" + guid + ".torrent",
            "pub_date": "2026-12-21T12:00:00Z",
            "resolution": detect_resolution(title),
            "languages": detect_languages(title),
            "episode": extract_episode(title),
            "subgroup": parse_subgroup(title),
            "is_batch": is_batch_title(title),
        }
        data.update(extra)
        return data

    def test_settings(self):
        self.assertEqual(self.db.get_setting("missing", "x"), "x")
        self.db.set_settings({"a": 1, "b": True})
        self.assertEqual(self.db.all_settings(), {"a": "1", "b": "True"})
        self.db.set_setting("a", 2)
        self.assertEqual(self.db.get_setting("a"), "2")

    def test_subscription_crud(self):
        sub = self.db.create_subscription({
            "title": "测试番",
            "keyword": "测试番, Test",
            "mikan_id": "4031",
            "sources": ["mikan", "dmhy"],
            "resolutions": ["1080p"],
            "languages": ["简体"],
            "preferred_groups": ["LoliHouse"],
            "exclude_keywords": ["合集"],
            "auto_download": True,
            "backfill": False,
        })
        self.assertEqual(sub["title"], "测试番")
        self.assertEqual(sub["sources"], ["mikan", "dmhy"])
        self.assertEqual(sub["preferred_groups"], ["LoliHouse"])
        self.assertTrue(sub["auto_download"])
        self.assertFalse(sub["backfill"])
        self.assertTrue(sub["active"])
        updated = self.db.update_subscription(sub["id"], {
            "sources": ["nyaa"],
            "allow_batch": True,
            "last_checked": iso_now(),
        })
        self.assertEqual(updated["sources"], ["nyaa"])
        self.assertTrue(updated["allow_batch"])
        self.assertIsNotNone(updated["last_checked"])
        self.assertEqual(self.db.find_subscription_by_mikan_id("4031")["id"], sub["id"])
        self.assertTrue(self.db.delete_subscription(sub["id"]))
        self.assertIsNone(self.db.get_subscription(sub["id"]))

    def test_release_upsert_and_listing(self):
        self.db.upsert_release(self.make_release("[LoliHouse] 测试番 - 12 [1080p][简体]", "g1", feed_visible=True))
        self.db.upsert_release(self.make_release("[LoliHouse] 测试番 - 11 [1080p][繁体]", "g2", feed_visible=True))
        self.db.upsert_release(self.make_release("[ANi] 其他 - 01 [720p][简体]", "g3", source="dmhy", feed_visible=False))
        items, total = self.db.list_releases()
        self.assertEqual(total, 2)
        self.assertEqual(len(items), 2)
        items, total = self.db.list_releases(query="测试番")
        self.assertEqual(total, 2)
        items, total = self.db.list_releases(query="繁体")
        self.assertEqual(total, 1)
        items, total = self.db.list_releases(source="mikan")
        self.assertEqual(total, 2)
        # A search-discovered release becomes visible once it shows up in the feed.
        self.db.upsert_release(self.make_release("[ANi] 其他 - 01 [720p][简体]", "g3", source="dmhy", feed_visible=True))
        items, total = self.db.list_releases(source="dmhy")
        self.assertEqual(total, 1)
        # Upserting by the same guid must not duplicate rows.
        self.db.upsert_release(self.make_release("[LoliHouse] 测试番 - 12 [1080p][简体]", "g1", feed_visible=True))
        _, total = self.db.list_releases()
        self.assertEqual(total, 3)

    def test_downloads_and_subscription_claims(self):
        sub = self.db.create_subscription({"title": "测试番", "keyword": "测试番"})
        release_id = self.db.upsert_release(self.make_release("[LoliHouse] 测试番 - 12 [1080p][简体]", "g1"))
        _, total = self.db.list_releases()
        self.assertEqual(total, 0)  # not feed-visible
        self.assertTrue(self.db.record_subscription_release(sub["id"], release_id))
        self.assertFalse(self.db.record_subscription_release(sub["id"], release_id))
        self.assertTrue(self.db.claim_episode(sub["id"], "ep:12", 12, release_id))
        self.assertFalse(self.db.claim_episode(sub["id"], "ep:12", 12, release_id))
        self.assertTrue(self.db.episode_claimed(sub["id"], "ep:12"))
        task = self.db.create_download(sub["id"], release_id, "Title", "mikan", "https://example.test/a.torrent")
        self.assertEqual(task["status"], "queued")
        items, total = self.db.list_downloads(status="pending")
        self.assertEqual(total, 1)
        self.db.update_download(task["id"], {
            "status": "completed",
            "delivered": 1,
            "file_path": str(Path(self.tmp.name) / "a.torrent"),
            "file_name": "a.torrent",
            "size_bytes": 123,
        })
        completed = self.db.find_completed_download_for_release(release_id)
        self.assertEqual(completed["status"], "completed")
        counts = self.db.download_status_counts()
        self.assertEqual(counts["completed"], 1)
        self.assertEqual(counts["pending"], 0)
        # Deleting a subscription keeps its download history but removes the claim.
        self.db.delete_subscription(sub["id"])
        items, total = self.db.list_downloads()
        self.assertEqual(total, 1)
        self.assertIsNone(items[0]["subscription_id"])

    def test_cache(self):
        self.assertIsNone(self.db.get_cache("k"))
        self.db.set_cache("k", {"a": [1, 2, 3]}, "2026-12-21T00:00:00Z")
        cached = self.db.get_cache("k")
        self.assertEqual(cached["data"], {"a": [1, 2, 3]})
        self.assertEqual(cached["fetched_at"], "2026-12-21T00:00:00Z")
        self.db.clear_cache("k")
        self.assertIsNone(self.db.get_cache("k"))

    def test_subscription_catalog_and_send_status(self):
        sub = self.db.create_subscription({"title": "测试番", "keyword": "测试番"})
        release_id = self.db.upsert_release(self.make_release("[Group] 测试番 - 12 [1080p][简体]", "g-catalog", feed_visible=False))
        self.assertEqual(self.db.record_catalog_releases(sub["id"], [release_id]), 1)
        self.assertEqual(self.db.record_catalog_releases(sub["id"], [release_id]), 1)
        self.assertEqual(self.db.catalog_count(sub["id"]), 1)
        items = self.db.list_catalog_releases(sub["id"])
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["episode"], 12)
        self.assertFalse(items[0]["send_status"])
        task = self.db.create_download(sub["id"], release_id, items[0]["title"], "mikan", "https://example.test/a.torrent")
        # Legacy rows (completed but not delivered to a client) must not mark episodes as sent.
        self.db.update_download(task["id"], {"status": "completed"})
        items = self.db.list_catalog_releases(sub["id"])
        self.assertFalse(items[0]["send_status"])
        self.db.update_download(task["id"], {"delivered": 1})
        items = self.db.list_catalog_releases(sub["id"])
        self.assertEqual(items[0]["send_status"], "completed")
        self.db.clear_subscription_catalog(sub["id"])
        self.assertEqual(self.db.catalog_count(sub["id"]), 0)
        self.db.delete_subscription(sub["id"])
        self.assertEqual(self.db.list_downloads()[1], 1)


if __name__ == "__main__":
    unittest.main()
