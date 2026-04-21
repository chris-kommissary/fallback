# Fallback — Technical Specification

Single-user Tkinter widget that toggles a Windows user-level environment variable (`ANTHROPIC_API_KEY`) to switch Claude Code between subscription-billed and API-billed auth modes.

- No network I/O originated by this utility.
- No credential persistence outside Cranky (encrypted) and the Windows registry (standard user-env storage posture when the toggle is ON).
- No server component. Process runs only while the widget window is open.
- Single source file: `fallback_widget.py` (~240 LOC, Python stdlib only).

---

## 1. Scope

### 1.1 In scope

- Toggling the presence of `ANTHROPIC_API_KEY` in `HKCU\Environment`.
- Retrieving the actual key value from Cranky on demand.
- Visual state feedback (GUI badge + status line).
- `state.json` audit mirror.

### 1.2 Out of scope

- Hot-swapping auth for an already-running Claude Code process (env is process-snapshot; requires restart).
- Multi-user operation.
- Cross-machine synchronization.
- Automatic rate-limit detection or auto-flipping.

---

## 2. Dependencies

| Dependency | Kind | Purpose |
|---|---|---|
| Python 3.12 (`C:\Users\ctgau\AppData\Local\Programs\Python\Python312\python.exe`) | Runtime | Host for the widget |
| `tkinter` | stdlib | GUI toolkit |
| `ctypes` | stdlib | `user32.SendMessageTimeoutW` for `WM_SETTINGCHANGE` broadcast |
| `subprocess` | stdlib | Invokes `setx.exe`, `reg.exe`, and `cranky.py` |
| `json`, `datetime`, `pathlib`, `os`, `sys` | stdlib | Config I/O, timestamps, paths |
| `cranky.py` | Local, at `C:\Users\ctgau\dev\koko\library\0-system\credentials\cranky.py` | Credential retrieval (AES-256-CBC SQLite vault) |
| `setx.exe`, `reg.exe` | Windows built-ins | User-level env var mutation |

No pip packages. No `requirements.txt`. No compiled extensions.

---

## 3. File layout

```
C:\Users\ctgau\claude\utilities\fallback\
├── fallback_widget.py       ─ main program (single file)
├── state.json               ─ audit mirror (§4.1)
├── fallback.ico             ─ multi-size Windows icon (16/24/32/48/64/128/256)
├── fallback_64.png          ─ non-Windows fallback; currently unused
├── Fallout_Shelter_Icon.png ─ icon source (Wikipedia derived work, 190×190 RGBA)
├── README.md                ─ usage & quick reference
├── CHANGELOG.md             ─ build log
├── plans\
│   └── plan.md              ─ test plan (T1-T8 across three tiers)
├── specification\
│   └── spec.md              ─ this document
└── __pycache__\             ─ transient, not tracked
```

Desktop shortcut `Fallback.lnk` is placed at **both**:
- `C:\Users\ctgau\OneDrive\Desktop\Fallback.lnk`
- `C:\Users\ctgau\Desktop\Fallback.lnk`

Target: `pythonw.exe "<HERE>\fallback_widget.py"`. Icon: `fallback.ico,0`.

---

## 4. Data stores

### 4.1 `state.json` — on-disk audit mirror

**Path:** `C:\Users\ctgau\claude\utilities\fallback\state.json`

**Authority:** Non-authoritative. The registry (§4.2) is the source of truth. `state.json` mirrors the registry and carries metadata the registry cannot (key name, last-toggle timestamp).

**Schema:**

| Field | Type | Required | Notes |
|---|---|---|---|
| `enabled` | boolean | yes | Mirrors whether `HKCU\Environment\ANTHROPIC_API_KEY` exists. Reconciled on every `refresh()`. |
| `key_name` | string | yes | Cranky entry name to read on Turn ON. Default `"anthropic_api_key_general"`. Editable by Admin without widget involvement. |
| `last_toggled` | string \| null | yes | ISO-8601 UTC timestamp of the last flip, or `null` if never flipped. |
| `last_toggled_by` | string \| null | yes | Free-form tag, e.g. `"widget"` or `"demo"`. |

