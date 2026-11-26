# GameCompanionsWithAI

A lightweight, stateless, **AI-first** workflow for turning local PC game saves into natural conversations with your AI companion.

> **Core idea:** Don't build another GUI save editor, and don't reverse-engineer every binary format from scratch. Wrap existing open-source parsers (or unencrypted container headers) into a **strictly read-only, privacy-safe, compact JSON briefing CLI + thin Agent Skill**.

## Why This Exists

Most open-source save tools on GitHub are built for humans who want to edit stats or browse 100-column tables. When you hand them to an AI agent directly, you hit four walls:
1. **Too noisy / token-heavy** (raw dumps full of internal IDs and placeholder flags).
2. **Unsafe by default** (write commands sitting next to read commands, or reading live files directly).
3. **Privacy leaks** (echoing local OS paths and SteamIDs into chat logs).
4. **Data bugs hidden in raw output** (ID collisions, dead flags, localized CLI errors).

`GameCompanionsWithAI` solves this with a 3-layer contract verified on two completely different games.

## Architecture

```text
Local PC Save
   │
   ▼  (1) Locate & Copy-on-Read Isolation (strictly read-only, temp copy)
Parser / Container Reader
   │  - Pattern A: Wrap an existing GitHub CLI parser (e.g., Elden Ring)
   │  - Pattern B: Parse unencrypted container metadata directly (e.g., Death Stranding DC)
   ▼  (2) Semantic Cleaning & Distillation (2–5 KB compact JSON to stdout)
Briefing CLI (`--compact`, optional `--format md`)
   │
   ▼  (3) Thin Agent Skill (`SKILL.md`: read-only guardrail + conversation hooks)
AI Companion Chat
```

## Verified Companions

| Game | Save Format | Pattern Used | Dependencies | Output Size | Link |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Elden Ring** | Single multi-slot binary (`ER0000.sl2`) | **Pattern A:** Wrap open-source Python parser (`rezur`) + fix ID/flag bugs | Python stdlib | ~3.0 KB JSON | [companions/elden-ring](companions/elden-ring/README.md) (`eurus0919/elden-companion`) |
| **Death Stranding Director's Cut** | Multi-slot containers (`*/checkpoint.dat` + `game_settings.cfg`) | **Pattern B:** Copy-on-read unencrypted `[Slot]` INI headers + timeline aggregation | Python stdlib (zero deps) | ~2.3 KB JSON | [companions/death-stranding-dc](companions/death-stranding-dc/README.md) |

## Key Design Decisions

- **Stateless by default:** No local diff snapshots or persistent Markdown caches on disk. Every call reads the freshest save so the AI never talks from stale state. (Optional `--format md` prints to stdout only.)
- **Copy-on-read over permanent backups:** Copy the save to a temp directory, parse, and delete the temp copy immediately. Safe even while the game is running, with zero leftover `.bak` files.
- **No tone/persona baked into `SKILL.md`:** Your agent already knows your language and relationship style from its own memory. The skill stays strictly about the tool contract and gameplay hooks.

## Repository Layout

- [`METHODOLOGY.md`](METHODOLOGY.md) — Full 5-step SOP, design principles, and real-world lessons learned.
- [`templates/brief-schema.json`](templates/brief-schema.json) — Reference JSON skeleton for new game companions.
- [`templates/SKILL.template.md`](templates/SKILL.template.md) — Minimal Agent Skill template.
- [`companions/elden-ring/`](companions/elden-ring/) — Pattern A reference (`elden-companion`).
- [`companions/death-stranding-dc/`](companions/death-stranding-dc/) — Pattern B working implementation (`ds_brief.py` + `SKILL.md`).
