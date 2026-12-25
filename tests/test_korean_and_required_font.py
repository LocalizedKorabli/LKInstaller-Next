import json
import re
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from core.localizer import select_best_font
from core.utils import determine_default_l10n_lang, major2exact
from installation.installation_manager import DownloadJob, InstallationManager, InstallationTask
from installation.installation_utils import BUILTIN_LOCALE_CONFIG_CJK, get_locale_config_content
from installation.localization_sources import (
    FONT_DISPLAY_KEYS,
    FONT_IDS,
    LANG_DEFAULT_FONT,
    LANG_REQUIRED_FONTS,
    global_source_manager,
)


PLACEHOLDER_RE = re.compile(r"%[sd]")


class ImmediateRoot:
    def after(self, _delay, callback, *args):
        callback(*args)


def make_manager(tasks):
    manager = InstallationManager.__new__(InstallationManager)
    manager.root_tk = ImmediateRoot()
    manager.tasks = tasks
    manager.download_queue = Mock()
    manager.download_jobs = {}
    manager.window = Mock()
    manager._cancel_event = threading.Event()
    manager._lock = threading.Lock()
    manager._install_phase_started = False
    manager._all_finished_notified = False
    manager.is_uninstalling = False
    manager.on_complete_callback = Mock()
    return manager