**Default (ships with):**

```json
{
  "enabled": false,
  "key_name": "anthropic_api_key_general",
  "last_toggled": null,
  "last_toggled_by": null
}
```

**Writers:** `FallbackWidget.refresh()` (drift reconciliation), `.turn_on()`, `.turn_off()`.
**Readers:** `FallbackWidget.__init__()` (picks up `key_name`), `.refresh()`.

**Invariants:**
- The API key value is never stored here.
- `state.json['enabled']` is reconciled to the registry on every refresh — registry wins on conflict.

### 4.2 Windows registry — authoritative toggle state

**Location:** `HKCU\Environment\ANTHROPIC_API_KEY`
**Value type:** `REG_SZ` (string)
**Lifecycle:**
- Created on Turn ON via `setx ANTHROPIC_API_KEY <value>`. `setx` writes to `HKCU\Environment` and updates the current user's environment cache.
- Deleted on Turn OFF via `reg delete "HKCU\Environment" /F /V ANTHROPIC_API_KEY`.
- After each mutation, a `WM_SETTINGCHANGE` broadcast with `lParam="Environment"` is sent so listening processes (Explorer, newer Windows Terminal) refresh. Already-running `cmd`/`powershell` processes do **not** pick up the change — they snapshot env at process start.

**Readers:**
- `registry_has_var(name)` — existence check.
- `registry_get_value(name)` — returns the value string or `None`.

### 4.3 Cranky vault — credential source

**Vault:** `C:\Users\ctgau\dev\koko\library\0-system\credentials\cranky.db`
**Access tool:** `C:\Users\ctgau\dev\koko\library\0-system\credentials\cranky.py`
**Encryption:** AES-256-CBC with PBKDF2 (100,000 iterations) over a per-vault 16-byte salt.
**Entry read:** the Cranky name recorded in `state.json['key_name']`.

- Default: `anthropic_api_key_general` — Anthropic Claude Console key named `kommissary-general`. 108-character `sk-ant-api...` token. Broadly scoped general-purpose agent key.
- To switch the utility to a different key (e.g. a DYCD-scoped key), edit `state.json['key_name']` to a valid Cranky entry name. No code change required.

**How it's read:**

```
subprocess.run(
    [sys.executable, "cranky.py", "read", <name>],
    env={..., "CRANKY_KEY": <master password>}
)
```

The decrypted value arrives on stdout, is held in a local variable `api_key` for the duration of the `setx` call in `turn_on()`, and goes out of scope immediately after.

### 4.4 Process memory

Held only during widget lifetime:

| Name | Type | Lifetime |
|---|---|---|
| `FallbackWidget.cranky_key` | `str \| None` | From first successful prompt until widget exits, or until a Cranky read fails (then cleared to force re-prompt). |
| `FallbackWidget.state` | `dict` | From `__init__` until exit. Re-serialized to disk on each mutation. |
| `api_key` (local to `turn_on()`) | `str` | From `cranky_read` return until after `registry_set_var` call. Never assigned to an instance attribute. |

Neither `CRANKY_KEY` nor the API key is written to disk by this utility.

---

## 5. Authentication and authorization

### 5.1 Widget → Cranky

- The widget authenticates to Cranky by passing `CRANKY_KEY` (master password) in the subprocess environment when it invokes `cranky.py`.
- Sources of `CRANKY_KEY`, in order:
  1. The widget's own process environment (if Admin launched it from a shell where `CRANKY_KEY` is set).
  2. A `tkinter.simpledialog.askstring(..., show="*")` password prompt, shown only if step 1 did not yield a value.
- Once obtained, `CRANKY_KEY` is cached in `self.cranky_key` for the widget's lifetime to avoid prompting on every toggle.
- On a failed read (wrong password, missing entry), `self.cranky_key` is cleared so the next attempt will re-prompt.

### 5.2 The API key is never embedded

Not in:
- source code
- `state.json`
- the desktop shortcut
- logs (there are no logs)
- comments (there are none added by the widget)

