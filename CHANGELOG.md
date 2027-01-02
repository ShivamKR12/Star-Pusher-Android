# Changelog — `Star-Pusher-Android`

## [2.3.0] - 2027-01-02
- Replaced dark navy cached buttons & settings card with frosted white/azure tactile UI matching the bright sky background.
- Cleaned up itch.io (red/white) and GitHub (azure/white) icons.

All notable changes to this project are documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versioning follows [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- Complete version control & release governance (`.gitignore`, `.gitattributes`, `VERSIONING.md`, `CONTRIBUTING.md`, `CHANGELOG.md`).

## [2.1.0] - 2026-12-30

### Changed & Added
- Replaced `swipe_enabled` with mutually exclusive `control_mode` (`'swipe'` / `'dpad'`)
- Cached glossy 3D tactile button pairs in `ui.py` & clamped landscape D-pad/board bounds
- Added 5-file audio pack (`bgm.ogg`, `push.wav`, `star.ogg`, `win.wav`, `click.ogg`) & `SOUND` toggle

### Fixed (CI)
- Replaced missing `curl`/`unzip` with Python stdlib `urllib.request` + `zipfile` in `.github/workflows/build.yml` for reliable automated itch.io deploys inside `kivy/buildozer:latest`.

## [2.0.0] - 2026-12-29

### Added
- Fixed `EGL_BAD_ACCESS` crash on rotation
- Moved character showcase into Settings & added bespoke social badges

## [1.0.0]

- Initial Android port packaged with Buildozer + `pygame-ce`.
