# Elden Ring Companion (Pattern A Reference)

The first verified companion in `GameCompanionsWithAI`, built by wrapping the open-source Python save parser **Rezur** with a single read-only `brief` command.

- **Repository:** [eurus0919/elden-companion](https://github.com/eurus0919/elden-companion)
- **Command:** `python -m rezur brief --compact`
- **Pattern:** Pattern A (Wrap an existing open-source binary parser + semantic cleaning)
- **Key real-save fixes:**
  - Prioritized equipment slot prefixes (`0x00000000` weapon, `0x10000000` armor, `0x20000000` talisman) to eliminate cross-category ID collisions.
  - Filtered internal/placeholder/Divine Tower entries from boss counts.
  - Omitted broken/zeroed flag groups (`graces`, `remembrances`) to prevent misleading AI responses.
  - Omitted full OS paths and SteamIDs by default.