It lives in exactly two places:
1. The Cranky vault (AES-256-CBC encrypted at rest).
2. `HKCU\Environment\ANTHROPIC_API_KEY` while the toggle is ON (plaintext — the standard Windows user-env storage posture, same exposure as any other user env var).

### 5.3 Claude Code → Anthropic

Per Anthropic's [Claude Code authentication docs](https://code.claude.com/docs/en/authentication.md#authentication-precedence), a newly-launched `claude` process walks an auth-credential precedence chain:

1. Cloud provider credentials
2. `ANTHROPIC_AUTH_TOKEN` env var
3. **`ANTHROPIC_API_KEY` env var** ← set/cleared by this utility
4. `apiKeyHelper` from `settings.json`
5. `CLAUDE_CODE_OAUTH_TOKEN` env var
6. Subscription OAuth credentials (default)

Position 3 is strictly above position 6. Setting `ANTHROPIC_API_KEY` routes every new `claude` session through API billing regardless of whether Admin is OAuth-logged-in to the subscription. Deleting it lets the session fall through to OAuth.

On first interactive launch with `ANTHROPIC_API_KEY` set, Claude Code prompts the user to approve using the custom key. That prompt itself is the observable signal that the env var was detected.

---

## 6. Function reference

All functions live in `fallback_widget.py`.

### 6.1 Module-level

#### `read_state() -> dict`
Loads and parses `state.json`. Raises on malformed JSON. No side effects.

#### `write_state(state: dict) -> None`
Serializes `state` to `state.json` with 2-space indent, trailing newline, UTF-8.

#### `registry_has_var(name: str) -> bool`
Runs `reg query "HKCU\Environment" /v <name>`. Returns `True` iff the exit code is 0. Captures stdout/stderr; prints nothing.

#### `registry_get_value(name: str) -> str | None`
Same command as `registry_has_var`, but parses the value from stdout (3-token split). Returns the string value, or `None` if absent or unparseable.

#### `registry_set_var(name: str, value: str) -> None`
Runs `setx <name> <value>`. Raises `subprocess.CalledProcessError` on non-zero exit. `setx`'s 1024-char limit is not a concern for 108-char Anthropic keys.

#### `registry_delete_var(name: str) -> None`
Runs `reg delete "HKCU\Environment" /F /V <name>`. Does not raise on "value doesn't exist" — idempotent.

#### `broadcast_env_change() -> None`
Calls `user32.SendMessageTimeoutW` with:
- `hWnd = HWND_BROADCAST (0xFFFF)`
- `Msg = WM_SETTINGCHANGE (0x1A)`
- `wParam = 0`
- `lParam = "Environment"`
- `flags = SMTO_ABORTIFHUNG (0x0002)`
- `uTimeout = 5000` ms

Applications that subscribe to `WM_SETTINGCHANGE` and handle `lParam="Environment"` will re-read the user environment from the registry. Already-running `cmd`/`powershell` processes do not — they use the env snapshot they inherited at startup.

#### `cranky_read(name: str, cranky_key: str) -> str`
Invokes `python cranky.py read <name>` with `CRANKY_KEY` set in the subprocess env. Returns stripped stdout. Raises `RuntimeError(<stderr>)` on non-zero exit.

### 6.2 Class `FallbackWidget`

#### `__init__(self, root: tk.Tk)`
- Reads `CRANKY_KEY` from `os.environ` (may be `None`; triggers prompting later).
- Loads `state.json` into `self.state`.
- Configures the window: title `"Fallback"`, geometry `380x340`, not resizable.
- Attaches `fallback.ico` via `iconbitmap(default=...)` if the file exists (swallows any Tk exception).
- Builds the UI: title label, big badge, toggle button, key-name line, warning, status line.
- Calls `self.refresh()` to sync the UI to the registry state.

#### `refresh(self) -> None`
- Reads `registry_has_var(ENV_VAR)`.
- If ON: badge text `"ON"`, background `GREEN`, button text `"Turn OFF"`.
- If OFF: badge text `"OFF"`, background `GRAY`, button text `"Turn ON"`.
- If `self.state['enabled']` disagrees with the registry, the registry wins — `state.json` is rewritten to match.

