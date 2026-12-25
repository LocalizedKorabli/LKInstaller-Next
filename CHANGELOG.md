# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.2.3] - 2026-12-25

### Added
- Added Korean (`ko`) localization package support with GitHub, GitLab, and Gitee mirrors for both Live (`Korabli-I18n-KO`) and Public Test (`Korabli-I18n-KO-PT`).
- Added full Korean installer UI localization (`ko.json`), `Malgun Gothic` vector UI font selection, default Korean localization mapping, and MSIX `ko-KR` localized resources.
- Added Korean-exclusive mandatory `WarWagon-KO` font optimization pack support via extensible per-language required font lists (`LANG_REQUIRED_FONTS`), reusing CJK `locale_config.xml` (`fonts="CN"`).

### Changed
- Locked font selection in the preset manager when a language requires a single exclusive font, and automatically unlock without a "Do not install" option when multiple exclusive fonts are configured.
- Aborted installation with an explicit error instead of skipping when a required font pack fails to download, unpack, or install.

## [1.2.2] - 2026-11-29

### Added
- Added German (`docs/de/README.md`) and Spanish (`docs/es/README.md`) documentation with updated language links across all READMEs.
- Added automated release mirror sync workflow (`.github/workflows/sync-release.yml`) for Cloudflare R2 and Tencent Cloud COS.

### Changed
- Reorganized repository layout into `src/` for application source/resources and `packaging/` for EXE and MSIX build scripts/assets ([#8](https://github.com/LocalizedKorabli/LKInstaller-Next/pull/8)).
- Styled primary action buttons (Game tab "Install" and preset manager "Save and Select") with Azure's `Accent.TButton` and white foreground text across both light and dark themes.

### Fixed
- Bundled `asyncio` and `py7zr` in Nuitka EXE and MSIX builds to fix `ModuleNotFoundError: No module named 'asyncio'` when repacking font optimization archives ([#10](https://github.com/LocalizedKorabli/LKInstaller-Next/pull/10), closes [#9](https://github.com/LocalizedKorabli/LKInstaller-Next/issues/9)).
- Stopped `get_global_asset_urls()` from silently falling back to unrelated routes on font downloads, added fail-fast handling for missing dependencies, and throttled font download progress logs ([#10](https://github.com/LocalizedKorabli/LKInstaller-Next/pull/10), closes [#9](https://github.com/LocalizedKorabli/LKInstaller-Next/issues/9)).
- Removed duplicate colon on the font optimization label in the Advanced tab.

## [1.2.1] - 2026-11-27

### Added
- Centered empty-state guide and clickable auto-import button in the game instance list when no instances are configured ([#5](https://github.com/LocalizedKorabli/LKInstaller-Next/pull/5)).
- ETag-based conditional caching mechanism and unit tests for ExperienceEnhancement (`ee.zip`) downloads.
- Pure Windows SDK MSIX packaging pipeline (`_compile_msix.py`, `msix/`) and GitHub Actions workflow (`.github/workflows/build.yml`) with Nuitka `clcache` caching and Inno Setup EXE builds.

### Changed
- Renamed the localization helper from `_` to `tr` across all modules to prevent shadowing collisions with Python throwaway variables ([#7](https://github.com/LocalizedKorabli/LKInstaller-Next/pull/7)).
- Updated `_compile.py` to sign via the Windows Certificate Store (`/sha1`), auto-detect per-user Inno Setup installations, and support `--skip-nuitka` / `--no-sign` flags.
- Bundled Simplified and Traditional Chinese `.isl` files in `inno/Languages/`.

### Fixed
- Stream-repack `ee.zip` directly into `ee.mkmod` (`ZIP_STORED`) without extracting to disk, eliminating Windows 260-character `MAX_PATH` failures ([#4](https://github.com/LocalizedKorabli/LKInstaller-Next/pull/4), closes [#1](https://github.com/LocalizedKorabli/LKInstaller-Next/issues/1)).
- Select language-appropriate vector UI fonts (`Microsoft YaHei UI`, `Microsoft JhengHei UI`, `Yu Gothic UI`, `Segoe UI`) instead of overriding Windows 11 to `Segoe UI`, preventing bitmap SimSun fallback for CJK text ([#6](https://github.com/LocalizedKorabli/LKInstaller-Next/pull/6)).
- Resolve MSIX VFS/AppData redirections to the real physical path before displaying or opening `APP_DATA_PATH` in Explorer ([#6](https://github.com/LocalizedKorabli/LKInstaller-Next/pull/6)).

## [1.2.0]

### Added
- German (`de`) and Spanish (`es`) UI translations and localization support.

### Fixed
- Prevented localization installation task stalls and avoided redundant version route scans.

[Unreleased]: https://github.com/LocalizedKorabli/LKInstaller-Next/compare/1.2.3...main
[1.2.3]: https://github.com/LocalizedKorabli/LKInstaller-Next/compare/1.2.2...1.2.3
[1.2.2]: https://github.com/LocalizedKorabli/LKInstaller-Next/compare/1.2.1...1.2.2
[1.2.1]: https://github.com/LocalizedKorabli/LKInstaller-Next/compare/f0cf638...1.2.1
[1.2.0]: https://github.com/LocalizedKorabli/LKInstaller-Next/compare/1.1.1...f0cf638
