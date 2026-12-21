# -*- coding: utf-8 -*-
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from animeauto.clients import (
    ClientError,
    client_launch_args,
    parse_exe_from_command,
    resolve_client,
)
from animeauto.runtime import Runtime
from animeauto.sender import _trim_magnet


class ClientHelperTests(unittest.TestCase):
    def test_parse_exe_from_command(self):
        self.assertEqual(
            parse_exe_from_command(r'"D:\Thunder\program\Thunder.exe" "%1" -StartType:magnet'),
            r"D:\Thunder\program\Thunder.exe",
        )
        self.assertEqual(
            parse_exe_from_command(r'"D:\Thunder\Program\Thunder.exe,0"'),
            r"D:\Thunder\Program\Thunder.exe",
        )
        self.assertEqual(parse_exe_from_command(r'"C:\Program Files\BitComet\BitComet.exe"'), r"C:\Program Files\BitComet\BitComet.exe")

    def test_launch_args(self):
        self.assertEqual(
            client_launch_args("thunder", r"C:\Thunder\Thunder.exe", r"C:\cache\a.torrent", False),
            [r"C:\Thunder\Thunder.exe", r"C:\cache\a.torrent", "-StartType:torrent"],
        )
        self.assertEqual(
            client_launch_args("thunder", r"C:\Thunder\Thunder.exe", "magnet:?xt=urn:btih:ABC", True),
            [r"C:\Thunder\Thunder.exe", "magnet:?xt=urn:btih:ABC", "-StartType:magnet"],
        )
        self.assertEqual(
            client_launch_args("bitcomet", r"C:\BitComet\BitComet.exe", "magnet:?xt=urn:btih:ABC", True),
            [r"C:\BitComet\BitComet.exe", "--url", "magnet:?xt=urn:btih:ABC", "--silent"],
        )
        self.assertEqual(
            client_launch_args("bitcomet", r"C:\BitComet\BitComet.exe", r"C:\cache\a.torrent", False),
            [r"C:\BitComet\BitComet.exe", r"C:\cache\a.torrent", "--silent"],
        )

    def test_trim_magnet_keeps_identity_and_limits_trackers(self):
        trackers = "".join("&tr=" + "udp%3A%2F%2Ftracker{}.test%3A80".format(i) for i in range(30))
        magnet = "magnet:?xt=urn:btih:ABCDEF&dn=Test%20Show" + trackers
        trimmed = _trim_magnet(magnet)
        self.assertIn("ABCDEF", trimmed)
        self.assertIn("Test%20Show", trimmed)
        self.assertLess(len(trimmed), len(magnet))
        self.assertEqual(trimmed.count("&tr="), 8)

    def test_resolve_client_with_override(self):
        detection = {
            "thunder": {"found": False, "path": ""},
            "bitcomet": {"found": False, "path": ""},
        }
        with tempfile.TemporaryDirectory(prefix="bp-client-") as tmp:
            fake = Path(tmp) / "BitComet.exe"
            fake.write_bytes(b"MZ")
            resolved = resolve_client({"download_client": "auto", "client_path": str(fake)}, detection)
            self.assertEqual(resolved["key"], "bitcomet")
            with self.assertRaises(ClientError):
                resolve_client({"download_client": "auto", "client_path": str(Path(tmp) / "nope.exe")}, detection)
            with self.assertRaises(ClientError):
                resolve_client({"download_client": "auto", "client_path": ""}, detection)


class SenderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="bp-sender-")
        base = Path(self.tmp.name)
        self.rt = Runtime(base, data_dir=base / "data")
        fake = base / "fake_thunder.exe"
        fake.write_bytes(b"MZ")
        self.rt.update_settings({"download_client": "thunder", "client_path": str(fake)})
        self.release_id = self.rt.db.upsert_release({
            "source": "mikan",
            "guid": "sender-test",
            "title": "[Group] Test Show - 01 [1080p][简体]",
            "link": "",
            "torrent_url": "magnet:?xt=urn:btih:ABCDEF&dn=Test&tr=udp%3A%2F%2Ftracker.test%3A80",
            "languages": ["简体"],
            "resolution": "1080p",
            "episode": 1,
            "subgroup": "Group",
        })

    def tearDown(self):
        try:
            self.rt.scheduler.stop()
        except Exception:
            pass
        self.rt.sender.shutdown()
        self.rt.db.close()
        self.tmp.cleanup()

    def wait_task(self, task_id, timeout=5.0):
        deadline = time.time() + timeout
        task = None
        while time.time() < deadline:
            task = self.rt.db.get_download(task_id)
            if task and task["status"] in ("completed", "failed"):
                return task
            time.sleep(0.05)
        return task

    def test_manual_send_and_resend(self):
        with patch("animeauto.sender.launch_client") as launch:
            task, created = self.rt.sender.submit(self.release_id, None)
            self.assertTrue(created)
            final = self.wait_task(task["id"])
            self.assertEqual(final["status"], "completed")
            self.assertIn("迅雷", final["note"])
            launch.assert_called_once()
            client, target = launch.call_args.args
            self.assertEqual(client["key"], "thunder")
            self.assertTrue(launch.call_args.kwargs.get("is_magnet"))
            self.assertTrue(target.startswith("magnet:?xt=urn:btih:ABCDEF"))
            self.assertEqual(target.count("&tr="), 1)

            # Manual sends are intentional and may be repeated.
            task2, created2 = self.rt.sender.submit(self.release_id, None)
            self.assertTrue(created2)
            self.assertNotEqual(task2["id"], task["id"])
            final2 = self.wait_task(task2["id"])
            self.assertEqual(final2["status"], "completed")
            self.assertEqual(launch.call_count, 2)

    def test_missing_client_raises(self):
        with patch.object(self.rt, "resolve_client_checked", side_effect=ClientError("未检测到迅雷")):
            with self.assertRaises(ClientError):
                self.rt.sender.submit(self.release_id, None)


if __name__ == "__main__":
    unittest.main()
