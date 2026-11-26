---
name: <game>-companion
description: Read the user's local <Game Name> PC save in strictly read-only mode via `<command>` and talk naturally about their build, progress, and next steps.
---

# <Game Name> Companion

Use this skill whenever the user wants to chat about their <Game Name> run, recap a play session, review their build/loadout, or decide what to tackle next.

## Rules

1. **Strictly read-only by default.** Only run the briefing command below. Never modify, patch, or write into the user's save directory unless explicitly asked.
2. **One call is enough.** The briefing CLI returns all high-signal state in a single compact JSON payload.
3. **Privacy-first.** Do not expose local OS paths or platform/account IDs unless the user specifically asks.
4. **Talk like a companion, not a JSON dumper.** Never recite raw JSON. Pick out 2–3 interesting hooks (build synergy, standout remaining bosses/quests, recent session progress) and start a natural conversation.

## Command

```powershell
<one-liner command returning compact JSON to stdout>
```

Note: on Windows in sandboxed terminals, reading `%APPDATA%` or `%LOCALAPPDATA%` may require running outside the sandbox.

## How to Use the Briefing

- **Current state:** comment naturally on where the player is, hours played, and notable gear/build choices.
- **Progress hooks:** call out completed milestones and 2–3 interesting next targets.
- **Health check:** only mention save integrity or diagnostics if something actually needs attention.
