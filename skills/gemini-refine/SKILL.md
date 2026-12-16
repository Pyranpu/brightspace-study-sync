---
name: gemini-refine
description: Package your latest output and rough feedback locally, refine prompts via Gemini web or Claude fallback, and route selective Deep Research plus full-text PDF verification.
argument_hint: "<comments or topic>"
disable_model_invocation: true
allowed_tools: Bash, Read, Write
---

# Gemini Prompt-Refinement Bridge (`/gemini-refine`)

Use this skill when the user invokes `/gemini-refine` or clicks **Send to Gemini** in **Study Sources** to refine rough feedback on Gemini web (`gemini.google.com`) without spending a paid Gemini API key or burning Antigravity planning budget.

> Plugin script path: use `~/.gemini/config/plugins/brightspace-study-sync/scripts/gemini_refine.py` on macOS/Linux or `"$HOME\.gemini\config\plugins\brightspace-study-sync\scripts\gemini_refine.py"` on Windows PowerShell.

## Guardrails

- **Zero Saved API Keys:** Prefer the user's authenticated Google session (`browser` subagent with `Model: "flash"`) or local `--claude-fallback --copy`. Never write `GEMINI_API_KEY` or credentials to disk; paid Deep Research API calls require `--confirm-paid-api` plus an in-memory environment variable only.
- **Selective 3-Tier Deep Research + Wikipedia Rule:** Route topic discovery via `course_sync.py deep-research`: `tier_0_skip` (direct Scopus/Omni/Zotero), `tier_1_consumer` (free Gemini web discovery prompt), or opt-in `tier_2_api` (`deep-research-preview-04-2026` with `--confirm-paid-api`). Quarantine all AI discovery reports inside `sources/03-Discovery-Reports/` (`is_discovery_quarantined=True`) and run `course_sync.py retrieve-plan` to verify references via CrossRef/OpenAlex and retrieve full-text PDFs (OpenAlex OA, Unpaywall, arXiv, Omni, Scopus, IEEE Xplore EZproxy, Dimensions.ai OA, or ILL; never shadow libraries).
- **Bare Triggers Only:** Slash commands (`/plan`, `/ponytail-review`, `/grill-me`) and `@` mentions (`@match-my-writing-style`) in the returned prompt must stay completely bare (never wrapped in backticks or quotes) so Antigravity links them immediately. Omit `/ponytail-review` if the optional Ponytail companion plugin is not installed.
- **Handoff Header & Skill Ping:** `gemini_refine.py package` starts every handoff packet with a short instruction asking Gemini to apply the `agy-prompt-refiner` skill and keep all returned triggers bare.
- **Quick Refine (No Folder Context):** When opened outside a course folder under `Brightspace-Courses` or the main `Brightspace Link to Antigravity` plugin repo, let the user run **Quick Refine (No Folder Context)** with optional pasted snippets instead of blocking them.
- **Strict Approval Gate (Never Auto-Run):** Always show the returned prompt to the user first and wait for their explicit approval (**Run refined prompt**, **Send another comment to Gemini**, or **Edit or cancel**). Never execute the returned prompt automatically.
- **Optional FxckMcp Direct Handoff:** If the optional FxckMcp local bridge is running on the active project or course folder (`127.0.0.1:9494`), Gemini Web can read and write staging handoff files directly (for example under `.sync_staging/`) without manual snippet pasting.

## Step 1: Package Context Locally

1. Collect:
   - The user's rough feedback comments.
   - The latest Antigravity output (or the specific file diff, section, or error snippet the user named).
   - Session mode: `"continue"` (reuse pinned `thread_url` when present) or `"new"` (start a fresh Gemini chat).
   - Requested bare triggers (if the user toggled or named any, such as `/plan`, `/ponytail-review`, `/grill-me`, `@match-my-writing-style`).
