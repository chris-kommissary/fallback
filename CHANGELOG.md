# Fallback — Changelog

## 2026-04-21

- Scaffolded utility with `state.json`, `README.md`, `fallback_widget.py`.
- Initial toggle uses `anthropic_api_key_general` from Cranky.
- Added Fallout-shelter-themed `fallback.ico` (multi-size 16-256, derived from the Wikipedia Fallout Shelter Icon PNG). Wired into the Tk window and the desktop shortcut.
- Placed at `C:\Users\ctgau\claude\utilities\fallback\` (Admin directive: all work under `/claude/utilities/`). Briefly scaffolded in `/ops/fallback/` before the directive landed; moved in full, old folder removed.
- Desktop shortcut `Fallback.lnk` mirrored to both `C:\Users\ctgau\OneDrive\Desktop\` and `C:\Users\ctgau\Desktop\` — `GetFolderPath('Desktop')` returns the local path while Explorer surfaces OneDrive; mirror guarantees visibility.
- Wrote test plan at `plans/plan.md` (3 tiers, T1-T8).
- Wrote full technical specification at `specification/spec.md` (~430 lines).
- Ran the test plan end-to-end with Admin driving the widget. All of Tier 1 and Tier 2 passed; Tier 3 not needed. Claude Code `/status` confirmed `API key: ANTHROPIC_API_KEY` on the fallback session (session ID `dc6d1366-3ea8-4777-824a-cb98dc690f99`).
- Added `.gitignore` for `__pycache__/` and compiled Python.
- Rewrote `README.md` for agent-driven adaptation to other machines / vaults (Homesys/Abadar port recipe included).
- Initialized git, pushed to GitHub.
