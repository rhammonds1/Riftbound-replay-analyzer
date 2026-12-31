#!/usr/bin/env python3
"""Decode Rift Atlas replay files (format: riftatlas-replay, v2 node-graph or expanded JSON)
into a readable turn-by-turn match transcript with automated tactical checkpoints.

Usage:
    python decode_replay.py <path/to/replay.json>
    python decode_replay.py -                      # read JSON from stdin
    python decode_replay.py replay.json --player RobTheAwesome
    python decode_replay.py replay.json --frame 72
    python decode_replay.py replay.json --summary
    python decode_replay.py replay.json --json     # output dereferenced JSON
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
from typing import Any


def extract_replay_json(raw_text: str) -> dict[str, Any]:
    """Parse a Rift Atlas replay JSON object, even if surrounded by extra text."""
    text = raw_text.lstrip("\ufeff").strip()
    if text.startswith("{"):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

    marker = '"riftatlas-replay"'
    pos = text.find(marker)
    if pos == -1:
        raise ValueError("Input does not contain a 'riftatlas-replay' JSON payload.")

    # Walk backwards to find the opening '{' of the enclosing object
    start = text.rfind("{", 0, pos)
    if start == -1:
        raise ValueError("Could not locate opening brace for 'riftatlas-replay' object.")

    decoder = json.JSONDecoder()
    obj, _ = decoder.raw_decode(text, start)
    return obj


def dereference_replay(data: dict[str, Any]) -> dict[str, Any]:
    """Expand v2 node-reference graph into standard Python dicts/lists."""
    if data.get("format") == "riftatlas-replay" and "nodes" in data and "root" in data:
        nodes = data["nodes"]
        cache: dict[int, Any] = {}

        def resolve(value: Any) -> Any:
            if isinstance(value, dict) and len(value) == 1 and "r" in value:
                idx = value["r"]
                if idx not in cache:
                    node = nodes[idx]
                    tag = node[0]
                    payload = node[1]
                    if tag == "a":
                        cache[idx] = [resolve(item) for item in payload]
                    elif tag == "o":
                        cache[idx] = {k: resolve(v) for k, v in payload}
                    else:
                        cache[idx] = node
                return cache[idx]
            if isinstance(value, list):
                return [resolve(item) for item in value]
            if isinstance(value, dict):
                return {k: resolve(v) for k, v in value.items()}
            return value

        return resolve(data["root"])
    return data


def fmt_card(c: dict[str, Any], include_code: bool = False) -> str:
    flags: list[str] = []
    if c.get("exhausted"):
        flags.append("exh")
    if c.get("hidden"):
        flags.append("HIDDEN")
    if c.get("revealedToOpponent"):
        flags.append("rev")
    if c.get("attachedToCardId"):
        flags.append("eq")
    if c.get("whiteCounter"):
        flags.append(f"w:{c['whiteCounter']}")
    if c.get("redCounter"):
        flags.append(f"r:{c['redCounter']}")
    name = c.get("name", c.get("cardCode", "Unknown"))
    if include_code and c.get("cardCode"):
        name = f"{name} [{c['cardCode']}]"
    return f"{name}({','.join(flags)})" if flags else name


def fmt_cards(cards: list[dict[str, Any]] | None) -> str:
    if not cards:
        return "-"
    return ", ".join(fmt_card(c) for c in cards)


def fmt_runes(runes: list[dict[str, Any]] | None) -> str:
    if not runes:
        return "0"
    ready_by_type: dict[str, int] = {}
    exh_by_type: dict[str, int] = {}
    for r in runes:
        rname = r.get("name", "Rune").replace(" Rune", "")
        if r.get("exhausted"):
            exh_by_type[rname] = exh_by_type.get(rname, 0) + 1
        else:
            ready_by_type[rname] = ready_by_type.get(rname, 0) + 1
    ready_total = sum(ready_by_type.values())
    parts = []
    if ready_by_type:
        parts.append("rdy: " + ", ".join(f"{v} {k}" for k, v in sorted(ready_by_type.items())))
    if exh_by_type:
        parts.append("exh: " + ", ".join(f"{v} {k}" for k, v in sorted(exh_by_type.items())))
    return f"{len(runes)} total ({ready_total} rdy | {'; '.join(parts)})"


def deck_counts(deck_obj: dict[str, Any] | None) -> dict[str, int]:
    if not deck_obj:
        return {}
    sections = deck_obj.get("sections", {})
    counts: dict[str, int] = {}
    for sec in ("mainDeck", "champion", "legend", "battlefields", "runes"):
        for item in sections.get(sec, []) or []:
            key = f"{item['name']} [{item['cardCode']}]"
            counts[key] = counts.get(key, 0) + int(item.get("count", 1))
    return counts


def sideboard_diff(player: dict[str, Any]) -> tuple[list[str], list[str]]:
    reg = deck_counts(player.get("registeredDeck"))
    sub = deck_counts(player.get("submittedDeck"))
    added: list[str] = []
    removed: list[str] = []
    for k in sorted(set(reg) | set(sub)):
        delta = sub.get(k, 0) - reg.get(k, 0)
        if delta > 0:
            added.append(f"+{delta} {k}")
        elif delta < 0:
            removed.append(f"{delta} {k}")
    return added, removed


def collect_unique_cards(frames: list[dict[str, Any]]) -> list[tuple[str, str, str]]:
    """Collect all unique (cardCode, name, type) encountered in play/hand/board/battlefields."""
    seen: dict[str, tuple[str, str, str]] = {}
    for fr in frames:
        st = fr.get("state", {})
        for pl in st.get("players", []):
            bf_code = pl.get("selectedBattlefieldCardCode")
            bf_name = pl.get("selectedBattlefield")
            if bf_code and bf_name:
                seen[bf_code] = (bf_code, bf_name, "battlefield")
            b = pl.get("board", {})
            for zone in (
                "legend",
                "champion",
                "hand",
                "base",
                "battlefieldA",
                "battlefieldB",
                "battlefieldC",
                "battlefieldToken",
                "trash",
                "banished",
            ):
                for c in b.get(zone, []) or []:
                    code = c.get("cardCode", "")
                    if code and c.get("type") != "rune":
                        seen[code] = (code, c.get("name", ""), c.get("type", ""))
    return sorted(seen.values(), key=lambda x: (x[2], x[1], x[0]))


def get_battlefield_names(frames: list[dict[str, Any]]) -> dict[str, str]:
    """Map battlefieldA/battlefieldB to player-selected battlefield names."""
    bf_map = {"battlefieldA": "Battlefield A", "battlefieldB": "Battlefield B", "battlefieldC": "Battlefield C"}
    for fr in frames:
        players = fr.get("state", {}).get("players", [])
        for pl in players:
            seat = pl.get("seat")
            bf = pl.get("selectedBattlefield")
            if bf:
                if seat == 0:
                    bf_map["battlefieldA"] = bf
                elif seat == 1:
                    bf_map["battlefieldB"] = bf
                elif seat == 2:
                    bf_map["battlefieldC"] = bf
    return bf_map


def player_xp(board: dict[str, Any]) -> str:
    xp_parts = []
    if board.get("legendXp"):
        xp_parts.append(f"legendXp={board['legendXp']}")
    for leg in board.get("legend", []) or []:
        if leg.get("whiteCounter"):
            xp_parts.append(f"legendCounter={leg['whiteCounter']}")
    return ", ".join(xp_parts) if xp_parts else "0"


def format_player_snapshot(pl: dict[str, Any], bf_map: dict[str, str], show_runes: bool = False) -> list[str]:
    b = pl.get("board", {})
    lines = []
    header = (
        f"  {pl['name']} | Score: {b.get('score', 0)} | XP: {player_xp(b)} | "
        f"Runes: {fmt_runes(b.get('runeArea'))}"
    )
    if b.get("floatingEnergy") or b.get("floatingPower"):
        header += f" | Float: {b.get('floatingEnergy', 0)}E/{b.get('floatingPower', 0)}P"
    lines.append(header)
    lines.append(f"    ChampZone: {fmt_cards(b.get('champion'))} | Hand({len(b.get('hand', []))}): {fmt_cards(b.get('hand'))}")
    board_parts = [f"Base: {fmt_cards(b.get('base'))}"]
    for zk in ("battlefieldA", "battlefieldB", "battlefieldC"):
        if b.get(zk) or zk in ("battlefieldA", "battlefieldB"):
            board_parts.append(f"{bf_map[zk]}: {fmt_cards(b.get(zk))}")
    lines.append("    " + " | ".join(board_parts))
    if b.get("trash"):
        lines.append(f"    Trash({len(b['trash'])}): {fmt_cards(b.get('trash'))}")
    if b.get("banished"):
        lines.append(f"    Banished: {fmt_cards(b.get('banished'))}")
    if show_runes and b.get("runeArea"):
        lines.append(f"    RuneArea: {fmt_cards(b.get('runeArea'))}")
    return lines


def analyze_checkpoints(
    frames: list[dict[str, Any]],
    focus_player_id: str | None,
    bf_map: dict[str, str],
) -> list[str]:
    """Detect high-signal moments and potential misplays for review."""
    notes: list[str] = []
    prev_state: dict[str, Any] | None = None

    for fr in frames:
        st = fr.get("state", {})
        idx = fr.get("index")
        turn = fr.get("turnNumber", "?")
        act = fr.get("actionType")
        actor = fr.get("actorPlayerId")
        players_by_id = {p["id"]: p for p in st.get("players", [])}

        # 1. Ending turn with >= 2 ready runes while holding cards (or >= 1 ready rune + Hidden card while controlling a BF)
        if act == "end_turn" and prev_state is not None:
            prev_active_id = prev_state.get("activeTurnPlayerId")
            prev_players = {p["id"]: p for p in prev_state.get("players", [])}
            if prev_active_id and (focus_player_id is None or prev_active_id == focus_player_id):
                pl = prev_players.get(prev_active_id)
                if pl:
                    b = pl["board"]
                    rdy_runes = [r for r in b.get("runeArea", []) if not r.get("exhausted")]
                    hand = b.get("hand", [])
                    controls_bf = any(
                        bool(b.get(z)) for z in ("battlefieldA", "battlefieldB", "battlefieldC")
                    )
                    hidden_in_hand = [c["name"] for c in hand if "Hidden" in (c.get("keywords") or [])]
                    if len(rdy_runes) >= 2 and hand:
                        notes.append(
                            f"- **T{prev_state.get('turnNumber')} end (before Frame {idx}) — {pl['name']}** "
                            f"ended turn with **{len(rdy_runes)} ready runes** ({fmt_runes(b.get('runeArea'))}) "
                            f"and hand: {fmt_cards(hand)}."
                        )
                    elif len(rdy_runes) >= 1 and controls_bf and hidden_in_hand:
                        notes.append(
                            f"- **T{prev_state.get('turnNumber')} end (before Frame {idx}) — {pl['name']}** "
                            f"controlled a battlefield with **{len(rdy_runes)} ready rune(s)** and unhidden "
                            f"Hidden card(s) in hand: {', '.join(hidden_in_hand)}."
                        )

        # 2. Playing a card during defender_response after attacker passed focus
        if act in ("chain_add", "move_card") and prev_state is not None:
            pending = prev_state.get("pendingBattlefieldConquerAssist") or {}
            if pending.get("stage") == "defender_response" and actor == pending.get("defenderPlayerId"):
                if focus_player_id is None or actor == focus_player_id:
                    zone = pending.get("zone", "battlefield")
                    bf_name = bf_map.get(zone, zone)
                    pl_name = players_by_id.get(actor, {}).get("name", actor)
                    chain_names = [e["card"]["name"] for e in st.get("chainEntries", [])]
                    played = ", ".join(chain_names) if chain_names else act
                    notes.append(
                        f"- **T{turn} (Frame {idx}) — {pl_name}** played **{played}** during defender response "
                        f"at **{bf_name}** *after attacker passed focus* (re-opens attacker focus/Reaction/Ambush window)."
                    )

        # 3. Hand reveal events (tracks public knowledge going forward)
        if act == "set_hand_reveal":
            logs = st.get("log", [])
            if logs:
                notes.append(f"- **T{turn} (Frame {idx}) — Hand Info:** {logs[0].get('text')}")

        # 4. Playing a Champion from hand while same-named Champion sits in Champion Zone
        if act == "move_card" and prev_state is not None:
            logs = st.get("log", [])
            text = logs[0].get("text", "") if logs else ""
            if "from hand to" in text and (focus_player_id is None or actor == focus_player_id):
                pl = players_by_id.get(actor)
                if pl:
                    champ_names = {c.get("name") for c in pl["board"].get("champion", [])}
                    for cname in champ_names:
                        if cname and f"played {cname} from hand" in text:
                            notes.append(
                                f"- **T{turn} (Frame {idx}) — {pl['name']}** played **{cname}** from **hand** "
                                f"instead of the public **Champion Zone** (leaks extra copy)."
                            )

        prev_state = st

    return notes


def render_report(
    root: dict[str, Any],
    focus_player_arg: str | None = None,
    summary_only: bool = False,
    single_frame: int | None = None,
) -> str:
    frames = root.get("frames", [])
    if not frames:
        return "No frames found in replay."

    bf_map = get_battlefield_names(frames)
    players_meta = root.get("players", [])
    viewer_id = root.get("viewerPlayerId")

    focus_player_id = viewer_id
    if focus_player_arg:
        for p in players_meta:
            if focus_player_arg.lower() in (p["id"].lower(), p["name"].lower()):
                focus_player_id = p["id"]
                break

    if single_frame is not None:
        matches = [f for f in frames if f.get("index") == single_frame]
        if not matches:
            return f"Frame {single_frame} not found (valid: 0..{len(frames)-1})."
        fr = matches[0]
        st = fr["state"]
        out = [f"# Frame {fr['index']} | Turn {fr.get('turnNumber', '-')} | {fr.get('actionType')} | actor={fr.get('actorPlayerId', '-')}"]
        if st.get("log"):
            out.append(f"Latest log: {st['log'][0].get('text')}")
        if st.get("chainEntries"):
            out.append("Chain: " + ", ".join(fmt_card(e["card"]) for e in st["chainEntries"]))
        if st.get("pendingBattlefieldConquerAssist"):
            out.append(f"Showdown: {json.dumps(st['pendingBattlefieldConquerAssist'])}")
        for pl in st.get("players", []):
            out.extend(format_player_snapshot(pl, bf_map, show_runes=True))
        return "\n".join(out)

    last_state = frames[-1]["state"]
    first_in_game = next((f for f in frames if f["state"].get("phase") == "in_game"), frames[0])
    outcome = last_state.get("gameOutcome") or {}
    players_by_id = {p["id"]: p for p in last_state.get("players", [])}

    winner_names = [players_by_id[w]["name"] for w in outcome.get("winnerPlayerIds", []) if w in players_by_id]
    viewer_name = players_by_id.get(viewer_id, {}).get("name", viewer_id or "Unknown")

    out: list[str] = []
    out.append("# Rift Atlas Replay Breakdown")
    out.append("")
    out.append("## Match Metadata")
    out.append(f"- **Replay ID:** `{root.get('replayId', '-')}` | **Format:** {last_state.get('playMode', '-')} / {last_state.get('matchFormat', '-')} / {last_state.get('gameVariant', '-')}")
    out.append(f"- **Viewer / Perspective:** **{viewer_name}** (`{viewer_id}`)")
    if winner_names:
        out.append(
            f"- **Outcome:** {', '.join(winner_names)} won on Turn {outcome.get('decidedAtTurnNumber', '?')} "
            f"(reason: `{outcome.get('reason', 'unknown')}`)"
        )
    out.append(f"- **Battlefields:** A = **{bf_map['battlefieldA']}** | B = **{bf_map['battlefieldB']}**")

    first_pid = first_in_game["state"].get("firstPlayerId")
    if first_pid and first_pid in players_by_id:
        out.append(f"- **First Player:** {players_by_id[first_pid]['name']}")

    out.append("")
    out.append("## Players & Decks")
    for pl in last_state.get("players", []):
        role = " (YOU / Viewer)" if pl["id"] == viewer_id else " (Opponent)"
        sec = (pl.get("submittedDeck") or {}).get("sections", {})
        legend = ", ".join(f"{c['name']} [{c['cardCode']}]" for c in sec.get("legend", [])) or "-"
        champ = ", ".join(f"{c['name']} [{c['cardCode']}]" for c in sec.get("champion", [])) or "-"
        runes = ", ".join(f"{c['count']}x {c['name']}" for c in sec.get("runes", [])) or "-"
        out.append(f"### Seat {pl.get('seat')}: {pl['name']}{role}")
        out.append(f"- **Legend:** {legend}")
        out.append(f"- **Champion:** {champ}")
        out.append(f"- **Selected Battlefield:** {pl.get('selectedBattlefield', '-')} [{pl.get('selectedBattlefieldCardCode', '-')}]")
        out.append(f"- **Runes:** {runes}")
        added, removed = sideboard_diff(pl)
        if added or removed:
            out.append(f"- **Sideboard Changes:** In: {', '.join(added) or '-'} | Out: {', '.join(removed) or '-'}")
        else:
            out.append("- **Sideboard Changes:** None")

    # Mulligan summary
    mull_frame = next((f for f in frames if f["state"].get("phase") == "mulligan"), None)
    if mull_frame:
        out.append("")
        out.append("## Opening Hands & Mulligans")
        mull_players = {p["id"]: p for p in mull_frame["state"].get("players", [])}
        in_game_players = {p["id"]: p for p in first_in_game["state"].get("players", [])}
        for pid, mpl in mull_players.items():
            igpl = in_game_players.get(pid, mpl)
            out.append(f"- **{mpl['name']}** opening 4: {fmt_cards(mpl['board'].get('hand'))}")
            out.append(f"  - Post-mulligan / T1 hand: {fmt_cards(igpl['board'].get('hand'))}")

    # Automated tactical checkpoints
    checkpoints = analyze_checkpoints(frames, focus_player_id, bf_map)
    out.append("")
    out.append("## Automated Checkpoints to Review")
    if checkpoints:
        out.extend(checkpoints)
    else:
        out.append("- No heuristic checkpoints flagged.")

    # Unique cards list (for card text verification)
    unique_cards = collect_unique_cards(frames)
    out.append("")
    out.append("## Unique Non-Rune Cards Seen in Match")
    for code, name, ctype in unique_cards:
        out.append(f"- `{code}` — **{name}** ({ctype})")

    if summary_only:
        return "\n".join(out)

    # Full Turn-by-Turn Transcript
    out.append("")
    out.append("## Turn-by-Turn Transcript")

    seen_logs: set[Any] = set()
    current_turn: Any = None
    snapshot_actions = {
        "submit_mulligan",
        "end_turn",
        "concession",
        "move_card",
        "chain_add",
        "chain_resolve",
        "set_card_hidden",
        "equip_card",
        "move_cards_to_trash_batch",
        "battlefield_conquer_confirm",
        "set_hand_reveal",
        "animate_orianna_gear",
        "payment_batch",
        "rune_batch",
        "create_token",
    }

    for fr in frames:
        st = fr["state"]
        logs = st.get("log", [])
        new_logs = []
        for l in logs:
            lid = l.get("id") or (l.get("createdAt"), l.get("text"))
            if lid not in seen_logs:
                seen_logs.add(lid)
                new_logs.append(l)

        turn = fr.get("turnNumber")
        act = fr.get("actionType")
        actor = fr.get("actorPlayerId")
        active_pid = st.get("activeTurnPlayerId")
        active_name = players_by_id.get(active_pid, {}).get("name", "")

        if turn != current_turn and turn is not None:
            current_turn = turn
            out.append("")
            out.append(f"### Turn {turn} — {active_name}")

        elapsed_s = fr.get("elapsedMs", 0) / 1000.0
        header = f"[F{fr['index']:03d} | {elapsed_s:5.1f}s | {act}]"
        extra = []
        if act in ("adjust_card_counter", "clear_card_counter"):
            for pl in st.get("players", []):
                b = pl["board"]
                for z in ("legend", "base", "battlefieldA", "battlefieldB", "battlefieldC"):
                    for c in b.get(z, []) or []:
                        if c.get("whiteCounter") or c.get("redCounter"):
                            extra.append(f"{pl['name']}:{z}:{fmt_card(c)}")
        elif act == "target_arrow_add":
            arrows = st.get("targetArrowsByPlayer", {})
            extra.append(f"arrows={json.dumps(arrows)}")
        elif act == "set_card_hidden":
            extra.append("toggled hidden flag")
        if st.get("pendingBattlefieldConquerAssist"):
            pba = st["pendingBattlefieldConquerAssist"]
            extra.append(f"showdown={pba.get('zone')}:{pba.get('stage')}")

        if new_logs:
            log_str = " // ".join(l.get("text", "") for l in reversed(new_logs))
            ext_str = f" | {'; '.join(extra)}" if extra else ""
            out.append(f"{header} {log_str}{ext_str}")
        elif extra:
            out.append(f"{header} {'; '.join(extra)}")

        if act in snapshot_actions and st.get("phase") == "in_game":
            for pl in st.get("players", []):
                if act in ("submit_mulligan", "end_turn", "concession") or pl["id"] == actor:
                    out.extend(format_player_snapshot(pl, bf_map))

    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser(description="Decode Rift Atlas replay files for tactical review.")
    parser.add_argument("input", help="Path to replay JSON file, or '-' to read from stdin.")
    parser.add_argument("--player", help="Focus checkpoints on a specific player name or ID (defaults to viewerPlayerId).")
    parser.add_argument("--summary", action="store_true", help="Print metadata, decks, checkpoints, and card list only.")
    parser.add_argument("--frame", type=int, help="Inspect full state of a single frame index.")
    parser.add_argument("--json", action="store_true", help="Output fully dereferenced JSON instead of Markdown report.")
    args = parser.parse_args()

    if args.input == "-":
        raw = sys.stdin.read()
    else:
        raw = pathlib.Path(args.input).read_text(encoding="utf-8")

    replay = extract_replay_json(raw)
    root = dereference_replay(replay)

    if args.json:
        print(json.dumps(root, indent=2))
        return 0

    print(
        render_report(
            root,
            focus_player_arg=args.player,
            summary_only=args.summary,
            single_frame=args.frame,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
