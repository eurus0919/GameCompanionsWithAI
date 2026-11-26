# GameCompanionsWithAI Methodology

This document distills the repeatable engineering workflow behind `elden-companion` (Elden Ring) and `death-stranding-companion` (Death Stranding Director's Cut).

---

## 1. The Four Non-Negotiable Rules

1. **Strictly Read-Only + Copy-on-Read**
   - Never open a live save file in write mode or invoke mutating subcommands by default.
   - Prefer copying target save files to a short-lived temporary directory (`tempfile.TemporaryDirectory`) before reading. This prevents file-lock issues while the game is running and guarantees zero side effects.
2. **Stateless Output (Stdout Only)**
   - Do not persist diff caches or Markdown snapshots to disk.
   - Emit **compact JSON** (`--compact`) to stdout by default (~2–5 KB). Provide `--format md` only as an optional stdout renderer for human readability.
   - Long-term conversational memory belongs to the AI agent, not the save parser.
3. **Privacy-First by Default**
   - Strip OS usernames, full local paths, and platform IDs (SteamID64, Epic ID, account folder numbers) from the default payload.
   - Expose paths only behind an explicit opt-in flag (`--include-path`).
4. **Always Verify Against a Real Save**
   - Never trust an upstream parser's raw output without testing on a real save you know personally.
   - Real-save verification caught all of the following in our first two prototypes:
     - *Elden Ring*: item ID lookup order caused a helmet (`Greathelm`) to resolve as a weapon (`Poison Wakizashi`); `graces` and `remembrances` flag tables read `0/419` and `0/15` on a 75-hour save; `boss_defeat` included internal/DLC placeholder slots.
     - *Death Stranding DC*: `checkpoint.dat` looked "encrypted" from search results, but inspecting the real bytes revealed an unencrypted 24-byte size header + URL-encoded `[Slot]` INI + embedded PNG thumbnail before the encrypted payload—eliminating the need for decryption altogether.

---

## 2. Choosing Your Parsing Pattern

When adding a new game, inspect one real save file first and pick the lightest pattern that yields rich conversational hooks:

### Pattern A — Wrap an Existing Open-Source Parser
- **When to use:** Deep binary save formats (e.g., FromSoftware `.sl2`, RPGs with complex inventory/stat tables) where a community parser already exists on GitHub.
- **What you build:** A single read-only `brief` subcommand on top of the existing parser that:
  - Aggregates the 3–5 calls an agent would otherwise need into **one** command;
  - Filters noise/placeholders and fixes known ID collisions;
  - Normalizes keys to clean English JSON.
- **Example:** `elden-companion` (`python -m rezur brief --compact`).

### Pattern B — Container Metadata + Multi-Slot Timeline
- **When to use:** Games whose core save payload is encrypted or proprietary, **but** whose save container stores unencrypted slot metadata (title, playtime, chapter, location, objective, timestamp, thumbnail) alongside config files.
- **What you build:** A zero-dependency Python script using copy-on-read that scans all save slots (`autosave*`, `quicksave*`, `manualsave*`), validates container integrity, and reconstructs:
  - Current state (location, objective, playtime, settings);
  - Observed milestone timeline (orders/chapters completed);
  - Most recent play session summary (grouping saves within a 2-hour window).
- **Example:** `death-stranding-companion` (`python ds_brief.py --compact`).

### Pattern C — Native Plaintext / Structured Saves (JSON, XML, SQLite)
- **When to use:** Games like *Stardew Valley*, *Baldur's Gate 3* (extracted), *Hollow Knight* (decrypted JSON), or indie titles using SQLite/JSON/XML.
- **What you build:** Same copy-on-read + semantic distillation script; the main job is pruning 95% of raw fields down to the 5% that matter in conversation.

---

## 3. The 5-Step SOP for Adding a New Game

1. **Locate (Read-Only):** Find where the game stores saves on Windows/macOS/Linux (typically `%APPDATA%`, `%LOCALAPPDATA%`, `LocalLow`, or `Documents\My Games`). Copy one sample to a scratch folder.
2. **Inspect Before Searching Deeply:** Check the first 128 bytes and readable strings of the sample. Determine whether it is plaintext, container+metadata, or opaque binary.
3. **Pick Parser & Verify on Real Data:** Either wire an existing GitHub parser or write a small metadata reader. Run it on your real save and cross-check every field against what you actually remember from playing.
4. **Distill into a Compact Brief (`2–5 KB`):**
   - Follow `templates/brief-schema.json`: `meta` (health, version, timestamps) + `current` (stats/loadout/location/objective) + `progress` (completed/remaining milestones, recent session).
   - Drop raw internal IDs unless needed; omit anything that reads as empty/broken.
5. **Attach a Thin `SKILL.md`:**
   - Copy `templates/SKILL.template.md`.
   - Specify the exact one-liner command, the read-only guardrail, any sandbox note (e.g., Windows `%APPDATA%` / `%LOCALAPPDATA%` access), and 3–4 gameplay hooks to guide conversation.
   - **Do not** hardcode persona, tone, or language—let the user's agent handle that naturally.
