---
name: gemini-sync
description: Run the Antigravity-to-Gemini Dev Pipeline handoff and iteration loop via pipeline_sync.py, Doc-native LIVE_INBOX, and .sync_staging/ files behind an explicit approval gate.
argument_hint: "<comments or topic>"
disable_model_invocation: true
allowed_tools: Bash, Read, Write
---

# Gemini Sync Alias (`/gemini-sync`)

## Plain-English Quick Start (AGY -> Gemini Web -> Back to AGY + FxckMcp)

Pick the right command for what you actually want:
- **Studying and hit your AGY usage limit?** Use **`/gemini-refine`** instead. It packs your notes into `.sync_staging/handoff.md` so you can keep working in Gemini Web (and with optional **FxckMcp**, Gemini Web reads and edits your **exact local study files** just like AGY while your quota resets), then brings everything back into AGY once your quota refreshes.
- **Maintaining a Doc/Sheet build tracker?** Use **`/pipeline-sync`** (`skills/pipeline-sync/SKILL.md`).

---

## Advanced / Dev Pipeline

Alias for `/pipeline-sync` (`skills/pipeline-sync/SKILL.md`). Use `pipeline_sync.py` (`iterate`, `pull`, `read-response`) to run the Doc-native `LIVE_INBOX` / `Spec Rev` and `.sync_staging/handoff.md` <-> `.sync_staging/response.md` loop.

## Guardrails

- **Split by Altitude:** Keep micro-iterations inside Antigravity (`/plan`, `/grill-me`, `/ponytail-review`); use Gemini Web for macro-iterations (`Spec Rev`, architecture, free Deep Research).
- **Bare Triggers & Approval Gate:** Keep `/commands` and `@mentions` bare, never write `GEMINI_API_KEY` to disk, and always preview returned prompts before executing.
- **First-Line-Only Trigger & Canonical Naming:** Keep `trigger:` on Line 1 of YAML frontmatter in workspace rules, and use "Cheat Sheet" for condensed study guides.

## Legacy Fallback

If the user explicitly requests `gemini.google.com` DOM automation, follow the Legacy Fallback in `skills/gemini-refine/SKILL.md` using `scripts/gemini_refine.py` and the `browser` subagent (`Model: "flash"`).

## What to do next

Tell the student to paste the command they want as the first line of a new chat message:
- **Student study handoff to Gemini Web (AGY -> Gemini Web -> Back to AGY):** Paste `/gemini-refine`.
- **Advanced Doc/Sheet tracker sync:** Paste `/pipeline-sync`.
- **Learn how FxckMcp stretches your quota:** Paste `/features quota`.
