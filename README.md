# Fallback

Tkinter widget that toggles Claude Code between subscription (OAuth) billing and Anthropic API billing by managing a Windows user-level `ANTHROPIC_API_KEY` environment variable. Built on Kong Island; portable to any machine with a local credential vault exposing a `read <name>` subcommand.

Full technical spec: [`specification/spec.md`](specification/spec.md).
Test plan: [`plans/plan.md`](plans/plan.md).

---

## For the human operator (TL;DR)

1. You hit the subscription rate limit.
2. Double-click the `Fallback` desktop shortcut.
3. Enter your vault master password when prompted.
4. Click **Turn ON**.
5. Close every existing Claude Code window and terminal; open a fresh one. It bills against API now.
6. When your subscription resets, open the widget, click **Turn OFF**, reopen Claude Code.

Already-running sessions do not switch — environment variables are process-snapshot. Close and reopen to pick up the change.

---

## For agents: installing this on a different machine

This section is written so an agent (or a careful script) can port the utility to another environment. Read top to bottom, edit the marked spots, run the smoke test.

### 1. Compatibility

**Windows only as written.** The widget uses `setx.exe`, `reg.exe`, and the Win32 `WM_SETTINGCHANGE` broadcast via `ctypes`. Porting to macOS or Linux requires rewriting the `registry_*` functions and `broadcast_env_change` — swap for `launchctl setenv` (macOS) or shell rc files (Linux), and drop the broadcast.

Python 3.12+ with stdlib `tkinter`. No pip dependencies.

### 2. What you must already have on the target machine

1. A **local credential vault** with a CLI that satisfies this contract:
   - Reads its master password from an environment variable.
   - Exposes a `read <name>` subcommand that prints the decrypted value to stdout on success.
   - Returns non-zero exit with a meaningful stderr message on error.

   Kong Island uses **Cranky** (`cranky.py`, master password in `CRANKY_KEY`). Homesys uses **Abadar**. Any vault that follows the contract above works with a rename.

2. An **Anthropic API key** already stored in that vault under a known entry name.

3. Python 3.12+ with `tkinter`.

### 3. Files to edit

Only `fallback_widget.py` and `state.json` need content changes. Every other file (spec, plan, icon, changelog, this README) travels as-is.

#### 3.1 `fallback_widget.py` — constants block (near the top)

```python
CRANKY_PY = Path(r"C:\Users\ctgau\dev\koko\library\0-system\credentials\cranky.py")
ENV_VAR   = "ANTHROPIC_API_KEY"
```

