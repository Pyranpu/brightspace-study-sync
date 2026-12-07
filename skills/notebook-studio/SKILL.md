---
name: notebook-studio
description: Trigger NotebookLM Studio generators (flashcards, quiz, mind map, audio/video overview, presentation, report, infographic, data table) with optional fields using NotebookLM's separate compute quota pool, and coach low-budget students across NotebookLM, Gemini Web, and Antigravity.
argument-hint: "<flashcards|quiz|mind_map|report> [focus]"
disable-model-invocation: true
allowed-tools: Bash, Read
---

# NotebookLM Studio & 3-Pool Quota Router

Use this skill when generating flashcards, quizzes, mind maps, or multimedia study outputs from a locked course notebook (`sync.notebooklm.notebook_url`) while preserving your Antigravity quota.

## Guardrails

- **Style-First Prerequisite:** Before generating any study set, note, slide, figure, report, or Excel sheet, check whether the student has a custom Style Card (`<course_dir>/style-guides/*.md` or personal style plugin). If none exists yet, prompt the student to share a past assignment, rubric, or sample report via `/build-course-style` so outputs match their preferences first, or confirm using `skills/build-course-style/references/default-starter-style.md` (backed by the 5-area Anti-AI Reference Pack).
- **NotebookLM-First Flashcards:** Prefer `generate_study_aid` (`kind: "flashcards"`) here over local Anki generation unless NotebookLM sync is failing, the student is on Claude, or they specifically request an Anki CSV.

## Step 1: Check & Cache Live NotebookLM Quota

1. Run `notebooklm` MCP `get_usage` (RPC-backed, fast).
2. Persist the percentages into the Study Sources header strip:
   ```bash
   python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py record-nlm-usage \
     --course-dir "<course_dir>" \
     --five-hour <five_hour_used_pct> \
     --weekly <weekly_used_pct> \
     --resets-at "<resets_at>" \
     --all-courses
   ```
3. **3-Pool Quota Router (low-budget rule):**
   - If NotebookLM `five_hour` or `weekly` usage is `< 80%`, generate flashcards, quizzes, mind maps, audio, video, slides, reports, infographics, and data tables on the **NotebookLM API Pool**.
   - If NotebookLM quota is `>= 80%` (`is_exhausted: true`), switch to **Antigravity Local** (`study-sets` skill against `COURSE_INDEX.md` + `notes/summaries/`) or **Gemini Web** for general ideation until NotebookLM resets.
   - Align quota checks with the Antigravity sidebar **Usage Monitor** icon. Remind users to watch weekly Antigravity quota and context fill, and suggest starting a new chat or running `/compact` when context gets high.

## Step 2: Route to the Right Generator (All Optional Fields)

Apply formatting rules from `<course_dir>/style-guides/*.md` (when present) or `skills/build-course-style/references/default-starter-style.md` inside `focus` and `custom_instructions` for Studio flashcards, slides, reports, and data tables.

- **RPC Fast Study Aids (`generate_study_aid`):**
  - `kind`: `"flashcards"` or `"quiz"`
  - Optional: `focus` (e.g. `"Midterm chapters 1-4"`), `language` (default `"English"`)
- **RPC Mind Map (`generate_mind_map`):**
  - Optional: `title`, `focus`, `language`
- **Studio Content (`content_generate`):**
  - `content_type`: `"audio_overview"`, `"video"`, `"presentation"`, `"report"`, `"infographic"`, `"data_table"`
  - Optional: `custom_instructions` (audience, depth, exam scope, style rules), `language` (81 supported languages), `video_style` (`"classroom"`, `"documentary"`, `"animated"`, `"corporate"`, `"cinematic"`, `"minimalist"` when `content_type == "video"`)

## Step 3: Export Safely Out of Primary Sources

- When downloading outputs with `content_download` (`audio_overview` -> MP3, `video` -> video, `infographic` -> image) or saving `report`/`flashcards` JSON/Markdown, write ONLY inside `<course_dir>/notes/study-sets/`.
- Never add generated artifacts back into `sources/` or `pages/` (keeps NotebookLM citations strictly anchored to original professor files).
