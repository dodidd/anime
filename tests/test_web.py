# -*- coding: utf-8 -*-
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from animeauto.clients import ClientError
from animeauto.runtime import Runtime
from animeauto.web import create_app


class WebApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="bp-web-")
        base = Path(self.tmp.name)
        self.rt = Runtime(base, data_dir=base / "data")
        fake = base / "fake_thunder.exe"
        fake.write_bytes(b"MZ")
        self.rt.update_settings({"download_client": "thunder", "client_path": str(fake)})
        self.app = create_app(self.rt)
        self.app.testing = True
        self.client = self.app.test_client()

    def tearDown(self):
        try:
            self.rt.scheduler.stop()
        except Exception:
            pass
        self.rt.sender.shutdown()
        self.rt.db.close()
        self.tmp.cleanup()

    def make_release(self, guid, title, episode, source="mikan", magnet=False):
        return self.rt.db.upsert_release({
            "source": source,
            "guid": guid,
            "title": title,
            "link": "",
            "torrent_url": (
                "magnet:?xt=urn:btih:ABCDEF&dn=Test&tr=udp%3A%2F%2Ftracker.test%3A80"
                if magnet else "https://example.test/{}.torrent".format(guid)
            ),
            "languages": ["简体"],
            "resolution": "720p" if "720p" in title else "1080p",
            "episode": episode,
            "subgroup": "Group",
        })

    def test_status_and_settings_expose_client(self):
        status = self.client.get("/api/status").get_json()
        self.assertTrue(status["client"]["available"])
        self.assertEqual(status["client"]["key"], "thunder")
        settings = self.client.get("/api/settings").get_json()
        self.assertEqual(settings["settings"]["download_client"], "thunder")
        self.assertTrue(settings["client"]["available"])
        self.assertIn("torrent_cache", settings["paths"])
        self.assertNotIn("downloads", settings["paths"])

    def test_episode_list_grouping_and_send(self):
        sub = self.rt.create_subscription({
            "title": "测试番",
            "keyword": "测试番",
            "sources": ["mikan"],
            "auto_download": False,
            "backfill": False,
        })
        r11 = self.make_release("ep-11-1080", "[Group] 测试番 - 11 [1080p][简体]", 11)
        r12a = self.make_release("ep-12-1080", "[GroupA] 测试番 - 12 [1080p][简体]", 12)
        r12b = self.make_release("ep-12-720", "[GroupB] 测试番 - 12 [720p][简体]", 12, magnet=True)
        self.rt.db.record_catalog_releases(sub["id"], [r11, r12a, r12b])

        data = self.client.get("/api/subscriptions/{}/episodes".format(sub["id"])).get_json()
        self.assertFalse(data["pending"])
        self.assertEqual([group["label"] for group in data["episodes"]], ["第 12 集", "第 11 集"])
        self.assertEqual(len(data["episodes"][0]["releases"]), 2)
        self.assertEqual(data["episodes"][0]["best_release_id"], r12a)
        self.assertEqual(data["episodes"][1]["releases"][0]["id"], r11)
        self.assertTrue(data["client"]["available"])

        with patch("animeauto.sender.launch_client") as launch:
            response = self.client.post("/api/releases/{}/send".format(r12b), json={})
            payload = response.get_json()
            self.assertEqual(response.status_code, 200)
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["task"]["status"], "completed")
            launch.assert_called_once()
            self.assertEqual(launch.call_args.kwargs.get("is_magnet"), True)

        data = self.client.get("/api/subscriptions/{}/episodes".format(sub["id"])).get_json()
        self.assertTrue(data["episodes"][0]["sent"])
        # A manual send from the episode list counts as sent for the subscription too.
        items = self.client.get("/api/subscriptions").get_json()["items"]
        mine = [item for item in items if item["id"] == sub["id"]][0]
        self.assertEqual(mine["downloaded_count"], 1)

    def test_episode_list_empty_and_pending(self):
        sub = self.rt.create_subscription({
            "title": "空订阅", "keyword": "空订阅", "sources": ["mikan"], "auto_download": False, "backfill": False,
        })
        self.rt.scheduler._take_pending()
        data = self.client.get("/api/subscriptions/{}/episodes".format(sub["id"])).get_json()
        self.assertEqual(data["episodes"], [])
        self.assertFalse(data["pending"])
        self.assertIn("还没有剧集数据", data["message"])

    def test_missing_client_returns_clear_error(self):
        sub = self.rt.create_subscription({
            "title": "测试番", "keyword": "测试番", "sources": ["mikan"], "auto_download": False, "backfill": False,
        })
        release_id = self.make_release("ep-1", "[Group] 测试番 - 01 [1080p][简体]", 1)
        with patch.object(self.rt, "resolve_client_checked", side_effect=ClientError("未检测到迅雷或 BitComet")):
            response = self.client.post("/api/releases/{}/send".format(release_id), json={})
            self.assertEqual(response.status_code, 400)
            self.assertIn("未检测到", response.get_json()["error"])


if __name__ == "__main__":
    unittest.main()
