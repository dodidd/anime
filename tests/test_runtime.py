# -*- coding: utf-8 -*-
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from animeauto.runtime import Runtime


class RuntimeSettingsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="binge-plan-runtime-")
        base = Path(self.tmp.name)
        self.rt = Runtime(base, data_dir=base / "data")

    def tearDown(self):
        try:
            self.rt.scheduler.stop()
        except Exception:
            pass
        self.rt.sender.shutdown()
        self.rt.db.close()
        self.tmp.cleanup()

    def test_public_settings_shape(self):
        settings = self.rt.public_settings()
        self.assertTrue(settings["scheduler_enabled"])
        self.assertEqual(settings["poll_interval_minutes"], 15)
        self.assertEqual(settings["enabled_sources"], ["mikan", "dmhy", "nyaa"])
        self.assertEqual(settings["max_backfill_episodes"], 24)
        self.assertEqual(settings["download_client"], "auto")
        self.assertEqual(settings["client_path"], "")
        self.assertNotIn("download_dir", settings)

    def test_client_path_settings(self):
        with self.assertRaises(ValueError):
            self.rt.update_settings({"download_client": "unknown"})
        with self.assertRaises(ValueError):
            self.rt.update_settings({"client_path": str(Path(self.tmp.name) / "missing.exe")})
        fake = Path(self.tmp.name) / "fake_thunder.exe"
        fake.write_bytes(b"MZ")
        updated = self.rt.update_settings({"download_client": "thunder", "client_path": str(fake)})
        self.assertEqual(updated["download_client"], "thunder")
        self.assertEqual(updated["client_path"], str(fake.resolve()))
        status = self.rt.client_status()
        self.assertTrue(status["available"])
        self.assertEqual(status["key"], "thunder")
        # restore auto / no override
        self.rt.update_settings({"download_client": "auto", "client_path": ""})

    def test_update_settings_and_validation(self):
        updated = self.rt.update_settings({
            "poll_interval_minutes": 30,
            "auto_download": False,
            "enabled_sources": ["mikan", "nyaa"],
        })
        self.assertEqual(updated["poll_interval_minutes"], 30)
        self.assertFalse(updated["auto_download"])
        self.assertEqual(updated["enabled_sources"], ["mikan", "nyaa"])
        with self.assertRaises(ValueError):
            self.rt.update_settings({"poll_interval_minutes": 0})
        with self.assertRaises(ValueError):
            self.rt.update_settings({"enabled_sources": []})
        with self.assertRaises(ValueError):
            self.rt.update_settings({"proxy_mode": "custom", "proxy_url": ""})
        with self.assertRaises(ValueError):
            self.rt.update_settings({"max_backfill_episodes": 0})
        self.assertEqual(self.rt.int_setting("poll_interval_minutes"), 30)

    def test_proxy_settings(self):
        updated = self.rt.update_settings({"proxy_mode": "direct"})
        self.assertEqual(updated["proxy_mode"], "direct")
        updated = self.rt.update_settings({"proxy_mode": "custom", "proxy_url": "127.0.0.1:7890"})
        self.assertEqual(updated["proxy_mode"], "custom")
        self.assertEqual(self.rt.sources.proxy_label(), "自定义代理")
        # Restore direct so a later test/user does not try a possibly closed local proxy.
        self.rt.update_settings({"proxy_mode": "direct"})

    def test_subscription_defaults_and_duplicate(self):
        sub = self.rt.create_subscription({
            "title": "测试番",
            "keyword": "测试番",
            "mikan_id": "4031",
            "sources": ["mikan"],
        })
        self.assertEqual(sub["resolutions"], ["1080p", "4K"])
        self.assertEqual(sub["languages"], ["简体", "繁体", "双语"])
        self.assertTrue(sub["active"])
        # The scheduler thread is not started in unit tests, but a scan request is queued.
        self.assertTrue(self.rt.scheduler.has_pending())
        with self.assertRaises(ValueError):
            self.rt.create_subscription({
                "title": "重复番",
                "keyword": "重复番",
                "mikan_id": "4031",
                "sources": ["mikan"],
            })
        # Custom subscription needs a keyword.
        with self.assertRaises(ValueError):
            self.rt.create_subscription({"title": "没有关键词", "sources": ["mikan"]})
        with self.assertRaises(ValueError):
            self.rt.create_subscription({"title": "坏 ID", "keyword": "坏", "mikan_id": "abc", "sources": ["mikan"]})

    def test_inactive_subscription_update_does_not_queue_scan(self):
        sub = self.rt.create_subscription({"title": "测试番", "keyword": "测试番", "sources": ["mikan"]})
        self.rt.scheduler._take_pending()  # clear the scan requested by create
        self.rt.update_subscription(sub["id"], {"active": False})
        self.assertFalse(self.rt.scheduler.has_pending())

    def test_mikan_id_change_clears_catalog_and_claims(self):
        sub = self.rt.create_subscription({"title": "测试番", "keyword": "测试番", "sources": ["mikan"]})
        release_id = self.rt.db.upsert_release({
            "source": "mikan",
            "guid": "g-catalog",
            "title": "[Group] 测试番 - 01 [1080p][简体]",
            "torrent_url": "https://example.test/a.torrent",
            "languages": ["简体"],
            "resolution": "1080p",
            "episode": 1,
            "subgroup": "Group",
        })
        self.rt.db.record_catalog_releases(sub["id"], [release_id])
        self.rt.db.claim_episode(sub["id"], "ep:1", 1, release_id)
        self.assertEqual(self.rt.db.catalog_count(sub["id"]), 1)
        self.rt.scheduler._take_pending()
        self.rt.update_subscription(sub["id"], {"mikan_id": "9999"})
        self.assertEqual(self.rt.db.catalog_count(sub["id"]), 0)
        self.assertFalse(self.rt.db.episode_claimed(sub["id"], "ep:1"))
        self.assertFalse(self.rt.db.get_subscription(sub["id"])["backfill_done"])


if __name__ == "__main__":
    unittest.main()
