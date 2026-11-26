#!/usr/bin/env python3
"""Read-only AI-first briefing CLI for Death Stranding Director's Cut (PC).

Reads the unencrypted [Slot] metadata header from checkpoint.dat containers
using copy-on-read isolation (never modifies original save files) and emits a
compact JSON (or optional Markdown) briefing to stdout.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import pathlib
import re
import shutil
import sys
import tempfile
import urllib.parse
from typing import Any

EPOCH_0001 = datetime.datetime(1, 1, 1, tzinfo=datetime.timezone.utc)
SCHEMA_VERSION = "1.0"

# Matches trailing " - HH:MM:SS" playtime in Title
PLAYTIME_RE = re.compile(r"^(.*?)\s*-\s*(\d{2,3}:\d{2}:\d{2})\s*$")

# Order title patterns (Simplified Chinese + English fallback)
ORDER_PATTERNS = [
    ("completed", re.compile(r"^已完成订单[：:]\s*No\.\s*(\d+)\s*[“\"「]?(.+?)[”\"」]?$")),
    ("in_progress", re.compile(r"^正在执行的订单[：:]\s*No\.\s*(\d+)\s*[“\"「]?(.+?)[”\"」]?$")),
    ("completed", re.compile(r"^(?:Order\s+Completed|Completed\s+Order)[：:]\s*No\.\s*(\d+)\s*[\"“]?(.+?)[\"”]?$", re.I)),
    ("in_progress", re.compile(r"^(?:Order\s+in\s+Progress|Current\s+Order)[：:]\s*No\.\s*(\d+)\s*[\"“]?(.+?)[\"”]?$", re.I)),
]


def parse_playtime_seconds(hms: str | None) -> int | None:
    if not hms:
        return None
    parts = hms.split(":")
    if len(parts) != 3:
        return None
    try:
        h, m, s = (int(p) for p in parts)
        return h * 3600 + m * 60 + s
    except ValueError:
        return None


def parse_title(title: str) -> dict[str, Any]:
    playtime_str = None
    body = title.strip()
    m = PLAYTIME_RE.match(body)
    if m:
        body = m.group(1).strip()
        playtime_str = m.group(2)

    status = "unknown"
    order_no = None
    order_name = None
    for st, pat in ORDER_PATTERNS:
        om = pat.match(body)
        if om:
            status = st
            order_no = int(om.group(1))
            order_name = om.group(2).strip()
            break

    return {
        "raw": title,
        "summary": body,
        "playtime": playtime_str,
        "playtime_seconds": parse_playtime_seconds(playtime_str),
        "order_status": status,
        "order_number": order_no,
        "order_name": order_name,
    }


def parse_detail(detail: str) -> dict[str, str]:
    lines = [ln.strip() for ln in detail.split("\n")]
    while len(lines) < 3:
        lines.append("")
    return {
        "objective": lines[0],
        "next_hint": lines[1],
        "location": lines[2],
    }


def parse_checkpoint(path: pathlib.Path, extract_thumb: bool = False) -> dict[str, Any]:
    """Parse a copied checkpoint.dat file (read-only)."""
    raw = path.read_bytes()
    size = len(raw)
    if size < 24:
        raise ValueError(f"File too small ({size} bytes)")

    s1 = int(raw[0:8].split(b"\x00", 1)[0])
    s2 = int(raw[8:16].split(b"\x00", 1)[0])
    s3 = int(raw[16:24].split(b"\x00", 1)[0])
    valid_layout = (24 + s1 + s2 + s3) == size

    ini_bytes = raw[24 : 24 + s1]
    ini_text = ini_bytes.decode("utf-8", errors="replace")
    fields: dict[str, str] = {}
    for line in ini_text.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            fields[k.strip()] = urllib.parse.unquote(v.strip())

    mt_raw = int(fields.get("ModificationTime", "0") or "0")
    dt_utc = EPOCH_0001 + datetime.timedelta(microseconds=mt_raw) if mt_raw else None

    png_bytes = raw[24 + s1 : 24 + s1 + s2]
    has_valid_png = png_bytes.startswith(b"\x89PNG\r\n\x1a\n")

    parsed_title = parse_title(fields.get("Title", ""))
    parsed_detail = parse_detail(fields.get("Detail", ""))

    slot_name = path.parent.name
    slot_kind = "other"
    for kind in ("manualsave", "quicksave", "autosave"):
        if slot_name.lower().startswith(kind):
            slot_kind = kind
            break

    result: dict[str, Any] = {
        "slot": slot_name,
        "slot_kind": slot_kind,
        "valid_layout": valid_layout,
        "has_thumbnail": has_valid_png,
        "modified_utc": dt_utc.strftime("%Y-%m-%dT%H:%M:%SZ") if dt_utc else None,
        "modified_epoch_us": mt_raw,
        "subtitle": fields.get("SubTitle", ""),
        "title": parsed_title,
        "detail": parsed_detail,
    }
    if extract_thumb and has_valid_png:
        result["_thumb_bytes"] = png_bytes
    return result


def parse_game_settings(path: pathlib.Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    out: dict[str, str] = {}
    pat = re.compile(r'^"([^"]+)"\s+"([^"]*)"\s*$')
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = pat.match(line.strip())
        if m:
            out[m.group(1)] = m.group(2)

    summary: dict[str, Any] = {}
    if "GameDifficulty" in out:
        summary["difficulty_code"] = out["GameDifficulty"]
    if "AutoLogin" in out:
        summary["online_auto_login"] = out["AutoLogin"] == "1"
    if "AutoLikes" in out:
        summary["auto_likes"] = out["AutoLikes"] == "1"
    return summary


def find_save_root(explicit_dir: str | None = None) -> pathlib.Path:
    if explicit_dir:
        p = pathlib.Path(explicit_dir)
        if not p.is_dir():
            raise FileNotFoundError(f"Save directory not found: {p}")
        return p

    local_app = os.environ.get("LOCALAPPDATA", "")
    user_prof = os.environ.get("USERPROFILE", "")
    candidates: list[pathlib.Path] = []
    search_bases = []
    if local_app:
        search_bases.append(pathlib.Path(local_app) / "KojimaProductions" / "DeathStrandingDC")
        search_bases.append(pathlib.Path(local_app) / "KojimaProductions" / "DeathStranding")
    if user_prof:
        search_bases.append(pathlib.Path(user_prof) / "AppData" / "LocalLow" / "KojimaProductions" / "DeathStrandingDC")
        search_bases.append(pathlib.Path(user_prof) / "AppData" / "LocalLow" / "KojimaProductions" / "DeathStranding")

    for base in search_bases:
        if not base.is_dir():
            continue
        for child in base.iterdir():
            if child.is_dir() and any(child.glob("*/checkpoint.dat")):
                candidates.append(child)

    if not candidates:
        raise FileNotFoundError(
            "No Death Stranding save directory found under %LOCALAPPDATA%\\KojimaProductions. "
            "Pass --save-dir explicitly or run outside a restricted sandbox."
        )

    def newest_mtime(profile_dir: pathlib.Path) -> float:
        mtimes = [cp.stat().st_mtime for cp in profile_dir.glob("*/checkpoint.dat")]
        return max(mtimes) if mtimes else 0.0

    candidates.sort(key=newest_mtime, reverse=True)
    return candidates[0]


def build_brief(
    save_root: pathlib.Path,
    include_path: bool = False,
    export_thumb: str | None = None,
) -> dict[str, Any]:
    checkpoint_files = sorted(save_root.glob("*/checkpoint.dat"))
    if not checkpoint_files:
        raise FileNotFoundError(f"No checkpoint.dat files found in {save_root}")

    slots: list[dict[str, Any]] = []
    settings: dict[str, Any] = {}

    # Copy-on-read isolation: copy save files into a temporary directory before parsing
    with tempfile.TemporaryDirectory(prefix="ds_brief_") as tmp:
        tmp_root = pathlib.Path(tmp)
        for cp in checkpoint_files:
            slot_dir = tmp_root / cp.parent.name
            slot_dir.mkdir(parents=True, exist_ok=True)
            copied = slot_dir / "checkpoint.dat"
            shutil.copy2(cp, copied)
            slots.append(parse_checkpoint(copied, extract_thumb=bool(export_thumb)))

        cfg_src = save_root / "profile" / "game_settings.cfg"
        if cfg_src.is_file():
            cfg_copy = tmp_root / "game_settings.cfg"
            shutil.copy2(cfg_src, cfg_copy)
            settings = parse_game_settings(cfg_copy)

    slots.sort(key=lambda s: s["modified_epoch_us"])
    latest = slots[-1]

    thumb_exported = None
    if export_thumb and "_thumb_bytes" in latest:
        out_path = pathlib.Path(export_thumb)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(latest["_thumb_bytes"])
        thumb_exported = str(out_path)

    for s in slots:
        s.pop("_thumb_bytes", None)

    # Aggregate order timeline across all slots
    completed_orders: dict[int, dict[str, Any]] = {}
    seen_orders: dict[int, dict[str, Any]] = {}
    for s in slots:
        t = s["title"]
        ono = t["order_number"]
        if ono is None:
            continue
        entry = {
            "order_number": ono,
            "name": t["order_name"],
            "status": t["order_status"],
            "at_playtime": t["playtime"],
            "at_utc": s["modified_utc"],
        }
        if ono not in seen_orders:
            seen_orders[ono] = entry
        if t["order_status"] == "completed" and ono not in completed_orders:
            completed_orders[ono] = {
                "order_number": ono,
                "name": t["order_name"],
                "completed_at_playtime": t["playtime"],
                "completed_utc": s["modified_utc"],
            }
            seen_orders[ono]["status"] = "completed"

    # Detect most recent play session (gap <= 2 hours between consecutive saves)
    session_slots = [slots[-1]]
    for prev in reversed(slots[:-1]):
        gap_s = (session_slots[-1]["modified_epoch_us"] - prev["modified_epoch_us"]) / 1_000_000
        if gap_s <= 7200:
            session_slots.append(prev)
        else:
            break
    session_slots.reverse()

    session_start_pt = session_slots[0]["title"]["playtime_seconds"]
    session_end_pt = session_slots[-1]["title"]["playtime_seconds"]
    session_playtime_min = (
        round((session_end_pt - session_start_pt) / 60.0, 1)
        if session_start_pt is not None and session_end_pt is not None
        else None
    )
    session_completed = sorted(
        {
            s["title"]["order_number"]: s["title"]["order_name"]
            for s in session_slots
            if s["title"]["order_status"] == "completed" and s["title"]["order_number"] is not None
        }.items()
    )

    counts = {"autosave": 0, "quicksave": 0, "manualsave": 0, "other": 0}
    for s in slots:
        counts[s["slot_kind"]] += 1

    latest_pt_sec = latest["title"]["playtime_seconds"]
    hours_played = round(latest_pt_sec / 3600.0, 2) if latest_pt_sec is not None else None

    edition = "DEATH STRANDING DIRECTOR'S CUT" if "DIRECTOR'S CUT" in latest["subtitle"].upper() else "DEATH STRANDING"

    meta: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "game": edition,
        "read_only": True,
        "copy_on_read": True,
        "slots_total": len(slots),
        "slot_counts": counts,
        "all_containers_valid": all(s["valid_layout"] for s in slots),
        "latest_slot": latest["slot"],
        "latest_saved_utc": latest["modified_utc"],
    }
    if include_path:
        meta["save_dir"] = str(save_root)
    if thumb_exported:
        meta["exported_thumbnail"] = thumb_exported

    current: dict[str, Any] = {
        "playtime": latest["title"]["playtime"],
        "hours_played": hours_played,
        "location": latest["detail"]["location"] or None,
        "objective": latest["detail"]["objective"] or None,
        "next_hint": latest["detail"]["next_hint"] or None,
        "last_event": latest["title"]["summary"],
        "order_status": latest["title"]["order_status"],
        "order_number": latest["title"]["order_number"],
        "order_name": latest["title"]["order_name"],
        "settings": settings,
    }

    progress: dict[str, Any] = {
        "completed_orders_observed": len(completed_orders),
        "completed_orders": [completed_orders[k] for k in sorted(completed_orders)],
        "all_orders_seen": [seen_orders[k] for k in sorted(seen_orders)],
        "recent_session": {
            "saves_in_session": len(session_slots),
            "started_utc": session_slots[0]["modified_utc"],
            "ended_utc": session_slots[-1]["modified_utc"],
            "playtime_delta_minutes": session_playtime_min,
            "orders_completed": [
                {"order_number": ono, "name": name} for ono, name in session_completed
            ],
        },
    }

    return {
        "meta": meta,
        "current": current,
        "progress": progress,
    }


def render_markdown(brief: dict[str, Any]) -> str:
    m = brief["meta"]
    c = brief["current"]
    p = brief["progress"]
    rs = p["recent_session"]

    lines = [
        f"# {m['game']} — Save Briefing",
        "",
        f"- **Playtime:** {c['playtime']} ({c['hours_played']}h)",
        f"- **Location:** {c['location'] or 'Unknown'}",
        f"- **Main Objective:** {c['objective'] or 'None'}",
        f"- **Next Hint:** {c['next_hint'] or 'None'}",
        f"- **Last Event:** {c['last_event']}",
        f"- **Latest Slot:** `{m['latest_slot']}` ({m['latest_saved_utc']})",
        "",
        "## Recent Session",
        f"- **Window (UTC):** {rs['started_utc']} -> {rs['ended_utc']} (~{rs['playtime_delta_minutes']} min in-game)",
    ]
    if rs["orders_completed"]:
        done_str = ", ".join(f"No. {o['order_number']} {o['name']}" for o in rs["orders_completed"])
        lines.append(f"- **Orders Completed:** {done_str}")

    if p["completed_orders"]:
        lines.append("")
        lines.append(f"## Completed Orders Observed ({p['completed_orders_observed']})")
        for o in p["completed_orders"]:
            lines.append(f"- No. {o['order_number']} {o['name']} ({o['completed_at_playtime']})")

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Read-only AI-first briefing CLI for Death Stranding Director's Cut saves."
    )
    parser.add_argument("--save-dir", help="Explicit profile directory containing */checkpoint.dat")
    parser.add_argument("--compact", action="store_true", help="Emit minified single-line JSON")
    parser.add_argument("--format", choices=("json", "md"), default="json", help="Output format (default: json)")
    parser.add_argument("--include-path", action="store_true", help="Include local save directory path in output")
    parser.add_argument("--export-thumb", help="Optional path to export the latest save's embedded PNG thumbnail")
    args = parser.parse_args(argv)

    try:
        save_root = find_save_root(args.save_dir)
        brief = build_brief(
            save_root=save_root,
            include_path=args.include_path,
            export_thumb=args.export_thumb,
        )
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.format == "md":
        print(render_markdown(brief))
    elif args.compact:
        print(json.dumps(brief, ensure_ascii=False, separators=(",", ":")))
    else:
        print(json.dumps(brief, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
