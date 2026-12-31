# Rift Atlas Replay Analyzer Skill

An Agent Skill that decodes Rift Atlas replay files (`riftatlas-replay` v2 JSON) for **Riftbound: League of Legends TCG** matches, verifies card texts and rules, and delivers ranked, frame-by-frame gameplay coaching.

## Requirements
- Python 3.9+ (standard library only — no `pip install` needed)

## Installation
Unzip this archive so the `riftatlas-replay-analyzer/` folder sits inside your AI coding agent's `skills/` directory:

- **Antigravity (Global):** `~/.gemini/config/skills/riftatlas-replay-analyzer/`
  - Windows: `C:\Users\<you>\.gemini\config\skills\riftatlas-replay-analyzer\`
- **Antigravity (Workspace):** `<project>/.agents/skills/riftatlas-replay-analyzer/`
- **Claude Code:** `~/.claude/skills/riftatlas-replay-analyzer/` (or `<project>/.claude/skills/`)
- **Codex / Gemini CLI:** `~/.codex/skills/riftatlas-replay-analyzer/` or `~/.gemini/skills/riftatlas-replay-analyzer/`

## Usage
Once installed, attach or paste a Rift Atlas `.json` replay file in chat and ask:
> "Analyze this Riftbound replay"

## Standalone CLI
You can also run the decoder directly from a terminal:
```bash
python scripts/decode_replay.py path/to/replay.json
python scripts/decode_replay.py path/to/replay.json --summary
python scripts/decode_replay.py path/to/replay.json --frame 120
```
