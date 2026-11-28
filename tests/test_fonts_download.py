import builtins
import threading
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from installation import installation_utils
from installation.installation_manager import DownloadJob, InstallationManager
from installation.localization_sources import global_source_manager


class FontsDownloadTests(unittest.TestCase):
    def setUp(self):
        self.manager = InstallationManager.__new__(InstallationManager)
        self.manager._cancel_event = threading.Event()
        self.manager.window = None
        self.manager.download_routes_priority = ["gitlab", "github", "cloudflare", "tencent", "gitee"]
        self.task = SimpleNamespace(
            task_name="TestTask",
            log_callback=None,
            progress_callback=None,
            root_tk=None,
        )

    def test_get_global_asset_urls_does_not_fallback_to_unrelated_routes(self):
        self.assertIsNone(global_source_manager.get_global_asset_urls("fonts", "gitlab"))
        self.assertIsNotNone(global_source_manager.get_global_asset_urls("fonts", "cloudflare"))
        self.assertEqual(global_source_manager.get_global_asset_routes("fonts"), ["cloudflare"])

    def test_download_fonts_only_attempts_configured_font_routes(self):
        with TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            job = DownloadJob("SrcWagon-MainlandCN", "fonts", "zh_CN")
            metadata_resp = Mock()
            metadata_resp.json.return_value = {"fonts": {"SrcWagon-MainlandCN": {"version": "1.0.0"}}}

            with patch.object(installation_utils, "FONTS_CACHE", temp_root / "cache"), \
                 patch.object(installation_utils, "TEMP_DIR", temp_root / "temp"), \
                 patch("installation.installation_manager.requests.get", return_value=metadata_resp) as mock_get, \
                 patch.object(self.manager, "_download_file_with_retry", return_value=False) as mock_dl:
                ok, path = self.manager._download_fonts(job, self.task)

            self.assertFalse(ok)
            self.assertIsNone(path)
            self.assertEqual(mock_get.call_count, 1)
            self.assertEqual(mock_dl.call_count, 1)

    def test_download_fonts_stops_immediately_on_import_error(self):
        with TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            job = DownloadJob("SrcWagon-MainlandCN", "fonts", "zh_CN")
            metadata_resp = Mock()
            metadata_resp.json.return_value = {"fonts": {"SrcWagon-MainlandCN": {"version": "1.0.0"}}}

            real_import = builtins.__import__

            def fake_import(name, *args, **kwargs):
                if name == "py7zr":
                    raise ModuleNotFoundError("No module named 'asyncio'", name="asyncio")
                return real_import(name, *args, **kwargs)

            fake_routes = {
                "cloudflare": {
                    "metadata": "https://example.invalid/meta1.json",
                    "download_template": "https://example.invalid/1/{font_id}.7z",
                },
                "backup": {
                    "metadata": "https://example.invalid/meta2.json",
                    "download_template": "https://example.invalid/2/{font_id}.7z",
                },
            }

            with patch.dict(global_source_manager.global_assets, {"fonts": fake_routes}, clear=False), \
                 patch.object(installation_utils, "FONTS_CACHE", temp_root / "cache"), \
                 patch.object(installation_utils, "FONTS_UNPACK_TEMP", temp_root / "unpack"), \
                 patch.object(installation_utils, "TEMP_DIR", temp_root / "temp"), \
                 patch("installation.installation_manager.requests.get", return_value=metadata_resp) as mock_get, \
                 patch.object(self.manager, "_download_file_with_retry", return_value=True), \
                 patch("builtins.__import__", side_effect=fake_import):
                ok, path = self.manager._download_fonts(job, self.task)

            self.assertFalse(ok)
            self.assertIsNone(path)
            self.assertEqual(mock_get.call_count, 1)

    def test_download_fonts_throttles_progress_logs(self):
        with TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            job = DownloadJob("SrcWagon-MainlandCN", "fonts", "zh_CN")
            metadata_resp = Mock()
            metadata_resp.json.return_value = {"fonts": {"SrcWagon-MainlandCN": {"version": "1.0.0"}}}

            def fake_download(url, dest, prefix, timeout, on_progress=None):
                # Multiple chunks mapping to pct=0, 0, 20, 20, 40, 40
                for downloaded in (10, 20, 500, 505, 1000, 1000):
                    on_progress(downloaded, 1000)
                return False

            with patch.object(installation_utils, "FONTS_CACHE", temp_root / "cache"), \
                 patch.object(installation_utils, "TEMP_DIR", temp_root / "temp"), \
                 patch("installation.installation_manager.requests.get", return_value=metadata_resp), \
                 patch.object(self.manager, "_download_file_with_retry", side_effect=fake_download), \
                 patch("installation.installation_manager._log_task") as mock_log_task:
                self.manager._download_fonts(job, self.task)

            progress_calls = [c.args[2] for c in mock_log_task.call_args_list if len(c.args) >= 3]
            self.assertEqual(progress_calls, [50, 70, 90])


if __name__ == "__main__":
    unittest.main()
