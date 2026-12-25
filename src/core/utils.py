#  LKInstaller Next, a blazing-speed localization installer for Mir Korabley
#  Copyright (C) 2025 LocalizedKorabli <localizedkorabli@outlook.com>
#
#  This program is free software: you can redistribute it and/or modify
#  it under the terms of the GNU Affero General Public License as published by
#  the Free Software Foundation, either version 3 of the License, or
#  (at your option) any later version.
#
#  This program is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#  GNU Affero General Public License for more details.
#
#  You should have received a copy of the GNU Affero General Public License
#  along with this program.  If not, see <https://www.gnu.org/licenses/>.
import locale
import os
import shutil
import sys
import time
import tkinter as tk
from pathlib import Path
from typing import Optional, Tuple, Set, Dict, List

from core import dirs
from core.logger import log as logger_log

major2exact: Dict[str, str] = {
    'zh': 'zh_CN',
    'en': 'en',
    'ko': 'ko',
}

MSIX_STORE_URL = 'ms-windows-store://pdp/?ProductId=9P6S2T9MJTXQ'

_msix_cache: Optional[bool] = None

def is_running_as_msix() -> bool:
    """
    检测当前进程是否以 MSIX 包身份运行。
    使用 GetCurrentPackageFullName Win32 API：
    - 返回 ERROR_INSUFFICIENT_BUFFER (122) → 有包身份 → MSIX
    - 返回 APPMODEL_ERROR_NO_PACKAGE (15700) → 无包身份 → 普通 EXE
    结果会缓存，多次调用无额外开销。
    """
    global _msix_cache
    if _msix_cache is not None:
        return _msix_cache
    try:
        import ctypes
        import ctypes.wintypes
        length = ctypes.c_uint32(0)
        rc = ctypes.windll.kernel32.GetCurrentPackageFullName(ctypes.byref(length), None)
        _msix_cache = (rc != 15700)  # 15700 = APPMODEL_ERROR_NO_PACKAGE
    except Exception:
        _msix_cache = False
    return _msix_cache


ALIAS_NAME = "LKNext.exe"


def register_app_paths_alias():
    """
    在 Windows 注册表 App Paths 下注册 LKNext.exe 别名，
    使非 MSIX 版也能被 Task Scheduler 以 LKNext.exe 解析到实际路径。
    HKCU 无需管理员权限，用户级生效。

    MSIX 版有系统原生 App ExecutionAlias，无需此注册，
    且若同时安装 MSIX，MSIX 的 ExecutionAlias 优先级高于 App Paths。
    """
    if is_running_as_msix():
        return True

    try:
        import winreg
    except ImportError:
        return False

    try:
        # 检查是否已有 MSIX ExecutionAlias 注册（Windows 10+）
        try:
            ks = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\AppModel\Repository\Extensions\windows.appExecutionAlias",
                0, winreg.KEY_READ
            )
            logger_log("Warning: MSIX version detected alongside non-MSIX. "
                        "Both versions share the 'LKNext.exe' alias; scheduled tasks "
                        "may launch the MSIX version instead of this one.")
            winreg.CloseKey(ks)
        except FileNotFoundError:
            pass
        except Exception:
            pass

        subkey = r"Software\Microsoft\Windows\CurrentVersion\App Paths\LKNext.exe"
        key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, subkey)
        winreg.SetValueEx(key, "", 0, winreg.REG_SZ, sys.executable)
        winreg.SetValueEx(key, "Path", 0, winreg.REG_SZ, str(Path(sys.executable).parent))
        winreg.CloseKey(key)
        logger_log(f"App Paths alias registered: {sys.executable} -> LKNext.exe")
        return True
    except Exception as e:
        logger_log(f"Warning: Could not register App Paths alias: {e}")
        return False


def get_system_language_codes() -> Tuple[Optional[str], Optional[str]]:
    try:
        default_locale = locale.getdefaultlocale()
        if default_locale and default_locale[0]:
            exact_lang = default_locale[0].replace('-', '_')
            major_lang = exact_lang.split('_')[0].lower()
            return exact_lang, major_lang

    except Exception as e:
        logger_log(f'Error getting system locale: {e}')
        return None, None

    return None, None


# --- (新增：时区检查) ---
def is_system_gmt8_timezone() -> bool:
    """检查本地系统时区是否为 GMT+8。"""
    try:
        # time.timezone 返回 UTC 以西的偏移秒数。
        # 对于 GMT+8（中国），在非夏令时期间，该值应为 -28800。
        is_dst = time.daylight and time.localtime().tm_isdst
        offset_seconds = -time.altzone if is_dst else -time.timezone

        if offset_seconds == 28800:  # 8 * 60 * 60
            return True
    except Exception as e:
        logger_log(f"Error checking timezone: {e}")
    return False