#### `ensure_cranky_key(self) -> str | None`
- If `self.cranky_key` is set, returns it.
- Else prompts with `simpledialog.askstring("Cranky", ..., show="*", parent=root)`.
- Caches on success. Returns `None` if the user cancels.

#### `on_toggle(self) -> None`
Dispatches to `turn_off()` if the env var exists in the registry, else `turn_on()`.

#### `turn_on(self) -> None`
1. Status line: `"Unlocking Cranky..."`.
2. `cranky_key = ensure_cranky_key()`. Bails on cancel.
3. `api_key = cranky_read(state['key_name'], cranky_key)`. Error dialog + clear `self.cranky_key` on exception.
4. Guard against empty return. Error dialog + bail.
5. `registry_set_var(ENV_VAR, api_key)`. Error dialog + bail on exception.
6. `broadcast_env_change()`.
7. Update `self.state`: `enabled=True`, `last_toggled=<UTC ISO>`, `last_toggled_by="widget"`. Persist.
8. `refresh()`. Status line: green `"Fallback ON. Open a new Claude Code window."`.

#### `turn_off(self) -> None`
1. `registry_delete_var(ENV_VAR)`. Error dialog + bail on exception (rare; `reg delete` is idempotent).
2. `broadcast_env_change()`.
3. Update `self.state`: `enabled=False`, `last_toggled=<UTC ISO>`, `last_toggled_by="widget"`. Persist.
4. `refresh()`. Status line: dark `"Fallback OFF. Subscription billing restored."`.

### 6.3 `main()`
Creates `tk.Tk()`, instantiates `FallbackWidget(root)`, enters `root.mainloop()`.

---

## 7. Variables and constants

### 7.1 Module constants

| Name | Value | Purpose |
|---|---|---|
| `HERE` | `Path(__file__).resolve().parent` | Root of the utility folder |
| `STATE_FILE` | `HERE / "state.json"` | Audit-mirror path |
| `CRANKY_PY` | `Path(r"C:\Users\ctgau\dev\koko\library\0-system\credentials\cranky.py")` | Absolute path to `cranky.py` |
| `ENV_VAR` | `"ANTHROPIC_API_KEY"` | The registry value and process env name managed by the widget |
| `GREEN` | `"#2ecc71"` | ON badge background |
| `GRAY` | `"#95a5a6"` | OFF badge background |
| `DARK` | `"#2c3e50"` | Body text |
| `WARN` | `"#d68910"` | Warning text |
| `RED` | `"#c0392b"` | Error text |

### 7.2 External env vars read

| Variable | Read by | When |
|---|---|---|
| `CRANKY_KEY` | `FallbackWidget.__init__`, `cranky_read` subprocess | On launch; on every Cranky read |

### 7.3 External env vars written / mutated

| Variable | Scope | Writer | Trigger |
|---|---|---|---|
| `ANTHROPIC_API_KEY` | `HKCU\Environment` (user-level, persistent across reboots) | `setx` via `registry_set_var` | Turn ON |
| `ANTHROPIC_API_KEY` | (deleted) | `reg delete` via `registry_delete_var` | Turn OFF |

---

## 8. Lifecycle

### 8.1 Launch

1. User double-clicks `Fallback.lnk`.
2. Shortcut invokes `pythonw.exe "<HERE>\fallback_widget.py"`.
3. `main()` constructs the `Tk` root and `FallbackWidget`.
4. Widget renders. UI state reflects the current registry.

### 8.2 Turn ON

```
click
  → ensure_cranky_key()            (env → cache → prompt)
  → cranky_read(key_name, CRANKY_KEY)
  → registry_set_var(ENV_VAR, value)   (setx)
  → broadcast_env_change()             (WM_SETTINGCHANGE)
  → write_state({enabled:true, ts:UTC, by:"widget"})
  → refresh()
  → status line: "Fallback ON. Open a new Claude Code window."
```

### 8.3 Turn OFF