class KoreanSourceAndFontTests(unittest.TestCase):
    def test_ko_source_and_routes_registered(self):
        source = global_source_manager.get_source("ko")
        self.assertIsNotNone(source)
        self.assertEqual(source.name_key, "lki.i18n.lang.ko.name")

        prod_gitee = source.get_urls("production", "gitee")
        prod_gh = source.get_urls("production", "github")
        prod_gl = source.get_urls("production", "gitlab")
        pts_gitee = source.get_urls("pts", "gitee")
        pts_gh = source.get_urls("pts", "github")
        pts_gl = source.get_urls("pts", "gitlab")

        self.assertIn("Korabli-I18n-KO", prod_gitee["mo"])
        self.assertIn("Korabli-I18n-KO", prod_gh["mo"])
        self.assertIn("korabli-i18n-ko", prod_gl["mo"])
        self.assertIn("Korabli-I18n-KO-PT", pts_gitee["mo"])
        self.assertIn("Korabli-I18n-KO-PT", pts_gh["mo"])
        self.assertIn("korabli-i18n-ko-pt", pts_gl["mo"])

    def test_warwagon_ko_is_korean_only_and_required(self):
        self.assertNotIn("WarWagon-KO", FONT_IDS)
        self.assertIn("WarWagon-KO", FONT_DISPLAY_KEYS)
        self.assertEqual(LANG_DEFAULT_FONT.get("ko"), "WarWagon-KO")
        self.assertEqual(LANG_REQUIRED_FONTS.get("ko"), ["WarWagon-KO"])
        self.assertTrue(global_source_manager.is_font_required("ko"))
        self.assertFalse(global_source_manager.is_font_required("en"))
        self.assertEqual(global_source_manager.get_allowed_font_ids("ko"), ["WarWagon-KO"])
        self.assertEqual(global_source_manager.get_allowed_font_ids("en"), FONT_IDS)

        for raw_val in ("", False, True, "SrcWagon-MainlandCN"):
            self.assertEqual(
                global_source_manager.resolve_effective_font_id("ko", raw_val),
                "WarWagon-KO",
            )

        for lang in ("en", "zh_CN", "ja"):
            self.assertNotEqual(
                global_source_manager.resolve_effective_font_id(lang, "WarWagon-KO"),
                "WarWagon-KO",
            )
            self.assertEqual(
                global_source_manager.resolve_effective_font_id(lang, "WarWagon-KO"),
                "",
            )

    def test_multiple_required_fonts_allow_selection_without_none_or_leak(self):
        multi_required = {"ko": ["WarWagon-KO", "WarHelios-KO"]}
        with patch.dict(
            "installation.localization_sources.LANG_REQUIRED_FONTS",
            multi_required,
            clear=True,
        ):
            self.assertTrue(global_source_manager.is_font_required("ko"))
            self.assertEqual(
                global_source_manager.get_allowed_font_ids("ko"),
                ["WarWagon-KO", "WarHelios-KO"],
            )
            self.assertEqual(
                global_source_manager.resolve_effective_font_id("ko", "WarHelios-KO"),
                "WarHelios-KO",
            )
            for invalid_val in ("", False, True, "SrcWagon-MainlandCN"):
                self.assertEqual(
                    global_source_manager.resolve_effective_font_id("ko", invalid_val),
                    "WarWagon-KO",
                )
            for lang in ("en", "zh_CN", "ja"):
                self.assertEqual(
                    global_source_manager.resolve_effective_font_id(lang, "WarHelios-KO"),
                    "",
                )

            instance = Mock()
            instance.name = "MKLive-KO"
            task = InstallationTask(
                instance,
                {"lang_code": "ko", "use_fonts": "WarHelios-KO", "use_ee": False, "use_mods": False},
                None,
            )
            self.assertTrue(task.fonts_required)
            self.assertEqual(task.use_fonts, "WarHelios-KO")
            self.assertEqual(task.fo_job_id, "WarHelios-KO")

    def test_preset_font_combo_locks_for_one_required_and_unlocks_for_multiple(self):
        import tkinter as tk
        from tkinter import ttk
        from core.localizer import tr
        from ui.tabs.tab_advanced import PresetManagerWindow

        root = tk.Tk()
        root.withdraw()
        try:
            win = PresetManagerWindow.__new__(PresetManagerWindow)
            win._font_combo = ttk.Combobox(root, state="readonly")
            win.use_fonts_var = tk.StringVar(value="")

            # Single required font: locked (disabled)
            win._rebuild_font_combo("ko", "")
            self.assertEqual(str(win._font_combo.cget("state")), "disabled")
            self.assertEqual(win._get_font_value(), "WarWagon-KO")
            self.assertEqual(len(win._font_combo["values"]), 1)

            # Two required fonts: unlocked (readonly), no "none" option, preserves 2nd choice
            with patch.dict(
                "installation.localization_sources.LANG_REQUIRED_FONTS",
                {"ko": ["WarWagon-KO", "WarHelios-KO"]},
                clear=True,
            ), patch.dict(
                "installation.localization_sources.FONT_DISPLAY_KEYS",
                {"WarHelios-KO": "WarHelios-KO"},
                clear=False,
            ):
                win._rebuild_font_combo("ko", "WarHelios-KO")
                self.assertEqual(str(win._font_combo.cget("state")), "readonly")
                self.assertEqual(win._get_font_value(), "WarHelios-KO")
                self.assertNotIn("", win._font_id_map)
                self.assertNotIn(tr("lki.preset.manager.font_opt.none"), win._font_combo["values"])
                self.assertEqual(len(win._font_combo["values"]), 3)

                # Invalid font for ko falls back to "Follow recommended" (True)
                win._rebuild_font_combo("ko", "SrcWagon-MainlandCN")
                self.assertIs(win._get_font_value(), True)

                # Non-required language never sees Korean fonts
                win._rebuild_font_combo("en", "WarHelios-KO")
                self.assertEqual(str(win._font_combo.cget("state")), "readonly")
                self.assertIs(win._get_font_value(), True)
                self.assertNotIn("WarWagon-KO", win._font_id_map)
                self.assertNotIn("WarHelios-KO", win._font_id_map)
        finally:
            root.destroy()

    def test_locale_config_reuses_cjk_for_korean(self):
        self.assertEqual(get_locale_config_content("ko", False), BUILTIN_LOCALE_CONFIG_CJK)
        self.assertEqual(get_locale_config_content("ko", True), BUILTIN_LOCALE_CONFIG_CJK)

    def test_ui_language_helpers_support_korean(self):
        self.assertEqual(major2exact.get("ko"), "ko")
        self.assertEqual(determine_default_l10n_lang("ko"), "ko")
        self.assertEqual(select_best_font("ko", {"Malgun Gothic", "Segoe UI"}), "Malgun Gothic")
        self.assertEqual(select_best_font("ko", {"Segoe UI"}), "Segoe UI")


