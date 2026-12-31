---
name: riftatlas-replay-analyzer
description: >-
  Decodes and coaches Rift Atlas replay files (`format: "riftatlas-replay"`, v2
  node-graph JSON or expanded JSON) for Riftbound: League of Legends TCG matches.
  Use this skill whenever the user shares a Rift Atlas replay file or JSON payload,
  or asks to review, analyze, or find missed plays in a Riftbound match replay.
---

# Rift Atlas Replay Analyzer

Decode Rift Atlas replay files into an exact turn-by-turn state transcript, verify card texts and Riftbound rules, and deliver concrete, ranked gameplay feedback from the viewer's perspective.

## Workflow

### 1. Decode the Replay
Run [decode_replay.py](./scripts/decode_replay.py) to expand the `riftatlas-replay` v2 node-reference graph into a readable transcript, deck breakdown, automated checkpoints, and unique card list.

* **If the user provided a file path:**
  Run `scripts/decode_replay.py` (resolved relative to this `SKILL.md` directory):
  ```powershell
  python <skill-dir>/scripts/decode_replay.py "<path-to-replay>"
  ```
* **If the user pasted raw replay JSON into the prompt:**
  Write the JSON payload to a scratch file (or pipe it via `-` on stdin) and run `decode_replay.py` on it rather than manually tracing `{"r": N}` pointers.
* **Useful flags:**
  * `--summary` — Match metadata, decks, mulligans, checkpoints, and unique cards only.
  * `--player <name|id>` — Override the focus player (defaults to `viewerPlayerId`).
  * `--frame <N>` — Dump full board, hand, rune, chain, and showdown state for frame `N`.
  * `--json` — Emit fully dereferenced JSON for custom inspection.

Confirm the viewer's identity (`viewerPlayerId`) before evaluating decisions so feedback is framed from the right seat unless the user asks to review the opponent.

### 2. Verify Card Texts & Rules (Never Guess)
Do **not** rely on memory for printed Might, Energy/Power costs, errata, or Level/XP thresholds.

1. Read the **Unique Non-Rune Cards Seen in Match** section emitted by `decode_replay.py`.
2. Use web search to verify exact card text, stats, keywords, and costs for every card relevant to combat math, resource payments, or alternative lines (Legends, Champions, Battlefields, units, spells, and gear).
3. Consult [riftbound_rules_checklist.md](./references/riftbound_rules_checklist.md) for core mechanics (8th-point rule, Showdown Focus passing, Hidden timing/costs, Stun & 0-Might combat math, Ambush triggers, `Defy` cost limits, and Reckoner's Arena + Hunt interactions).

### 3. Audit Every Turn Systematically
Evaluate both the **Automated Checkpoints** from the script and the full turn-by-turn transcript across these dimensions:

1. **Setup & Mulligan:** Battlefield selection synergy, going 1st vs. 2nd rune curve (2 vs. 3 runes), and mulligan keeps/recycles.
2. **Resource & Rune Efficiency:** Ready runes left unused at end of turn, missed plays to base or controlled battlefields, and whether exhausted runes could have paid Power costs (Hidden / Equip) without sacrificing ready Energy.
3. **Known-Information Discipline:** After any hand reveal (`set_hand_reveal`, e.g., `Scuttle Crab` or `Sabotage`), check whether subsequent turns played around revealed Ambush units, combat tricks, Hidden cards, or bounce spells.
4. **Showdown Focus & Priority:** Check whether playing a card during `defender_response` *after* the attacker passed focus unnecessarily re-opened an Ambush/Reaction window when passing would have ended the showdown favorably.
5. **Combat Math & Positioning:** Check unit deployment (Base vs. controlled Battlefield to block "alone" triggers or protect Hold triggers), Stun/0-Might recall lines, lethal/8th-point sequencing, and Champion Zone vs. hand information hygiene.
6. **Manual Simulator Errors:** Rift Atlas is a manual tabletop client—flag any rules or counter errors (missed triggers, wrong unit trashed after combat, miscounted XP/Might, illegal `Defy` targets).

### 4. Present the Review
Structure your response so the user gets immediate, actionable coaching:

1. **Brief Summary:** Identify the matchup (player perspective, Legends, outcome) and highlight what the player did well.
2. **Ranked Key Moments / Missed Plays (Highest Impact First):** For each point, cite the exact **Turn and Frame**, explain **what happened**, give the **exact alternative line** (with verified rune/Energy/Power math), and trace the **concrete board/score consequence**.
3. **Minor Optimizations & Rules Notes:** Group smaller improvements (e.g., Champion Zone vs. hand sequencing, mulligan tweaks, manual combat/rules quirks) concisely at the end.

## Validation
Before finalizing the response, double-check:
* Every cited card cost, Might value, and keyword matches verified card text.
* Every suggested alternative line is strictly legal with the exact ready/exhausted runes, floating resources, and battlefield control present at that frame (use `--frame <N>` to confirm).
* No advice relies on hidden opponent information the player could not have known unless clearly labeled as hindsight/result-oriented.
