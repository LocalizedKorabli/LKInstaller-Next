# AGENTS.md

Key repository conventions and mandatory reading for AI agents and maintainers.

## Release Rules (Mandatory)

> Before bumping versions, creating tags, creating/editing GitHub Releases, or syncing mirrors, **you must read [packaging/RELEASE.md](packaging/RELEASE.md)**.

Core constraints:
- **Never publish a non-prerelease GitHub Release** before the MSIX package passes Microsoft Store certification and the Microsoft-signed package is available. Never attach a locally-signed `.msix` to an official release.
- Always create a **Pre-release** first (attaching only `lki_setup.exe` and `version_info.json`). Once Store certification passes, rename the Store-signed package to `lki_setup.Msix`, upload it, and then promote the release from pre-release to Latest.
- Official releases automatically trigger `.github/workflows/sync-release.yml` to sync assets to Cloudflare R2 and Tencent Cloud COS. Emergency rollback steps are documented in [packaging/RELEASE.md](packaging/RELEASE.md).

## Repository Layout
- `src/`: application source code and runtime resources (`lki.py`, `core/`, `installation/`, `instance/`, `ui/`, `resources/`)
- `packaging/`: EXE (Inno Setup) and MSIX (Windows SDK) build scripts, manifests, localized resources, and [RELEASE.md](packaging/RELEASE.md)
- `tests/`: unit tests (`unittest`)
- `docs/`: multilingual README documentation

## Conventions
- **Run unit tests** (always pass `-t .` so `src/` is loaded properly):
  ```powershell
  .\.venv\Scripts\python.exe -m unittest discover -s tests -t . -v
  ```
- **Commit messages**: follow Conventional Commits with a **single scope** (e.g., `feat(ko): ...`, `fix(fonts): ...`, `chore(release): ...`). Multi-scope comma syntax is rejected by the `commit-msg` hook.
- **Shell environment**: Windows PowerShell 5.1 does not support `&&` / `||`; use `;` and check `$LASTEXITCODE`.
- **Docs-only commits**: include `[no ci]` in the commit message to skip unnecessary build workflows.
- **Do not commit** `.venv/`, `dist/`, `packaging/*/Output/`, or `packaging/msix/staging/`.
