# Death Stranding Director's Cut Companion

Zero-dependency, strictly read-only, AI-first briefing CLI for *Death Stranding Director's Cut* (PC).

## How It Works

Each Death Stranding PC save slot (`autosave*`, `quicksave*`, `manualsave*`) contains a `checkpoint.dat` file with a 3-part container layout:

1. **24-byte ASCII size header**: three null-padded decimal lengths (`s1`, `s2`, `s3`) where `24 + s1 + s2 + s3 == file_size`.
2. **Unencrypted `[Slot]` INI metadata (`s1` bytes)**: URL-encoded UTF-8 fields including `Title` (current/completed order + playtime), `SubTitle`, `Detail` (main objective, next hint, facility location), and `ModificationTime` (microseconds since `0001-01-01 UTC`).
3. **Embedded PNG thumbnail (`s2` bytes)** + **Encrypted game state payload (`s3` bytes)**.

Because the unencrypted `[Slot]` metadata across all save slots already captures current location, objective, playtime, and full order progression, `ds_brief.py` never needs to decrypt or modify the encrypted payload. It copies save files into a temporary directory (copy-on-read), parses the headers, aggregates the timeline, and prints a compact JSON briefing to stdout.

## Quick Start

```powershell
# Compact JSON for an AI agent (auto-detects %LOCALAPPDATA%\KojimaProductions\DeathStrandingDC)
python ds_brief.py --compact

# Pretty JSON
python ds_brief.py

# Lightweight Markdown summary to stdout (stateless, no file written)
python ds_brief.py --format md

# Optional: export the latest save's embedded PNG thumbnail
python ds_brief.py --export-thumb latest_thumb.png
```

## Privacy & Safety

- **Read-only + copy-on-read**: copies files to a temporary directory before reading, then deletes the temp copy immediately. Safe even while the game is running.
- **Privacy-first**: omits local profile IDs and OS paths by default (`--include-path` is opt-in).
