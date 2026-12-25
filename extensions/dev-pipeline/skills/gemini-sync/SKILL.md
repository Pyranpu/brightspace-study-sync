---
name: gemini-sync
description: Run the Antigravity-to-Gemini Dev Pipeline handoff and iteration loop via pipeline_sync.py, Doc-native LIVE_INBOX, and .sync_staging/ files behind an explicit approval gate.
argument_hint: "<comments or topic>"
disable_model_invocation: true
allowed_tools: Bash, Read, Write
---

# Gemini Dev Pipeline Handoff (`/gemini-sync`)

Alias for `/pipeline-sync` (`skills/pipeline-sync/SKILL.md`). Use `pipeline_sync.py` (`iterate`, `pull`, `read-response`) to run the Doc-native `LIVE_INBOX` / `Spec Rev` and `.sync_staging/handoff.md` <-> `.sync_staging/response.md` loop.

## Guardrails

- **Split by Altitude:** Keep micro-iterations inside Antigravity (`/plan`, `/grill-me`, `/ponytail-review`); use Gemini Web for macro-iterations (`Spec Rev`, architecture, free Deep Research).
- **Bare Triggers & Approval Gate:** Keep `/commands` and `@mentions` bare, never write `GEMINI_API_KEY` to disk, and always preview returned prompts before executing.
- **Line-1-Only Trigger & Canonical Naming:** Keep `trigger:` on Line 1 of YAML frontmatter in workspace rules, and use "Cheat Sheet" for condensed study guides.

## Legacy Fallback

If the user explicitly requests `gemini.google.com` DOM automation, follow the Legacy Fallback in `skills/gemini-refine/SKILL.md` using `scripts/gemini_refine.py` and the `browser` subagent (`Model: "flash"`).