- **`CRANKY_PY`** — change the absolute path to point at your vault CLI. Rename the constant (`ABADAR_PY`, `VAULT_PY`, etc.) and update the two usages in `cranky_read()`.
- **`ENV_VAR`** — **leave this alone.** `ANTHROPIC_API_KEY` is position 3 in [Claude Code's auth precedence](https://code.claude.com/docs/en/authentication.md#authentication-precedence); it's the env var Claude Code respects to override OAuth. Do not rename.

#### 3.2 `fallback_widget.py` — `cranky_read()` function

```python
def cranky_read(name, cranky_key):
    env = os.environ.copy()
    env["CRANKY_KEY"] = cranky_key
    result = subprocess.run(
        [sys.executable, str(CRANKY_PY), "read", name],
        capture_output=True, text=True, env=env,
    )
    ...
```

- Rename the `CRANKY_KEY` subprocess-env key to your vault's master-password env var (`ABADAR_KEY`, etc.).
- If your vault's read subcommand differs from the `read <name>` convention, edit the args (e.g. `["get", name]` or `["--read", name]`).

Recommend renaming the function to `vault_read()` in a second pass if you want the code to read cleanly long-term.

#### 3.3 `fallback_widget.py` — the widget's env probe

In `FallbackWidget.__init__`:

```python
self.cranky_key = os.environ.get("CRANKY_KEY")
```

Update to match your master-password env var. Also update the `simpledialog` prompt text in `ensure_cranky_key()` — currently `"Enter CRANKY_KEY (vault master password):"`. Change to `"Enter ABADAR_KEY ..."` or similar.

#### 3.4 `state.json` — `key_name` field

```json
{
  "enabled": false,
  "key_name": "anthropic_api_key_general",
  "last_toggled": null,
  "last_toggled_by": null
}
```

Set `key_name` to whatever your vault calls its Anthropic API key entry. On Kong Island the entry is `anthropic_api_key_general` (Anthropic Claude Console key `kommissary-general`). On Homesys it will be named per Abadar's convention — check with the vault's search or list command.

### 4. Desktop shortcut

Re-create the shortcut for the target user's Desktop:

```powershell
$WshShell = New-Object -ComObject WScript.Shell
$s = $WshShell.CreateShortcut("<user-desktop>\Fallback.lnk")
$s.TargetPath      = "<absolute-path-to>\pythonw.exe"
$s.Arguments       = '"<absolute-path-to>\fallback_widget.py"'
$s.WorkingDirectory = "<absolute-path-to-fallback-folder>"
$s.IconLocation    = "<absolute-path-to>\fallback.ico,0"
$s.Save()
```

If Desktop is OneDrive-redirected on the target machine (common on Windows 11 with Files Backup enabled), place the `.lnk` at **both** the local Desktop and the OneDrive-Desktop path — `[Environment]::GetFolderPath('Desktop')` and Explorer can disagree.

### 5. Port recipe — Cranky → Abadar (Homesys example)

Minimum-viable swap if Abadar's CLI follows the same contract:

```bash
# In fallback_widget.py:
#   1. s/CRANKY_PY/ABADAR_PY/g
#   2. s/CRANKY_KEY/ABADAR_KEY/g
#   3. Update the absolute path ABADAR_PY points at
#   4. Update the simpledialog prompt text
```

Then edit `state.json`:

```json
{
  "enabled": false,
  "key_name": "<whatever Abadar names the Anthropic key>",
  "last_toggled": null,
  "last_toggled_by": null
}
```

Re-create the desktop shortcut (§4). Run the smoke test (§6).

### 6. Smoke test after porting

Run the plan at [`plans/plan.md`](plans/plan.md). Before handing it to the human tester, rewrite the variable names in the plan text (`CRANKY_KEY` → your env var, `anthropic_api_key_general` → your `key_name`). The three tiers are vault-agnostic in spirit:

- **Tier 1 — widget GUI.** Wrong password errors cleanly; correct password flips to ON; reopening reads current registry state; Turn OFF works.
- **Tier 2 — end-to-end.** Fresh PowerShell session sees `$env:ANTHROPIC_API_KEY.Length = 108`; fresh `claude` session shows `"API Usage Billing"` in header and `/status` reports `API key: ANTHROPIC_API_KEY`. **This is the acceptance criterion.**
- **Tier 3 — edge cases.** Cancel the password prompt (state unchanged); rapid ON/OFF cycles (no drift).

### 7. What NOT to change

- **`ENV_VAR = "ANTHROPIC_API_KEY"`** — fixed by Anthropic. Renaming breaks the integration.
- **`state.json` schema.** Adding a field is fine; renaming existing fields breaks the widget.
- **Registry-as-source-of-truth invariant.** `refresh()` queries the registry on every call; `state.json` is a mirror. Don't invert this.
- **The `setx` / `reg delete` asymmetry.** `setx ANTHROPIC_API_KEY ""` leaves a zero-length value present, which Claude Code still sees as "set." Only `reg delete "HKCU\Environment" /F /V ANTHROPIC_API_KEY` restores OAuth fall-through.

### 8. Known observable quirks after install

Documented once in case the human tester thinks something is wrong:

- On first `claude` launch with `ANTHROPIC_API_KEY` set, Claude Code shows an interactive prompt: `"Detected a custom API key in your environment ... Do you want to use this API key? 1. Yes   2. No (recommended)"`. The cursor defaults to **No**. User must select **Yes** for the session to actually bill API. Worth mentioning in whatever handoff doc you give the operator.
- If both OAuth and `ANTHROPIC_API_KEY` are present, Claude Code emits a yellow `⚠ Auth conflict` warning on startup and tells the user how to resolve. The warning is informational — `ANTHROPIC_API_KEY` still wins per precedence. Not a bug.

---

## File inventory

| File | Role |
|---|---|
| `fallback_widget.py` | Single-file widget, stdlib only |
| `state.json` | Audit mirror; schema in `specification/spec.md` §4.1 |
| `fallback.ico`, `fallback_64.png`, `Fallout_Shelter_Icon.png` | Multi-size Windows icon + source |
| `plans/plan.md` | T1-T8 test plan across three tiers |
| `specification/spec.md` | Full technical spec (schemas, function reference, failure modes, security posture) |
| `CHANGELOG.md` | Build log |
| `README.md` | This document |

---

## Credits

- Icon derived from Wikipedia's *Fallout Shelter Icon* (public-domain derivative work, 190×190 RGBA).
- Architecture, implementation, and documentation: **Koko1** on Kong Island, 2026-04-21.
