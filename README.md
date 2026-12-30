<p align="center">
  <img src="store_assets/banners/github_banner_1280x480.png" alt="Star Pusher Banner" width="100%"/>
</p>

<h1 align="center">Star Pusher</h1>
<p align="center"><b>Think Ahead. Push Every Star.</b></p>

<p align="center">
  <a href="https://shivamkr12.itch.io/star-pusher"><img src="https://img.shields.io/badge/Download_on-itch.io-FA5C5C?style=for-the-badge&logo=itchdotio&logoColor=white" alt="itch.io"/></a>
  <a href="https://shivamkr12.itch.io/"><img src="https://img.shields.io/badge/More_Games-shivamkr12.itch.io-222222?style=for-the-badge&logo=itchdotio&logoColor=FA5C5C" alt="More Games"/></a>
  <a href="https://github.com/ShivamKR12/Star-Pusher-Android/releases"><img src="https://img.shields.io/github/v/release/ShivamKR12/Star-Pusher-Android?style=for-the-badge&label=APK" alt="Latest Release"/></a>
  <img src="https://img.shields.io/badge/Built_with-pygame--ce_2.5.7-4B8BBE?style=for-the-badge&logo=python&logoColor=white" alt="pygame-ce"/>
</p>

**Available Platforms:** Android & Desktop (Windows / Linux / macOS)

> **Unsigned Desktop Build Notice:** Desktop builds are unsigned — Windows/macOS/Linux may warn before launching. Choose **More info → Run anyway**, or inspect the source code on GitHub.

## Gameplay Preview

<p align="center">
  <img src="store_assets/gifs/gameplay.gif" alt="Star Pusher Gameplay GIF" width="300"/>
</p>

## Screenshots

<table><tr><td align="center"><img src="store_assets/screenshots/01_menu.png" width="220" alt="Menu"/><br/><sub>Menu</sub></td><td align="center"><img src="store_assets/screenshots/02_settings.png" width="220" alt="Settings"/><br/><sub>Settings</sub></td><td align="center"><img src="store_assets/screenshots/03_gameplay_1.png" width="220" alt="Gameplay 1"/><br/><sub>Gameplay 1</sub></td><td align="center"><img src="store_assets/screenshots/04_gameplay_2.png" width="220" alt="Gameplay 2"/><br/><sub>Gameplay 2</sub></td></tr></table>

## Features

- 200+ handcrafted Sokoban puzzle levels with automatic progress persistence
- Seamless **portrait & landscape** orientation support (zero `EGL_BAD_ACCESS` on rotate)
- Mutually exclusive **`CONTROLS: SWIPE` / `CONTROLS: D-PAD`** mode (`v2.1.0`) — hides D-pad in swipe mode for maximum board size
- Cached pre-rendered glossy 3D tactile buttons (`v2.1.0`) with zero per-frame `SRCALPHA` allocations
- Full audio pack (`v2.1.0`): cozy `bgm.ogg`, `push.wav`, `star.ogg`, `win.wav`, and `click.ogg` with `SOUND` toggle
- 5 playable characters with live showcase card inside **Settings**

## Controls

Switch strictly between **SWIPE** (full-board gesture control) and **D-PAD** in **SETTINGS** or the in-game **MENU** dropdown. Preview & change characters in **SETTINGS**.

## Build from Source

Built automatically via GitHub Actions with **Buildozer + custom `pygame-ce 2.5.7` recipe + 2-tier caching** (~2–3 min per cached push).

```bash
pip install buildozer
buildozer -v android debug
```

## Version Control & Contributing

- [`VERSIONING.md`](VERSIONING.md) — complete SemVer, branching, commit, secret hygiene, and release rules
- [`CONTRIBUTING.md`](CONTRIBUTING.md) — pull request & local verification workflow
- [`CHANGELOG.md`](CHANGELOG.md) — release history (`v2.1.0`, `v2.0.0`, `v1.0.0`)

## More Games & Source

- Play all games: [shivamkr12.itch.io](https://shivamkr12.itch.io/)
- This game on itch.io: [https://shivamkr12.itch.io/star-pusher](https://shivamkr12.itch.io/star-pusher)
- GitHub repository: [https://github.com/ShivamKR12/Star-Pusher-Android](https://github.com/ShivamKR12/Star-Pusher-Android)