# --- (新增结束) ---


'''
Returns sets of exact languages and major languages.
'''


def gather_locales() -> Tuple[Set[str], Set[str]]:
    exact = set([])
    major = set([])
    for _locale in os.listdir(dirs.base_path.joinpath('resources/locales')):
        if not _locale.endswith('.json'):
            continue
        _locale = _locale.replace('.json', '')
        exact.add(_locale)
        major.add(_locale.split('_')[0])
    return exact, major


def select_locale_by_system_lang_code():
    exact, major = get_system_language_codes()
    available_exact, available_major = gather_locales()
    if exact and exact in available_exact:
        return exact
    elif major and major in available_major:
        return major2exact.get(major, 'en')
    else:
        return 'en'


def determine_default_l10n_lang(ui_lang: str) -> str:
    """
    根据 UI 语言确定默认的*本地化*语言。
    """
    mapping = {
        'zh_CN': 'zh_CN',
        'zh_TW': 'zh_TW',
        'ja': 'ja',
        'ko': 'ko',
    }

    # 回退到 'en'
    return mapping.get(ui_lang, 'en')


def scale_dpi(widget: tk.Misc, value: int) -> int:
    """
    使用存储在 Toplevel 上的缩放因子来缩放像素值。
    """
    try:
        # 获取存储在根窗口上的 scaling_factor

        scaling_factor = widget.winfo_toplevel().scaling_factor
        return int(value * scaling_factor)
    except Exception:
        # 如果 scaling_factor 不存在，则回退
        return value


def get_configured_proxies():
    """
    从全局设置中读取代理配置，返回 (proxies_dict, auth) 元组。
    - proxies_dict: requests 的 proxies 参数 (不含凭据)
    - auth: requests.auth.HTTPProxyAuth 或 None
    - 'system':   返回 (None, None)，由 requests 自行读取环境变量代理
    - 'disabled': 返回 ({'http': '', 'https': ''}, None)
    """
    import requests
    from requests.auth import HTTPProxyAuth
    from core import settings
    from core.localizer import tr

    proxy_mode = settings.global_settings.get('proxy.mode', 'system')

    if proxy_mode == 'system':
        return None, None

    if proxy_mode == 'disabled':
        return {'http': '', 'https': ''}, None

    if proxy_mode == 'manual':
        host = settings.global_settings.get('proxy.host', '')
        port = settings.global_settings.get('proxy.port', '')
        user = settings.global_settings.get('proxy.user', '')
        password = settings.global_settings.get('proxy.password', '')

        if not host or not port:
            logger_log(tr('lki.proxy.warn.manual_no_host'))
            return {'http': '', 'https': ''}, None

        proxy_url = f"http://{host}:{port}"

        auth = HTTPProxyAuth(user, password) if (user and password) else None

        return {
            'http': proxy_url,
            'https': proxy_url
        }, auth

    return None, None


def copy_with_log(src: Path, dst: Path, *, follow_symlinks=True):
    shutil.copy(src, dst, follow_symlinks=True)
    logger_log(f'Copying {str(src.absolute())} to {str(dst.absolute())}...')


def _get_prioritized_update_routes() -> List[Dict[str, str]]:
    """
    获取按优先级排序的更新线路列表。
    列表中的每一项都是一个字典 {'version': url, 'download': url}。
    """
    from core import settings
    from installation.localization_sources import LKI_UPDATE_ROUTES

    priority_keys = settings.global_settings.get('download_routes_priority', [])

    sorted_routes = []
    added_keys = set()

    # 1. 添加设置中指定的优先线路
    for key in priority_keys:
        if key in LKI_UPDATE_ROUTES and key not in added_keys:
            sorted_routes.append(LKI_UPDATE_ROUTES[key])
            added_keys.add(key)

    # 2. 如果设置中遗漏了某些线路，将其补充在最后 (作为安全回退)
    for key, route in LKI_UPDATE_ROUTES.items():
        if key not in added_keys:
            sorted_routes.append(route)

    return sorted_routes


