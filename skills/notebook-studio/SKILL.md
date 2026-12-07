---
name: notebook-studio
description: Trigger NotebookLM Studio generators (flashcards, quiz, mind map, audio/video overview, presentation, report, infographic, data table) with optional fields using NotebookLM's separate compute quota pool, and coach low-budget students across NotebookLM, Gemini Web, and Antigravity.
---

# NotebookLM Studio & 3-Pool Quota Optimizer

Use this skill when generating study aids or multimedia outputs from a locked course notebook (`sync.notebooklm.notebook_url`) while preserving your Antigravity quota.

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

Apply formatting rules from `skills/build-course-style/references/default-starter-style.md` inside `focus` and `custom_instructions` for Studio flashcards and study outputs unless custom local course style files override them.

- **RPC Fast Study Aids (`generate_study_aid`):**
  - `kind`: `"flashcards"` or `"quiz"`
  - Optional: `focus` (e.g. `"Midterm chapters 1-4"`), `language` (default `"English"`)
- **RPC Mind Map (`generate_mind_map`):**
  - Optional: `title`, `focus`, `language`
- **Studio Content (`content_generate`):**
  - `content_type`: `"audio_overview"`, `"video"`, `"presentation"`, `"report"`, `"infographic"`, `"data_table"`
  - Optional: `custom_instructions` (audience, depth, exam scope), `language` (81 supported languages), `video_style` (`"classroom"`, `"documentary"`, `"animated"`, `"corporate"`, `"cinematic"`, `"minimalist"` when `content_type == "video"`)

## Step 3: Export Safely Out of Primary Sources

- When downloading outputs with `content_download` (`audio_overview` -> MP3, `video` -> video, `infographic` -> image) or saving `report`/`flashcards` JSON/Markdown, write ONLY inside `<course_dir>/notes/study-sets/`.
- Never add generated artifacts back into `sources/` or `pages/` (keeps NotebookLM citations strictly anchored to original professor files).
