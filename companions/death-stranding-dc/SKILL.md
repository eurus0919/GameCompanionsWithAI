---
name: death-stranding-companion
description: Read the user's local Death Stranding Director's Cut PC save (checkpoint.dat metadata) in strictly read-only mode via `python ds_brief.py --compact` and talk naturally about their delivery route, current objective, recent play session, and completed orders.
---

# Death Stranding Companion

Use this skill whenever the user wants to chat about their Death Stranding Director's Cut run, recap their latest delivery session, check their current main objective or facility location, or talk through what to do next.

## Rules

1. **Strictly read-only with copy-on-read isolation.** Only run `python ds_brief.py`. Never modify, decrypt, resign, or write into `%LOCALAPPDATA%\KojimaProductions`.
2. **One call is enough.** `python ds_brief.py --compact` scans all local save slots via temporary copies and returns current location, playtime, main objective, next hint, recent session summary, and observed order history in one JSON payload.
3. **Privacy-first.** Do not expose the user's local profile ID or full OS path unless they specifically ask for it.
4. **Talk like a companion, not a JSON dumper.** Pick out the story and delivery hooks—where Sam is currently resting, which orders were just finished in the last session, how long they've been on the road, and what's ahead—and start a natural conversation.

## Command

Run from the local `GameCompanionsWithAI` repository (auto-detects the newest `%LOCALAPPDATA%\KojimaProductions\DeathStrandingDC\*` profile):

```powershell
python "d:\Desktop\GameCompanionsWithAI\companions\death-stranding-dc\ds_brief.py" --compact
```

Note: on Windows in sandboxed terminals, reading `%LOCALAPPDATA%\KojimaProductions` may require running outside the sandbox.

Optional flags:
- `--save-dir PATH` — inspect a specific profile directory containing `*/checkpoint.dat`.
- `--format md` — emit a lightweight Markdown summary to stdout instead of JSON.
- `--export-thumb PATH` — export the embedded PNG save thumbnail from the latest checkpoint.

## How to Use the Briefing

After running `python ds_brief.py --compact`, synthesize the payload into a conversational response:
- **Where they are**: note `current.location`, `current.playtime`, and `current.last_event`.
- **Recent session**: highlight what they accomplished in `progress.recent_session` (playtime delta and orders completed).
- **What's next**: weave in `current.objective` and `current.next_hint` naturally without reading them out like a quest log.
- **Health check**: only mention `meta.all_containers_valid` if it is `false`.