# --- (NEW) Update Logic ---
def update_worker(window, root_tk: tk.Tk):
    """
    在工作线程中执行更新检查和下载。
    支持多线路故障转移 (Fallback)。
    通过检查 window.is_cancelled() 来支持取消。
    """
    import requests
    import semver
    import subprocess
    import threading
    from core import constants
    from core.localizer import tr  # 局部导入
    from tkinter import messagebox  # 局部导入
    from core import settings

    # (新增导入)
    from pathlib import Path

    UPDATE_DIR = dirs.TEMP_DIR / 'updates'
    INSTALLER_PATH = UPDATE_DIR / 'lki_setup.exe'

    # 辅助函数：安全地更新UI
    ui_log = lambda msg, p: root_tk.after(0, window.update_task_progress, tr('lki.update.title'), p, msg)

    def _download_and_run(remote_ver_str: str, proxies: Optional[dict], proxy_auth, routes_list: List[Dict[str, str]]):
        """
        下载部分，在用户确认后在*新*线程中运行。
        会在 routes_list 中依次尝试下载，直到成功。
        """
        try:
            if window.is_cancelled():
                return

            download_success = False

            # --- 遍历所有线路进行下载 ---
            for route in routes_list:
                if window.is_cancelled():
                    ui_log(tr('lki.install.status.cancelled'), 100)
                    return

                download_url = route.get('download')
                if not download_url:
                    continue

                try:
                    ui_log(tr('lki.update.status.downloading') + f" ({remote_ver_str})...", 20)
                    logger_log(f"Attempting update download from: {download_url}")

                    # 下载
                    dl_resp = requests.get(download_url, stream=True, proxies=proxies, auth=proxy_auth, timeout=30)
                    dl_resp.raise_for_status()

                    total_size = int(dl_resp.headers.get('content-length', 0))
                    downloaded = 0

                    with open(INSTALLER_PATH, 'wb') as f:
                        for chunk in dl_resp.iter_content(chunk_size=8192):
                            if window.is_cancelled():
                                ui_log(tr('lki.install.status.cancelled'), 100)
                                return

                            f.write(chunk)
                            downloaded += len(chunk)
                            if total_size > 0:
                                progress = 20 + (downloaded / total_size) * 70  # 进度从 20% 到 90%
                                ui_log(tr('lki.update.status.downloading'), progress)

                    # 如果代码走到这里，说明下载成功
                    download_success = True
                    break  # 跳出循环

                except Exception as e:
                    logger_log(f"Download failed from {download_url}: {e}")
                    # 继续尝试下一个线路
                    continue

            # --- 循环结束 ---

            if not download_success:
                # 所有线路都失败
                error_msg = tr('lki.update.status.download_failed') % "All routes failed"
                ui_log(error_msg, 100)
                root_tk.after(0, window.mark_task_complete, tr('lki.update.title'), False, error_msg)
                return

            if window.is_cancelled():
                return

            ui_log(tr('lki.update.status.starting_update'), 95)

            # 启动并退出
            try:
                # 1. 获取当前 .exe 所在的目录 (sys.executable)
                current_install_dir = Path(sys.executable).parent

                # 2. 获取当前语言
                current_lang = settings.global_settings.language

                # 3. 构建参数
                args_list = [
                    str(INSTALLER_PATH),
                    '/SILENT',
                    f'/DIR={str(current_install_dir)}',
                    f'/LANG={current_lang}',
                    '/MERGETASKS="!desktopicon"'
                ]

                logger_log(f"Starting updater with args: {args_list}")

                # 4. 使用新的参数列表启动更新程序
                subprocess.Popen(args_list)

                # 5. 通知主应用在 500 毫秒后退出
                root_tk.after(500, root_tk.destroy)

            except Exception as e:
                ui_log(tr('lki.update.error.start_failed') % e, 100)
                root_tk.after(0, window.mark_task_complete, tr('lki.update.title'), False,
                              tr('lki.update.error.start_failed') % e)

        except Exception as e:
            if window.is_cancelled():
                ui_log(tr('lki.install.status.cancelled'), 100)
                return
            import traceback
            traceback.print_exc()
            error_msg = tr('lki.update.status.download_failed') % str(e)
            ui_log(error_msg, 100)
            root_tk.after(0, window.mark_task_complete, tr('lki.update.title'), False, error_msg)

    def _check_version_and_ask():
        """检查版本的主逻辑（在初始线程中运行）。"""
        try:
            os.makedirs(UPDATE_DIR, exist_ok=True)
            if window.is_cancelled(): return

            ui_log(tr('lki.update.status.checking'), 10)
            proxies, proxy_auth = get_configured_proxies()

            # 获取排序后的线路列表
            update_routes = _get_prioritized_update_routes()

            remote_version = None

            # --- 遍历线路查询版本 ---
            for route in update_routes:
                if window.is_cancelled(): return

                version_url = route.get('version')
                if not version_url: continue

                try:
                    logger_log(f"Checking version from: {version_url}")
                    resp = requests.get(version_url, timeout=10, proxies=proxies, auth=proxy_auth)
                    resp.raise_for_status()

                    data = resp.json()
                    ver_candidate = data.get('version')

                    if ver_candidate and semver.VersionInfo.is_valid(ver_candidate):
                        remote_version = ver_candidate
                        logger_log(f"Found valid version {remote_version} via {version_url}")
                        break  # 成功获取，停止尝试其他线路

                except Exception as e:
                    logger_log(f"Version check failed for {version_url}: {e}")
                    continue
            # --- 循环结束 ---

            if not remote_version:
                # 所有线路都无法获取版本
                ui_log(tr('lki.update.error.check_failed') % "All routes failed", 100)
                root_tk.after(0, window.mark_task_complete, tr('lki.update.title'), False,
                              tr('lki.update.error.check_failed') % "All routes failed")
                return

            if semver.compare(remote_version, constants.APP_VERSION) > 0:
                # 发现新版本。必须在主线程中询问用户。

                def _ask_on_main_thread():
                    """此函数由 root_tk.after() 在主线程上调用。"""
                    if window.is_cancelled(): return

                    try:
                        proceed = messagebox.askyesno(
                            tr('lki.update.confirm.title'),
                            tr('lki.update.confirm.message') % (remote_version, constants.APP_VERSION),
                            parent=window
                        )
                    except tk.TclError:  # 窗口可能已关闭
                        return

                    if proceed:
                        # 在新线程中开始下载，并传入所有的线路列表以供重试
                        threading.Thread(
                            target=_download_and_run,
                            args=(remote_version, proxies, proxy_auth, update_routes),
                            daemon=True
                        ).start()
                    else:
                        # 用户点击了"否"
                        ui_log(tr('lki.install.status.cancelled'), 100)
                        root_tk.after(1000, window.destroy)

                root_tk.after(0, _ask_on_main_thread)

            else:
                # 已经是最新版本
                ui_log(tr('lki.update.status.latest'), 100)
                root_tk.after(0, window.mark_task_complete, tr('lki.update.title'), True,
                              tr('lki.update.status.latest'))
                root_tk.after(2000, window.destroy)

        except Exception as e:
            if window.is_cancelled():
                ui_log(tr('lki.install.status.cancelled'), 100)
                return

            import traceback
            traceback.print_exc()
            error_msg = tr('lki.update.error.check_failed') % str(e)
            ui_log(error_msg, 100)
            root_tk.after(0, window.mark_task_complete, tr('lki.update.title'), False, error_msg)

    # 启动检查版本线程
    _check_version_and_ask()


