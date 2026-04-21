# Fallback — Test Plan

Three tiers, easy to stop after any tier.

## Tier 1 — Widget GUI acceptance (~2 min)

| #   | Action                                                  | Expected                                                                                                    | Testing Notes |
| --- | ------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- | ------------- |
| T1  | Click **Turn ON**, enter a wrong `CRANKY_KEY`           | Error dialog "Could not read anthropic_api_key_general from Cranky: ..." + badge stays gray **OFF**         | Yes           |
| T2  | Click **Turn ON**, enter the correct `CRANKY_KEY`       | Badge flips green **ON** + status line "Fallback ON. Open a new Claude Code window." + `state.json` updates | Yes (photo)   |
| T3  | Close the widget, double-click `Fallback.lnk` to reopen | Badge is still **ON** — state is read from the registry, not the pre-close widget memory                    | yes           |
| T4  | Click **Turn OFF**                                      | Badge flips gray **OFF** + status "Subscription billing restored"                                           | yes           |

KOKO watches the filesystem side (`state.json` + `HKCU\Environment\ANTHROPIC_API_KEY`) as Admin clicks; any drift surfaces immediately.

## Tier 2 — End-to-end use case (~5 min)

This proves a fresh Claude Code session actually bills against API credits instead of the subscription.

| #   | Action                                                                                                     | Expected                                                                                                                            | Testing Notes                                  |
| --- | ---------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------- |
| T5a | Flip widget to **ON**                                                                                      | Registry has `ANTHROPIC_API_KEY` (len 108, prefix `sk-ant-api`)                                                                     | Yes                                            |
| T5b | Open a **fresh** PowerShell window from Start Menu (not a reused tab). Run `$env:ANTHROPIC_API_KEY.Length` | Prints `108`                                                                                                                        | Yes                                            |
| T5c | In that fresh shell, run `claude`                                                                          | On first launch Claude Code prompts to approve the custom API key — that prompt itself proves the env var was detected. Approve it. | ran as aetherstream powershell custom command. |
| T5d | Inside that new Claude session, ask the agent which auth it's using, or run `/status`                      | Agent reports API-key billing                                                                                                       | Screenshot captured.                           |
| T6a | `/exit` that Claude session. Flip widget to **OFF**                                                        | Registry entry gone                                                                                                                 |                                                |

## Tier 3 — Edge cases (~2 min, skip if Tier 2 passes cleanly)

| #   | Action                                                       | Expected                                                               | Testing Notes |
| --- | ------------------------------------------------------------ | ---------------------------------------------------------------------- | ------------- |
| T7  | Click **Turn ON**, hit **Cancel** on the `CRANKY_KEY` prompt | Status "Cancelled." + no registry change + `state.json` stays disabled | not needed    |
| T8  | Rapid ON → OFF → ON → OFF                                    | No errors; final state matches final click                             | not needed    |

## Pre-flight (two quick checks KOKO runs before T1)

1. Confirm the currently-open widget is either PID 12468 or a fresh one Admin re-launched from the shortcut.
2. Re-verify registry starting state is clean (`ANTHROPIC_API_KEY` absent). The earlier demo ended at OFF, but worth a sanity check.

## Exit criteria

- Tier 1 fully green → widget itself works.
- Tier 2 fully green → the rate-limit workaround actually works in the wild.
- Tier 3 green → robust against misuse.
