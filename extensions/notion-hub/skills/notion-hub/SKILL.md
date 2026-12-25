---
name: notion-hub
description: Build and incrementally sync one visual Master Notion Semester Hub across all synced Brightspace courses using native Notion MCP styling, relational Courses/Modules/Deadlines databases, Swamp/Frog Pond or Clean Minimal themes, or an existing Notion Marketplace starter template.
argument_hint: "[--courses-root path]"
disable_model_invocation: true
allowed_tools: Bash, Read
---

# Notion Master Semester Hub

Use this skill when a student wants an at-a-glance Notion dashboard across all synced Brightspace courses (or a single course), including Course Gallery cards, unified Upcoming/Calendar/No Due Date/Completed deadline views, and per-course filtered pages.

> Plugin script path: use `~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py` on macOS/Linux or `"$HOME\.gemini\config\plugins\brightspace-study-sync\scripts\course_sync.py"` on Windows PowerShell.

## Guardrails

- **Opt-In Before Writing:** Confirm with the student before creating or modifying pages in their Notion workspace.
- **Strict Assessment & NotebookLM Boundaries:** Never download, open, or upload Brightspace quiz/exam pages. Only TOC-level assessment titles and due dates belong in Notion `Assessments & Deadlines`, and Notion pages or trackers must NEVER enter NotebookLM Sources.
- **Official Remote Notion MCP (`https://mcp.notion.com/mcp`):** Use the official remote Notion MCP server for optionally mirroring synced course folders and `DEADLINES.md` into Notion (`Courses`, `Modules & Readings`, and `Assessments & Deadlines`) without browser scraping:
  - `notion-create-pages` natively sets `cover`, `icon`, and `full_width: true`.
  - `notion-update-page` (`command: "update_properties"`) natively updates `cover`, `icon`, `full_width`, and `small_text`.
  - `notion-create-database` builds relational databases using SQL DDL (`CREATE TABLE` with `RELATION('ds', DUAL '...')`, `STATUS`, `SELECT`, `DATE`, `URL`, `NUMBER`).
  - `notion-create-view` creates native `gallery`, `calendar`, `board`, `table`, and per-course filtered inline linked views (`parent_page_id`, `FILTER "Course" = "<course_page_url>"`, `show_data_source_title: false`).
  - `notion-duplicate-page` clones an existing starter template already in the user's Notion workspace.
  - Reserve the `browser` subagent (`Model: "flash"` by default; follow the Honest Model-Escalation rule by reporting any model or quota error to the user before switching models) strictly for optional 1-time browsing of `notion.com/templates` if the user wants to pick a new Marketplace starter, or optional visual QA.

## Theme Presets & Optional Marketplace Starters

Choose based on user preference (default `swamp_frog` if the user asks for cozy green/frog/swamp vibes, or `clean_minimal`):

1. **`swamp_frog` (Built-In Swamp / Frog Pond Preset):**
   - Hub icon: `🐸` | `full_width: true`
   - Verified botanical cover: `https://i.pinimg.com/1200x/3b/1c/d3/3b1cd3cede863dc3e517a7425e9e599a.jpg`
   - Palette: sage-green (`green_bg` / `<span color="green">`) Quick Links left rail and header accents, warm `yellow_bg` / `brown_bg` callout for this week's focus, and nature course icons rotated across courses (`🐸`, `🌿`, `🪷`, `🍄`, `🐢`, `🪵`, `🌾`, `🦎`).
2. **`clean_minimal` (Built-In Academic Desk Preset):**
   - Hub icon: `📚` | `full_width: true`
   - Quiet neutral layout aligned with Notion's study-desk guidance (clear headings, zero clutter widgets, no invented grades or fake progress bars).
3. **`clone_template` (Bring Your Own Free Marketplace Starter):**
   - Check `notion-list-recent-pages` / `notion-search` for a template the student already duplicated into Notion. If none exists and they want one, point them to free Notion Marketplace starters such as *Simple Semester Dashboard* (Christine), *School Dashboard Forest Theme* (Taylor), or *Cottagecore Study Planner* (TranquilTemplates), clone with `notion-duplicate-page`, and wire the 3 relational databases into the cloned page.

## Step 1: Check Notion & Build Deterministic Sync Plan

1. Call `notion-get-self` to verify Notion MCP is connected.
2. Run `course_sync.py notion-plan` across all synced courses (or `--course-dir` for one course):
   ```bash
   python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py notion-plan \
     --courses-root "<courses_root>"
   ```
   Skip stub folders where `has_items` is `false` unless the user explicitly asks to include placeholder courses.

## Step 2: Create the Master Semester Hub (First Run Only)

If `profile_notion.notion_hub_page_id` is empty (and no existing hub is found via `notion-search`):

1. **Create the full-width Master Hub page** with `notion-create-pages` (`creation_mode: "draft"` if no parent page is named), passing `cover`, `icon`, `full_width: true`, and a compact 2-column top layout:
   - Left rail (`ratio="28"`): `q u i c k   l i n k s` (Brightspace portal, root Google Drive folder, NotebookLM) and a short `This Week` capture callout.
   - Right main column (`ratio="72"`): Semester summary and quick-start note.