# ── 快捷方式 / 计划任务 公用辅助 ──────────────────────────────

# Windows 不允许在任务名和文件名中使用的字符
_TASK_NAME_INVALID_CHARS = set('/\\:?*"<>|')

def sanitize_task_name(name: str) -> str:
    """
    将任意字符串清洗为 Windows Task Scheduler 和文件名均安全的文本。
    替换非法字符为 '_'，并折叠连续空白。
    """
    cleaned = []
    for ch in name:
        if ch in _TASK_NAME_INVALID_CHARS:
            cleaned.append('_')
        else:
            cleaned.append(ch)
    result = ''.join(cleaned)
    # 折叠连续的 '_' 和空白
    import re
    result = re.sub(r'[_\s]+', '_', result)
    # 去掉首尾的 '_' 和空白
    result = result.strip('_ ')
    return result or 'Task'


def validate_time_str(time_str: str) -> str:
    """
    验证并规范化 HH:MM 格式的时间字符串。
    返回规范化后的 'HH:MM'，若无效则抛出 ValueError。
    """
    time_str = time_str.strip()
    if ':' not in time_str:
        raise ValueError("Time must be in HH:MM format")
    parts = time_str.split(':')
    if len(parts) != 2:
        raise ValueError("Time must be in HH:MM format")
    h_str, m_str = parts
    if not h_str.isdigit() or not m_str.isdigit():
        raise ValueError("Hours and minutes must be digits")
    h, m = int(h_str), int(m_str)
    if h < 0 or h > 23:
        raise ValueError("Hours must be 0-23")
    if m < 0 or m > 59:
        raise ValueError("Minutes must be 0-59")
    return f"{h:02d}:{m:02d}"