```
click
  → registry_delete_var(ENV_VAR)       (reg delete)
  → broadcast_env_change()
  → write_state({enabled:false, ts:UTC, by:"widget"})
  → refresh()
  → status line: "Fallback OFF. Subscription billing restored."
```

### 8.4 Shutdown

User closes the window. `mainloop()` returns. Process exits. `self.cranky_key` and any transient `api_key` are garbage-collected.

---

## 9. Failure modes

| Condition | Widget behavior |
|---|---|
| `state.json` malformed | Widget fails to start (unhandled JSON error). Admin fix: restore from the default in §4.1. |
| `fallback.ico` missing | Widget renders without a window icon; no error. |
| `CRANKY_KEY` wrong | Error dialog with Cranky's stderr; `self.cranky_key` cleared; badge stays OFF. |
| `CRANKY_KEY` prompt cancelled | Status `"Cancelled."`; badge stays OFF. |
| `key_name` not found in Cranky | Error dialog `"Could not read <name> from Cranky: No credential found with name: <name>"`; badge stays OFF. |
| Cranky returns empty string | Error dialog `"Empty value returned for <name>."`; badge stays OFF. |
| `setx` fails (near-impossible; would indicate registry permission issue) | Error dialog; badge stays OFF. |
| `reg delete` fails | Error dialog; badge remains ON. |
| Drift: registry changed out-of-band | Next `refresh()` detects the mismatch; `state.json` is rewritten to match the registry. No error surfaced. |
| Currently-running `claude` process | Inherits pre-change env. Does not switch auth mode until `/exit` and re-launch from a fresh shell. Not a widget failure — documented in the UI warning. |

---

## 10. Security posture

- No plaintext API key on disk except in `HKCU\Environment` while the toggle is ON (standard Windows env-var exposure).
- No network calls originated by the widget.
- No logging. All status is rendered in the GUI only.
- Cranky master password held in process memory only; cleared on failed reads.
- `setx` subprocess output is captured (`capture_output=True`) and never printed.
- The widget does not launch any child processes other than `setx`, `reg query`, `reg delete`, and `cranky.py read`.

---

## 11. Non-obvious design choices

**`ANTHROPIC_API_KEY` via `setx`, not `apiKeyHelper` in `settings.json`.**
`apiKeyHelper` sits at position 4 in Claude Code's auth precedence — below `ANTHROPIC_API_KEY` at position 3. If Admin is OAuth-logged-in, `apiKeyHelper` will not override OAuth on its own. The env var does. See §5.3.

**`reg delete` on Turn OFF, not `setx ANTHROPIC_API_KEY ""`.**
An empty-string value is still "set." Claude Code would still pick up position-3 auth. Deleting the value entirely is the only way to restore the OAuth fall-through at position 6.

**Registry is the source of truth, `state.json` is a mirror.**
External tools (or the widget during a previous run) might leave the registry and `state.json` out of sync. `refresh()` reconciles on every call. The UI never displays a lie.

**Desktop shortcut mirrored to both `OneDrive\Desktop\` and local `Desktop\`.**
This machine has partial OneDrive Desktop redirection. `[Environment]::GetFolderPath('Desktop')` returns the local path; Explorer surfaces the OneDrive path. Placing the shortcut in both paths guarantees visibility.

**`WM_SETTINGCHANGE` broadcast after every mutation.**
Doesn't help any currently-running `cmd` or `powershell` (they snapshot env at start and ignore the broadcast), but it does refresh Explorer and any well-behaved shell-aware app. New `claude` processes spawned by Explorer after the broadcast inherit Explorer's refreshed env. That's the path by which the toggle takes effect.

---

## 12. Open questions / future work

- Auto-detect a subscription rate-limit event and flip ON automatically.
- Track per-session API cost estimate (would require Anthropic usage endpoint polling; widget currently does zero network I/O).
- Multi-profile support: remember last-used `key_name` per profile, let Admin pick between general / DYCD / DFTA keys from a dropdown.
- Log each toggle to a rolling local log for forensic purposes (currently no logging at all by design).
