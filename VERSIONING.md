# Version Control & Release Rules — `Star-Pusher-Android`

This document defines the complete version control, branching, commit, review, security, and release rules for `Star-Pusher-Android`.

---

## 1. Semantic Versioning (`SemVer`)

All releases use **Semantic Versioning** (`MAJOR.MINOR.PATCH`) prefixed with `v` on Git tags (e.g., `v2.1.0`):

| Segment | When to Bump | Examples |
|---|---|---|
| **`MAJOR`** (`X.0.0`) | Breaking save/settings schema, complete engine rewrite, or incompatible app ID/architecture change | Switching framework, breaking save format migration |
| **`MINOR`** (`0.X.0`) | Backward-compatible new features, new game modes/maps, major UI/audio upgrades, new quests/controls | Adding badges & shiny variants, new audio pack, exclusive control modes |
| **`PATCH`** (`0.0.X`) | Backward-compatible bug fixes, visual clipping fixes, performance tweaks, typo/copy fixes | Fixing crash on rotate, button hit-box fix, sprite offset fix |

- **Pre-release tags** (optional): `v2.2.0-alpha.1`, `v2.2.0-beta.1`, `v2.2.0-rc.1`.
- **Single source of truth:** Keep release tag (`vX.Y.Z`), `CHANGELOG.md`, and itch.io `--userversion` (`X.Y.Z`) strictly synchronized.
- **Immutability:** Never delete, move, or force-push a published release tag. If a published release has a bug, ship a new patch tag (`vX.Y.(Z+1)`).

---

## 2. Branching Strategy

| Branch Pattern | Purpose | Base | Merge Target |
|---|---|---|---|
| `main` | Stable, always-buildable release line | — | Tagged `v*` |
| `feat/<short-topic>` | New feature or gameplay expansion | `main` | `main` via PR |
| `fix/<short-topic>` | Bug fix | `main` | `main` via PR |
| `perf/<short-topic>` | Performance or memory optimization | `main` | `main` via PR |
| `ui/<short-topic>` | Visual, layout, or tactile UI polish | `main` | `main` via PR |
| `audio/<short-topic>` | Music or SFX additions/tuning | `main` | `main` via PR |
| `docs/<short-topic>` | Documentation, README, GDD, store copy | `main` | `main` via PR |
| `ci/<short-topic>` | GitHub Actions or Buildozer recipe changes | `main` | `main` via PR |
| `hotfix/<version>` | Urgent fix branched from a release tag | `vX.Y.Z` | `main` + patch tag |

Rules:
- Keep branches short-lived and focused on **one logical change**.
- Delete feature/fix branches after merging into `main`.
- Never rewrite pushed history on `main` (no `git push --force` on `main`).

---

## 3. Commit Message Rules (Conventional Commits)

Format:

```text
<type>(<optional-scope>): <imperative summary>
```

Allowed `<type>` values:
- `feat` — new gameplay feature, mode, screen, or mechanic
- `fix` — bug fix (crash, alignment, input, audio, layout)
- `perf` — FPS, RAM, startup time, or caching improvement
- `ui` — layout, buttons, icons, splash screen, visual polish
- `audio` — BGM, SFX, volume/ducking changes
- `refactor` — internal restructuring with no behavior change
- `docs` — `README.md`, `CHANGELOG.md`, `GDD.md`, `VERSIONING.md`
- `ci` — `.github/workflows/`, Buildozer, or `p4a-recipes/`
- `chore` — `.gitignore`, `.gitattributes`, dependency/asset cleanup
- `test` — automated or headless verification scripts

Rules:
- Use imperative mood (`fix: align snake sprite to 40px grid`, not `fixed`).
- Keep the subject line ≤ 72 characters.
- **CRITICAL CI RULE:** Only use `[skip ci]` on **docs-only** or **intermediate** commits. **NEVER** put `[skip ci]` on a commit that you plan to tag `v*` — GitHub Actions skips tag-push workflows when the tagged commit message contains `[skip ci]`. (If that happens, dispatch manually with `gh workflow run build.yml --ref vX.Y.Z`.)

---

## 4. Protected Files & Do-Not-Commit Rules

**Protected (never delete or corrupt):**
- `*.manifest` — preserves original project metadata
- `buildozer.spec` — orientation, adaptive icon, presplash, `requirements`, `source.include_exts`
- `p4a-recipes/pygame-ce/__init__.py` — custom `pygame-ce` Android build recipe
- `.github/workflows/build.yml` — cached CI build, GitHub Release & itch.io deploy pipeline

**Never commit:**
- API keys, tokens, `.env`, or secrets (`BUTLER_API_KEY` belongs ONLY in GitHub Actions Secrets!)
- Signing keystores (`*.keystore`, `*.jks`, `*.bks`, `*.p12`, `*.pem`)
- Build outputs (`.buildozer/`, `bin/`, `*.apk`, `*.aab`)
- Personal save files, profiler dumps, raw transcripts (`*.srt`, `transcript*.txt`)

---

## 5. Pre-Commit & Pull Request Checklist

Before committing or merging into `main`:
1. `python -m py_compile` passes for all modified `.py` files.
2. No unintended files in `git status` or secrets in `git diff`.
3. Visual/layout changes verified via screenshot (headless render and/or real Android device).
4. Audio assets compressed sensibly (e.g., OGG Vorbis for BGM loops) and `source.include_exts` covers their extensions.
5. `CHANGELOG.md` updated under `## [Unreleased]` for user-visible changes.
6. All `.manifest` files remain intact and unmodified.

---

## 6. Release & Deployment Process

1. Move `## [Unreleased]` entries in `CHANGELOG.md` into `## [X.Y.Z] - YYYY-MM-DD`.
2. Commit cleanly on `main` (**without** `[skip ci]`):
   ```bash
   git add -A
   git commit -m "chore(release): prepare vX.Y.Z"
   git push origin main
   ```
3. Create and push an annotated SemVer tag:
   ```bash
   git tag -a vX.Y.Z -m "Release vX.Y.Z"
   git push origin vX.Y.Z
   ```
4. GitHub Actions automatically:
   - Rebuilds the ARM64 APK (`org.shivamkr12.starpusher`) using the 2-tier SDK/NDK + `p4a` cache (~2 min)
   - Uploads the APK workflow artifact
   - Creates GitHub Release `vX.Y.Z` with the APK attached and generated release notes
   - Deploys the APK to itch.io (`shivamkr12/star-pusher:android`) with `--userversion X.Y.Z` via Python stdlib + `butler`
5. Verify the release on both GitHub Releases and itch.io (`butler status shivamkr12/star-pusher:android`).
6. Install the release APK on a physical Android device and verify startup, audio, controls, and zero `logcat` tracebacks.

---

## 7. Security & Secret Hygiene

- Store `BUTLER_API_KEY` (and any future Android signing keystore credentials) strictly in **GitHub Repository Secrets**.
- Rotate any credential immediately if accidentally pasted into chat, issues, or commits.
- Desktop binaries published on itch.io/GitHub Releases are currently unsigned — always keep the unsigned-binary notice and GitHub source link visible in release notes and store descriptions.