class RequiredFontInstallationTests(unittest.TestCase):
    def test_installation_task_forces_warwagon_ko_for_korean(self):
        instance = Mock()
        instance.name = "MKLive-1"
        task = InstallationTask(
            instance,
            {"lang_code": "ko", "use_fonts": "", "use_ee": False, "use_mods": False},
            None,
        )
        self.assertTrue(task.fonts_required)
        self.assertEqual(task.use_fonts, "WarWagon-KO")
        self.assertEqual(task.fo_job_id, "WarWagon-KO")
        self.assertFalse(task.fo_ready)

    def test_required_font_download_failure_fails_task_without_deadlock(self):
        task = Mock()
        task.task_name = "KO Task"
        task.status = "downloading"
        task.fonts_required = True
        task.fo_ready = False
        task.log_callback = None
        task.progress_callback = None
        task.is_ready_for_install.return_value = False

        manager = make_manager([task])
        font_job = DownloadJob("WarWagon-KO", "fonts", "WarWagon-KO")
        font_job.dependent_tasks.add(task)

        worker = threading.Thread(
            target=manager._on_download_complete,
            args=(font_job, False),
            daemon=True,
        )
        worker.start()
        worker.join(timeout=1)

        self.assertFalse(worker.is_alive(), "Required font failure callback deadlocked")
        self.assertEqual(task.status, "failed")
        self.assertFalse(task.fo_ready)
        self.assertTrue(manager._all_finished_notified)
        manager.on_complete_callback.assert_called_once_with()

    def test_optional_font_download_failure_still_skips(self):
        task = Mock()
        task.task_name = "CN Task"
        task.status = "downloading"
        task.fonts_required = False
        task.fo_ready = False
        task.log_callback = None
        task.progress_callback = None
        task.is_ready_for_install.return_value = False

        manager = make_manager([task])
        font_job = DownloadJob("SrcWagon-MainlandCN", "fonts", "SrcWagon-MainlandCN")
        font_job.dependent_tasks.add(task)

        manager._on_download_complete(font_job, False)

        self.assertTrue(task.fo_ready)
        self.assertEqual(task.status, "downloading")
        manager.on_complete_callback.assert_not_called()

    def test_install_worker_fails_when_required_font_mkmod_is_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            mo_path = Path(tmp) / "global.mo"
            mo_path.write_bytes(b"mo")

            task = Mock()
            task.task_name = "KO Task"
            task.status = "installing"
            task.mo_job_id = "mo-ko"
            task.ee_job_id = None
            task.fo_job_id = "WarWagon-KO"
            task.use_fonts = "WarWagon-KO"
            task.fonts_required = True
            task.log_callback = None
            task.progress_callback = None

            manager = make_manager([task])
            mo_job = DownloadJob("mo-ko", "mo", "ko")
            mo_job.result_path = mo_path
            fo_job = DownloadJob("WarWagon-KO", "fonts", "WarWagon-KO")
            fo_job.result_path = None
            manager.download_jobs = {"mo-ko": mo_job, "WarWagon-KO": fo_job}
            manager._process_mods = Mock(return_value=(None, None))

            with patch("installation.installation_manager.utils.write_locale_config_to_temp") as mock_cfg:
                manager._install_worker(task)
                mock_cfg.assert_not_called()

            self.assertEqual(task.status, "failed")
            self.assertTrue(manager._all_finished_notified)


class LocaleConsistencyTests(unittest.TestCase):
    def test_all_locales_match_en_keys_and_placeholders(self):
        locales_dir = Path(__file__).resolve().parent.parent / "src" / "resources" / "locales"
        en_data = json.loads((locales_dir / "en.json").read_text(encoding="utf-8"))
        en_keys = set(en_data.keys())

        expected_langs = ("de", "en", "es", "ja", "ko", "ru", "zh_CN", "zh_TW")
        for lang in expected_langs:
            path = locales_dir / f"{lang}.json"
            self.assertTrue(path.is_file(), f"Missing locale file: {path}")
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(set(data.keys()), en_keys, f"Key mismatch in {lang}.json")
            for key, en_val in en_data.items():
                self.assertEqual(
                    PLACEHOLDER_RE.findall(data[key]),
                    PLACEHOLDER_RE.findall(en_val),
                    f"Placeholder mismatch in {lang}.json for {key}: {data[key]!r} vs {en_val!r}",
                )


if __name__ == "__main__":
    unittest.main()
