# Release Guide

> **Core Rule (Mandatory)**
>
> **Never publish a non-prerelease GitHub Release** before the MSIX package passes Microsoft Store (Partner Center) certification and you have downloaded the **Microsoft-signed MSIX package**. **Never upload a locally-signed `.msix`** to an official release.
>
> Why: Publishing an official release (non-prerelease) automatically triggers [`.github/workflows/sync-release.yml`](../.github/workflows/sync-release.yml), which uploads `lki_setup.exe`, `lki_setup.Msix`, and `version_info.json` to Cloudflare R2 and Tencent Cloud COS mirrors and pushes the update directly to end users.

---

## 1. Standard Release Procedure

### Step 1: Bump Version & Update Changelog
Update all 4 files (using `1.2.3` as an example):
- `src/core/constants.py`: `APP_VERSION = '1.2.3'`
- `packaging/inno/pack.iss`: `#define MyAppVersion "1.2.3"`
- `packaging/msix/AppxManifest.xml`: `<Identity ... Version="1.2.3.0"/>`
- `CHANGELOG.md`: add a new section following [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and update the comparison links at the bottom

Ensure all unit tests pass before committing:
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -t . -v
```

Commit using Conventional Commits (with a **single scope** or no scope—multi-scope comma syntax is rejected by the `commit-msg` hook), tag **without** a `v` prefix, and push:
```powershell
git commit -m "chore(release): bump version to 1.2.3"
git tag 1.2.3
git push origin main
git push origin 1.2.3
```

### Step 2: Build & Sign Locally
Build and sign the MSIX package first (this also runs Nuitka to produce `dist\lki.dist`):
```powershell
.\.venv\Scripts\python.exe packaging\build_msix.py --build
```
- Confirm that all expected `resources.language-*.pri` files are packaged and that `Signed OK` appears.

Reuse `dist\lki.dist` to build and sign the Inno Setup EXE installer and generate `version_info.json`:
```powershell
.\.venv\Scripts\python.exe packaging\build_exe.py --skip-nuitka
```

Verify signatures and `version_info.json`:
```powershell
Get-AuthenticodeSignature "packaging\inno\Output\lki_setup.exe", "packaging\msix\Output\LK Next_ L10n Installer for Mir Korabley-x64.msix" | Format-List Path, Status, StatusMessage
Get-Content "packaging\inno\Output\version_info.json"
```
Both signatures must show `Status : Valid`, and `version_info.json` must match the target version.

### Step 3: Create a GitHub Pre-release & Submit to Microsoft Store
1. Create a **Pre-release** (`--prerelease`) attaching **only `lki_setup.exe` and `version_info.json`** (do **not** attach the locally-signed `.msix`):
   ```powershell
   gh release create 1.2.3 --prerelease --title "1.2.3" --notes-file <notes.md> `
     "packaging\inno\Output\lki_setup.exe" `
     "packaging\inno\Output\version_info.json"
   ```
2. Submit `packaging\msix\Output\LK Next_ L10n Installer for Mir Korabley-x64.msix` to Microsoft Partner Center for certification.

> Because the release is marked `--prerelease`, `sync-release.yml` will not run.

### Step 4: Upload Store-Signed MSIX & Publish Official Release
1. After certification passes, download the **Microsoft Store-signed MSIX package** from Partner Center and rename it to the exact filename `lki_setup.Msix` (required by `.github/workflows/sync-release.yml`).
2. Upload it to the pre-release:
   ```powershell
   gh release upload 1.2.3 path\to\lki_setup.Msix --clobber
   ```
3. Verify all 3 release assets are present and correct:
   - `lki_setup.exe`
   - `lki_setup.Msix` (Microsoft Store-signed)
   - `version_info.json`
4. Remove the pre-release flag and mark as Latest:
   ```powershell
   gh release edit 1.2.3 --prerelease=false --latest
   ```
5. Confirm the **Sync Release to R2 and COS** workflow succeeds:
   ```powershell
   gh run list --workflow sync-release.yml --limit 3
   ```

---

## 2. Emergency Rollback (Premature Official Release)
If an official release is accidentally published before Store certification completes (example: reverting `1.2.3` back to `1.2.2`):

```powershell
# 1. Revert the premature release to pre-release and remove the non-Store-signed MSIX
gh release edit 1.2.3 --prerelease
gh release delete-asset 1.2.3 lki_setup.Msix --yes

# 2. Restore the previous official release as Latest
gh release edit 1.2.2 --latest

# 3. Manually roll back Cloudflare R2 and Tencent Cloud COS mirrors
gh workflow run sync-release.yml -f tag=1.2.2
```

Verify with `gh run list --workflow sync-release.yml --limit 3` and `gh release list --limit 4`.

---

## 3. New Language Packaging Checklist
When adding a new localization or UI language, verify all of the following before releasing:
- `src/resources/locales/<code>.json` and all existing locale files share identical key sets and `%s`/`%d` placeholders
- `src/core/localizer.py` (`_best_fonts`) includes an appropriate vector UI font for the language
- `src/core/utils.py` (`major2exact` and `determine_default_l10n_lang()`) includes the mapping if a UI translation is provided
- `src/installation/localization_sources.py` registers Live/PT routes and `LANG_DEFAULT_FONT` / `LANG_REQUIRED_FONTS` as needed
- `packaging/msix/AppxManifest.xml` adds `<Resource Language="<bcp47>"/>` under `<Resources>`
- `packaging/msix/Strings/<bcp47>/resources.resw` exists with complete entries (including `VisualElements.DisplayName`)
