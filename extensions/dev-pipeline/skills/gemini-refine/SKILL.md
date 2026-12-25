---
name: gemini-refine
description: Package iteration context via pipeline_sync.py, sync via Doc-native LIVE_INBOX or .sync_staging/ files, and route selective Deep Research plus full-text PDF verification.
argument_hint: "<comments or topic>"
disable_model_invocation: true
allowed_tools: Bash, Read, Write
---

# Gemini Handoff & Prompt Refinement (`/gemini-refine`)

## Plain-English Quick Start (AGY -> Gemini Web -> Back to AGY + FxckMcp)

Hit your Antigravity (AGY) usage limit mid-exam week? Keep studying without losing progress:
1. **Save your place in AGY:** Run `/gemini-refine` with a quick note about what you were working on. It bundles your latest context into `.sync_staging/handoff.md`.
2. **Keep working in Gemini Web (with FxckMcp):** Open Gemini Web and paste `.sync_staging/handoff.md` (or ask Gemini to read it). If you enabled **FxckMcp** (optional local bridge), Gemini Web can read and edit your **exact same local study files** just like AGY while your AGY usage quota resets.
3. **Come back to AGY when quota resets:** Save Gemini Web's reply into `.sync_staging/response.md` (or let FxckMcp save it), run `/gemini-refine` again, review the preview, and choose **Run refined prompt**.

> **Which command do I pick?** Use **`/gemini-refine`** for student study handoffs to Gemini Web. (`gemini-sync` is an alias; **`/pipeline-sync`** is only for advanced Doc/Sheet project tracker syncing.)

---

## Advanced / Dev Pipeline

Use this skill when the user invokes `/gemini-refine` to run a `handoff -> result -> iterate` cycle with Gemini Web without spending a paid Gemini API key or burning Antigravity planning budget.

> Plugin script path: use `~/.gemini/config/plugins/brightspace-study-sync/scripts/pipeline_sync.py` (and `gemini_refine.py` for legacy browser mode) on macOS/Linux or `"$HOME\.gemini\config\plugins\brightspace-study-sync\scripts\pipeline_sync.py"` on Windows PowerShell.

## Guardrails

- **Split by Altitude:** Keep micro-iterations (code edits, diffs, prompt tweaks) inside Antigravity (`/plan`, `/grill-me`, `/ponytail-review`). Use Gemini Web for macro-iterations (architecture, `Spec Rev` updates, free Deep Research).
- **Zero Saved API Keys:** Never write `GEMINI_API_KEY` or credentials to disk; paid Deep Research API calls require `--confirm-paid-api` plus an in-memory environment variable only.
- **Selective 3-Tier Deep Research + Wikipedia Rule:** Route topic discovery via `course_sync.py deep-research`: `tier_0_skip` (direct Scopus/Omni/Zotero), `tier_1_consumer` (free Gemini web discovery prompt), or opt-in `tier_2_api` (`deep-research-preview-04-2026` with `--confirm-paid-api`). Quarantine all AI discovery reports inside `sources/03-Discovery-Reports/` (`is_discovery_quarantined=True`) and run `course_sync.py retrieve-plan` to verify references via CrossRef/OpenAlex and retrieve full-text PDFs (OpenAlex OA, Unpaywall, arXiv, Omni, Scopus, IEEE Xplore EZproxy, Dimensions.ai OA, or ILL).
- **Bare Triggers Only:** Slash commands (`/plan`, `/ponytail-review`, `/grill-me`) and `@` mentions (`@match-my-writing-style`) in handoffs and returned prompts must stay completely bare (never wrapped in backticks or quotes) so Antigravity links them immediately.
- **Strict Approval Gate (Never Auto-Run):** Always show the returned prompt to the user first and wait for their explicit approval (**Run refined prompt**, **Send another comment to Gemini**, or **Edit or cancel**). Never execute the returned prompt automatically.

## Primary Path: Doc-Native + Local Staging Loop

1. **Package Handoff Locally (`pipeline_sync.py iterate`):**
   Run `iterate` to auto-bundle `git diff --stat`, recent check output, current `Spec Rev`, and your comments into `.sync_staging/handoff.md` and `.sync_staging/drive_sync_payload.md` (and log to `.sync_staging/session_ledger.md`):
   ```bash
   python -X utf8 ~/.gemini/config/plugins/brightspace-study-sync/scripts/pipeline_sync.py iterate \
     --workspace "<workspace_dir>" \
     --comments "<user_comments>" \
     --triggers "/plan,/ponytail-review"
   ```
   - If the workspace has a bound Dev Pipeline Doc (`dev_pipeline_doc_id`), push the summary to `LIVE_INBOX` via `gws-docs` (`update_doc`) so Gemini Web sees it directly with the Doc attached.
   - Otherwise (or for fast local loops with FxckMcp at `127.0.0.1:9494`), use `.sync_staging/handoff.md` directly.

2. **Collect Result (`pull` or `read-response`):**
   - **Doc-Native:** When Gemini Web updates `PART A` or `Spec Rev` in the bound Doc, run:
     ```bash
     python -X utf8 ~/.gemini/config/plugins/brightspace-study-sync/scripts/pipeline_sync.py pull --workspace "<workspace_dir>" --write-payload-on-error
     ```
   - **Local Staging:** When Gemini Web (or FxckMcp / paste) writes `.sync_staging/response.md`, run:
     ```bash
     python -X utf8 ~/.gemini/config/plugins/brightspace-study-sync/scripts/pipeline_sync.py read-response --workspace "<workspace_dir>"
     ```
     `read-response` strips outer code fences, unwraps accidental quotes/backticks around bare triggers, removes em/en dashes, and logs the iteration.

3. **Preview and Approval Gate (Never Auto-Run):**
   Display the sanitized prompt or `Spec Rev` delta cleanly to the user (keeping all `/commands` and `@mentions` bare) and **stop**. Wait for the user to choose:
   1. **Run refined prompt**
   2. **Send another comment to Gemini** (repeat Steps 1-3)
   3. **Edit or cancel**

## Legacy Fallback: Browser Subagent (`gemini.google.com`)

Use `scripts/gemini_refine.py` + the `browser` subagent (`Model: "flash"`) **only** when the user explicitly asks for automated `gemini.google.com` DOM submission or Study Sources UI card state:
1. Run `gemini_refine.py package --workspace "<workspace_dir>" --comments "<user_comments>" --output-text "<trimmed_latest_output>" --mode "<continue|new>"` (or `--claude-fallback --copy` for manual paste).
2. Send `handoff_packet` via `browser` subagent (`Model: "flash"`), handling `SIGN_IN_NEEDED` and 90s streaming completion.
3. Persist via `gemini_refine.py record-response` and preview behind the same strict approval gate.

## What to do next

Tell the student clearly where their handoff file sits (`.sync_staging/handoff.md`) and offer these copy-ready next steps (paste as the first line of a new chat message):
- **Continue in Gemini Web while AGY resets:** Open Gemini Web, paste `.sync_staging/handoff.md` (or let **FxckMcp** read/edit your local study folder directly).
- **Save quota with NotebookLM too:** Use your linked notebook directly or paste `/notebook-studio flashcards` once quota refreshes.
- **Return to AGY after Gemini Web replies:** Save the reply to `.sync_staging/response.md` and paste `/gemini-refine` to preview and approve it.
- **See all quota-stretching options:** Paste `/features quota`.