2. **Create 3 relational inline databases** inside the hub (`is_inline: true`) via `notion-create-database`:
   - **Courses:** `CREATE TABLE ("Course" TITLE, "Code" RICH_TEXT, "Term" RICH_TEXT, "Status" STATUS('Active':green:in_progress, 'Completed':blue:complete, 'Archived':gray:to_do), "Brightspace" URL, "Drive" URL, "NotebookLM" URL, "Topics" NUMBER)`
   - **Assessments & Deadlines:** `CREATE TABLE ("Item" TITLE, "Course" RELATION('<courses_ds_url>', DUAL 'Deadlines'), "Type" SELECT('Quiz':blue, 'Exam':red, 'Final Assessment':red, 'Assignment':purple), "Status" STATUS('Not Started':gray:to_do, 'In Progress':yellow:in_progress, 'Completed':green:complete), "Due Date" DATE, "Module" RICH_TEXT)`
   - **Modules & Readings:** `CREATE TABLE ("Module" TITLE, "Course" RELATION('<courses_ds_url>', DUAL 'Modules'), "Status" STATUS('Not Started':gray:to_do, 'In Progress':yellow:in_progress, 'Done':green:complete), "Files" NUMBER, "Local Path" RICH_TEXT)`
3. **Create native views** via `notion-create-view` (read `notion://docs/view-dsl-spec` via `notion-fetch` if any DSL directive needs verification):
   - On `Courses`: `Courses Gallery` (`type: "gallery"`, `CARD SIZE small; WRAP PROPERTIES true; SHOW "Course", "Code", "Topics", "Brightspace", "NotebookLM"`).
   - On `Assessments & Deadlines`:
     - `Upcoming` (`type: "table"`, `FILTER "Status" != "Completed"; SORT BY "Due Date" ASC`)
     - `Calendar` (`type: "calendar"`, `CALENDAR BY "Due Date"`)
     - `No Due Date` (`type: "table"`, `FILTER "Status" != "Completed"` with `Due Date` empty so self-paced undated quizzes stay visible)
     - `Completed` (`type: "table"`, `FILTER "Status" = "Completed"`)
   - On `Modules & Readings`: `By Course` (`type: "board"` or `"table"`, `GROUP BY "Course"`).
4. **Save the Hub and Data Source IDs** outside any course repo via `profile-init`:
   ```bash
   python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py profile-init \
     --notion-enabled \
     --notion-hub-id "<hub_page_id>" \
     --notion-hub-url "<hub_url>" \
     --notion-courses-ds-id "<courses_ds_id>" \
     --notion-modules-ds-id "<modules_ds_id>" \
     --notion-deadlines-ds-id "<deadlines_ds_id>" \
     --notion-theme "<swamp_frog|clean_minimal|clone_template>" \
     --notion-term "<Term>"
   ```

## Step 3: Upsert Courses, Modules & Assessments Incrementally

1. **Courses:** For any course in `notion-plan.courses` missing `course_page_id`:
   - Create its page inside `Courses` (`parent: { data_source_id: "<courses_ds_id>", type: "data_source_id" }`) with its theme `icon`, `full_width: true`, Brightspace/Drive/NotebookLM URLs, and a concise course header body.
   - Embed **filtered inline linked views** directly inside the course page via `notion-create-view` (`parent_page_id: "<course_page_id>"`, `show_data_source_title: false`) for both `Assessments & Deadlines` (`FILTER "Course" = "<course_page_url>"`) and `Modules & Readings` (`FILTER "Course" = "<course_page_url>"`), so clicking any course card opens its dedicated course dashboard.
2. **Modules & Assessments:** Batch-create only pending items (`needs_sync == true`) in `Modules & Readings` and `Assessments & Deadlines`, passing `"Course": ["<course_page_url>"]` so every row links back cleanly.
3. **Record Sync State (Zero Duplicates on Re-Sync):** For each synced course, persist `course_page_id`, `course_page_url`, and item page IDs (`--batch-json`):
   ```bash
   python ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py mark-synced \
     --course-dir "<course_dir>" \
     --target notion \
     --course-page-id "<course_page_id>" \
     --course-page-url "<course_page_url>" \
     --batch-json "<batch_updates.json>"
   ```

## Step 4: Deliver the Hub

Share the Master Semester Hub URL, summarize how many courses, modules, and assessments were synced (noting any undated quizzes kept in `No Due Date`), and confirm that NotebookLM Sources remain strictly untouched.

## What to do next

Re-run `/notion-hub` anytime after a new weekly `/brightspace-sync` to update deadlines with zero duplicate rows. Offer these copy-ready commands to paste as the first line of a new chat message:
- **Pull new weekly Brightspace items first:** Paste `/brightspace-sync`.
- **Push primary slides to Drive & NotebookLM:** Paste `/course-cloud-sync`.
- **Generate flashcards/quizzes on NotebookLM's quota:** Paste `/notebook-studio flashcards`.
- **Explore all plugin features:** Paste `/features`.
