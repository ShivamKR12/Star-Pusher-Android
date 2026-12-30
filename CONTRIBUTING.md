# Contributing to `Star-Pusher-Android`

Thanks for contributing! Please follow the version control and release rules in [`VERSIONING.md`](VERSIONING.md).

## Quick Workflow

1. Create a branch from `main` (e.g., `feat/new-mode`, `fix/touch-offset`).
2. Keep changes focused and follow Conventional Commits (`feat:`, `fix:`, `perf:`, `ui:`, `audio:`, `docs:`).
3. Verify syntax locally:
   ```bash
   python -m py_compile *.py
   ```
4. Never commit `.buildozer/`, `bin/`, `*.apk`, save files, transcripts, or secrets/keystores.
5. Never delete or modify `*.manifest` files.
6. Update `CHANGELOG.md` under `## [Unreleased]` for user-visible changes.
7. Open a Pull Request targeting `main` with screenshots for any visual/UI changes.