2. Run the local stdlib packager so Antigravity spends minimal tokens (omit `--workspace` or pass a temp workspace only for **Quick Refine (No Folder Context)**):
   ```bash
   python ~/.gemini/config/plugins/brightspace-study-sync/scripts/gemini_refine.py package \
     --workspace "<workspace_dir>" \
     --comments "<user_comments>" \
     --output-text "<trimmed_latest_output>" \
     --mode "<continue|new>" \
     --triggers "/plan,/ponytail-review,/grill-me,@match-my-writing-style"
   ```
   - Pass `--workspace-dir` (alias of `--workspace`) and `--mode reuse|fresh` (or `continue|new`) identically. On Claude Code, headless, ZDR, WSL, or browser-less sessions, pass `--claude-fallback --copy` so the student can paste the packet into Gemini web cleanly.
   *(Pass `--input-file "<path>"` instead of `--output-text` when refining a specific local file or diff.)*
3. Note `entry_id`, `handoff_path`, `handoff_packet`, and `thread_url` from the JSON output. If inside a course workspace (`course_config.json` exists), refresh Study Sources (`open_study_sources`) so the status pill shows **Waiting for Gemini**.

## Step 2: Send to Gemini Web (`browser` Subagent)

Invoke the `browser` subagent with `Model: "flash"` and pass the exact `handoff_packet` plus `target_url`:
- If `mode == "continue"` and `thread_url` is non-empty, open `thread_url`.
- Otherwise open `https://gemini.google.com/app`.

Instruct the `browser` subagent to follow these exact safeguards:

1. **Login / Session Expiry Handling:**
   - If `gemini.google.com` redirects to Google Sign-In (`accounts.google.com`), an account chooser, or a consent gate, stop immediately without guessing credentials and report `SIGN_IN_NEEDED`.
   - On `SIGN_IN_NEEDED`, update status locally (`gemini_refine.py set-status --workspace "<workspace_dir>" --status sign_in_needed --message "Sign in to Gemini web in the open browser tab"`), refresh Study Sources if in a course workspace, ask the user to sign in inside that open browser tab, and resume the **same** `browser` subagent via `send_message` once they confirm.
2. **Semantic / ARIA Input & Submit:**
   - Locate the prompt box via semantic/ARIA selectors first (`role="textbox"`, `contenteditable="true"`, or accessible prompt label).
   - Paste or enter the full `handoff_packet` cleanly without breaking newlines and click the Submit/Send control (or press Enter if Send is unavailable).
3. **Strict End-of-Streaming Detection (90s Cap):**
   - Wait until **both** conditions hold, up to 90 seconds max:
     - UI is idle: any Stop/Cancel generating button is gone, and Send/Copy controls are visible.
     - Stability check: the latest response text is identical across two consecutive reads spaced ~2-3 seconds apart.
4. **DOM Selector Drift Recovery:**
   - Extract only the newest model response using semantic/ARIA response containers or Gemini's native Copy response button.
   - If extraction returns empty or fails after **1 retry**, set status to `fallback_local` via `gemini_refine.py set-status --workspace "<workspace_dir>" --status fallback_local --message "Copy Gemini reply manually"`, show the user the saved `<handoff_path>` file, and ask them to copy Gemini's reply directly.
5. **Persist Response & Thread URL:**
   - Capture the active browser URL (`https://gemini.google.com/app/...` when available) and save the reply:
     ```bash
     python ~/.gemini/config/plugins/brightspace-study-sync/scripts/gemini_refine.py record-response \
       --workspace "<workspace_dir>" \
       --entry-id "<entry_id>" \
       --response-text "<extracted_reply>" \
       --thread-url "<current_page_url>"
     ```
   - `record-response` strips outer code fences, unwraps accidental quotes/backticks around slash commands or `@` mentions, logs the entry under `.brightspace-sync/gemini_refinements/`, and sets sidebar status to **Prompt Ready**.
   - If in a course workspace, call `open_study_sources` with `{"course_dir": "<workspace_dir>"}` so the **Study Sources** preview card updates live.

## Step 3: Preview and Approval Gate (Never Auto-Run)

Display the sanitized prompt cleanly to the user (keeping all `/commands` and `@mentions` bare) and **stop**. Never execute the returned prompt until the user chooses one of these three actions:

1. **Run refined prompt:** Execute the approved prompt immediately in the current Antigravity workflow (or when the user clicks **Approve & Run** in Study Sources).
2. **Send another comment to Gemini:** Take the user's follow-up note and run Steps 1-3 again in `continue` mode against the same pinned `thread_url`.
3. **Edit or cancel:** Let the user adjust the prompt text or discard it without spending Antigravity execution quota.
