---
name: gemini-sync
description: Build an on-demand Antigravity-to-Gemini Web handoff packet using scripts/gemini_refine.py, sync thread state, and preview returned prompts behind an explicit approval gate.
argument_hint: "<comments or topic>"
disable_model_invocation: true
allowed_tools: Bash, Read, Write
---

# Gemini Web Handoff Sync (`/gemini-sync`)

Use this skill as an on-demand handoff packet builder to bridge Antigravity and Gemini Web (`gemini.google.com`) cleanly via `scripts/gemini_refine.py` without spending a paid Gemini API key or Antigravity planning budget.

> Plugin script path: use `~/.gemini/config/plugins/brightspace-study-sync/scripts/gemini_refine.py` on macOS/Linux or `"$HOME\.gemini\config\plugins\brightspace-study-sync\scripts\gemini_refine.py"` on Windows PowerShell.

## Guardrails

- **Zero Saved API Keys:** Prefer the user's authenticated Google session (`browser` subagent with `Model: "flash"`) or local `--claude-fallback --copy` for manual paste. Never write `GEMINI_API_KEY` or credentials to disk.
- **Honest Model-Escalation Rule:** Launch the `browser` subagent with `Model: "flash"` by default. If it fails due to quota exhaustion, model unavailability, or an error, report the exact error to the user and ask what to do before switching or escalating models; never change models silently.
- **Bare Triggers Only:** Keep slash commands (`/plan`, `/ponytail-review`, `/grill-me`) and `@` mentions (`@match-my-writing-style`) completely bare (never wrapped in backticks or quotes) in handoff packets and returned prompts so Antigravity links them immediately. Omit `/ponytail-review` if the optional Ponytail companion plugin is not installed.
- **Strict Approval Gate (Never Auto-Run):** Always show the returned prompt to the user first and wait for explicit approval (**Run refined prompt**, **Send another comment to Gemini**, or **Edit or cancel**). Never execute a returned prompt automatically.
- **Optional FxckMcp Direct Handoff:** If the optional FxckMcp local bridge is running on the active project or course folder (`127.0.0.1:9494`), Gemini Web can read and write staging handoff files directly (for example under `.sync_staging/`) without manual snippet pasting.
- **Line-1-Only Trigger & Canonical Naming:** When authoring or updating workspace rule files, keep `trigger:` on Line 1 of the YAML frontmatter. Always use the canonical term "Cheat Sheet" for condensed study guides.

## Step 1: Inspect State & Build Handoff Packet

1. Optionally check existing thread state and recent handoffs:
   ```bash
   python ~/.gemini/config/plugins/brightspace-study-sync/scripts/gemini_refine.py state \
     --workspace "<workspace_dir>" \
     --limit 5
   ```
2. Collect the user's feedback comments, the latest Antigravity output (or `--input-file "<path>"`), session mode (`"continue"` to reuse `thread_url`, or `"new"` for a fresh chat), and any requested bare triggers.
3. Run `package` to build and log the handoff packet locally:
   ```bash
   python ~/.gemini/config/plugins/brightspace-study-sync/scripts/gemini_refine.py package \
     --workspace "<workspace_dir>" \
     --comments "<user_comments>" \
     --output-text "<trimmed_latest_output>" \
     --mode "<continue|new>" \
     --triggers "/plan,/ponytail-review,/grill-me,@match-my-writing-style"
   ```
   - `--workspace-dir` (alias of `--workspace`) and `--mode reuse|fresh` (aliases of `continue|new`) are also supported.
   - On headless, ZDR, WSL, or browser-less sessions, pass `--claude-fallback --copy` so the user can paste the packet into Gemini Web manually.
   - Note `entry_id`, `handoff_path`, `handoff_packet`, and `thread_url` from the JSON output. If inside a course workspace (`course_config.json` exists), refresh Study Sources (`open_study_sources`) so the status shows **Waiting for Gemini**.

## Step 2: Bridge to Gemini Web (`browser` Subagent)

Invoke the `browser` subagent with `Model: "flash"` and pass the exact `handoff_packet` plus `target_url` (`thread_url` if `mode == "continue"` and non-empty, otherwise `https://gemini.google.com/app`):

1. **Login / Session Expiry Handling:**
   - If `gemini.google.com` redirects to Google Sign-In (`accounts.google.com`), an account chooser, or a consent gate, stop without guessing credentials and report `SIGN_IN_NEEDED`.
   - Run `set-status` locally, ask the user to sign in inside the open tab, and resume the same `browser` subagent via `send_message` once they confirm:
     ```bash
     python ~/.gemini/config/plugins/brightspace-study-sync/scripts/gemini_refine.py set-status \
       --workspace "<workspace_dir>" \
       --status sign_in_needed \
       --message "Sign in to Gemini web in the open browser tab"
     ```
2. **Submit & Wait for Completion (90s Cap):**
   - Locate the prompt input via semantic/ARIA selectors (`role="textbox"` or `contenteditable="true"`), enter the full `handoff_packet` preserving newlines, and submit.
   - Wait up to 90 seconds until any Stop/Cancel button disappears, Send/Copy controls are visible, and the latest response text is identical across two consecutive reads spaced ~2-3 seconds apart.
3. **Fallback & Persist Response:**
   - If extraction fails after 1 retry, set status to `fallback_local`, share `<handoff_path>`, and ask the user to copy Gemini's reply manually:
     ```bash
     python ~/.gemini/config/plugins/brightspace-study-sync/scripts/gemini_refine.py set-status \
       --workspace "<workspace_dir>" \
       --status fallback_local \
       --message "Copy Gemini reply manually"
     ```
   - On success, capture the active page URL and save the reply with `record-response` (which strips outer code fences and unwraps accidental quotes/backticks around bare triggers):
     ```bash
     python ~/.gemini/config/plugins/brightspace-study-sync/scripts/gemini_refine.py record-response \
       --workspace "<workspace_dir>" \
       --entry-id "<entry_id>" \
       --response-text "<extracted_reply>" \
       --thread-url "<current_page_url>"
     ```
   - If inside a course workspace, call `open_study_sources` with `{"course_dir": "<workspace_dir>"}` to refresh the preview card.

## Step 3: Preview and Approval Gate (Never Auto-Run)

Display the sanitized prompt cleanly to the user (keeping all `/commands` and `@mentions` bare) and **stop**. Never execute the returned prompt until the user explicitly chooses:

1. **Run refined prompt:** Execute the approved prompt in the current Antigravity workflow.
2. **Send another comment to Gemini:** Repeat Steps 1-3 in `continue` mode against the same pinned `thread_url`.
3. **Edit or cancel:** Adjust or discard the prompt without spending Antigravity execution quota.
