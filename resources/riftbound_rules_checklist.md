# Riftbound TCG Rules & Replay Coaching Checklist

Reference guide for verifying legality, combat math, and missed lines when reviewing Rift Atlas replays. Always verify exact card texts for unfamiliar or recently errata'd cards via web search—never guess printed Might, Energy/Power costs, or keywords.

---

## 1. Scoring & The 8th-Point Rule (1v1 Duel)
- First to **8 points** wins.
- **Conquer (+1):** Immediately when you take control of a battlefield by winning a showdown/combat or moving onto an uncontested battlefield.
- **Hold (+1):** At the start of your turn (Beginning Phase) for each battlefield you control.
- **Final Point Restriction (7 → 8):**
  - **Holding** at 7 points wins immediately with no restriction.
  - **Conquering** for your 8th point requires you to have already scored off **every** battlefield that turn. If you conquer only one battlefield at 7 points without having scored the other(s) that turn, you **draw a card instead** of gaining the 8th point.
  - Winning via Conquer from 7 points therefore requires scoring both battlefields in the same turn (e.g., Hold one + Conquer the other, or Conquer both in one turn).

---

## 2. Showdowns, Focus, Priority & Ambush
- Moving units onto a battlefield you do not control starts a **Showdown** (a Combat Showdown if enemy units are present).
- **Focus order:** The **attacker** receives Focus first, then passes to the **defender**.
- **Consecutive passes close the showdown immediately:** Once both players pass Focus consecutively without starting a chain, the showdown closes and proceeds directly to Combat Damage. **Neither player gets a post-pass Reaction/Ambush window.**
- **Re-opening trap:** If the attacker passes Focus and the defender plays an Action or flips a Hidden card, Focus returns to the attacker after resolution—giving them a window to play **Reactions** or **Ambush** units (e.g., `Kha'Zix, Mutating Horror`, `Rengar, Trophy Hunter`, `Spinning Axe`).
- **Ambush:** Grants Reaction speed *only* when played to a battlefield where you already control a unit. Units that enter mid-showdown receive attacker/defender designation immediately and trigger *"When I attack or defend"* abilities.

---

## 3. Runes, Energy, Power & Costs
- **Channeling:** Player 1 channels 2 runes on Turn 1; Player 2 channels 3 runes on their first turn; 2 runes per turn thereafter (up to 12 rune deck).
- **Energy vs. Power:**
  - **Energy (E):** Paid by exhausting ready runes.
  - **Power (P):** Paid by **recycling** a matching-domain rune to the bottom of the rune deck.
  - **Same-rune rule:** A single ready rune can be **exhausted for 1 Energy AND recycled for 1 Power** in the same payment.
  - **Exhausted runes can be recycled for Power** (including for **Hidden** or **Equip** costs) without spending ready Energy.
- **Counterspell cost checks (e.g., `Defy`):** `Defy` checks the spell's **printed base cost** (≤ 4 Energy AND ≤ 1 Power), ignoring discounts. Spells with 2+ Power (like `Rebuke` at 2E/2P) **cannot** be countered by `Defy`. `Defy` only counters **spells**, not Gear (like `Spinning Axe`).

---

## 4. Hidden Cards
- **Hiding:** Open state on your turn; requires **controlling a battlefield** and **recycling 1 matching-domain rune** (can recycle an already exhausted rune). Maximum 1 hidden card per battlefield.
- **Timing:** Cannot be played the same turn it is hidden. On subsequent turns it can be played as a **Reaction for 0 base cost** (effects/units target or enter at that battlefield).
- **Loss of control:** If you lose control of a battlefield outside an active showdown, your hidden card there is trashed. During an active showdown, the battlefield is contested until combat resolves, allowing you to flip before it would be trashed.

---

## 5. Combat Damage, Stun, 0-Might & Recall
- **Simultaneous damage:** Both sides deal damage equal to total unstunned Might and assign lethal damage to enemy units.
- **Stunned units:** Deal **0 combat damage**, but **keep their full Might** for surviving damage and **still take normal lethal damage**.
- **0-Might units (e.g., `Scuttle Crab`):** Do **not** die automatically. Killing any unit—including a 0-Might unit—requires **at least 1 nonzero damage** assigned to it. Therefore, if a stunned attacker (0 combat damage) attacks a lone 0-Might defender, **both survive**, creating a tie.
- **Ties & Recall:** If at least one unit from both sides survives combat damage, it is a tie: **all surviving attackers recall to base**, no Conquer occurs, and neither player wins combat (no "When you win a combat" triggers like `Draven, Glorious Executioner`).

---

## 6. Deployment & Information Hygiene
- **Deploying to a controlled battlefield:** Units can be played directly onto a battlefield you control (not just Base). Always check whether deploying onto a battlefield:
  - Prevents "alone" triggers (e.g., `Kha'Zix, Mutating Horror`).
  - Protects a critical Hold / double-trigger (e.g., **Reckoner's Arena** activates Conquer effects when you Hold there, **doubling Hunt XP** since Hunt triggers on Conquer or Hold).
  - Or exposes the unit unnecessarily to battlefield-only removal (`Rebuke`, `Gust`, `Skyward Strike`).
- **Champion Zone vs. Hand:** When holding a copy of your chosen Champion in hand while another sits publicly in the Champion Zone, playing the **Champion Zone copy first** conceals the extra copy in hand (unless specifically playing around hand disruption like `Sabotage`).
- **Known Information Tracking:** When effects like `Scuttle Crab` Deathknell or `Sabotage` reveal the opponent's hand (`set_hand_reveal` in replay), track every revealed card across subsequent turns to evaluate whether the player respected known Ambush units, combat tricks, Hidden cards, or bounce spells.

---

## 7. Replay File Format Notes (`riftatlas-replay` v2)
- Top-level keys: `format` (`"riftatlas-replay"`), `version` (`2`), `nodes` (indexed array), `root` (`{"r": idx}`).
- Each node is either `["a", [...]]` (array) or `["o", [[key, val], ...]]` (object), with internal pointers encoded as `{"r": nodeIndex}`.
- `root.viewerPlayerId` identifies the player whose perspective the replay was exported from ("YOU").
- Deck and rune arrays pop from the **end** of the array when drawing/channeling.
- In Rift Atlas UI, players often track temporary Might buffs or Legend XP manually using `whiteCounter` / `redCounter` adjustments—check `legendXp` AND `legend[0].whiteCounter`, and cross-check combat cleanup for manual mistakes.
