# Brightspace Study Sync User Guide

**Make a student plan actually fit a student's needs.**

This guide explains all 9 shipped modules in Brightspace Study Sync, how to pick a workspace mode without hitting Drive or browser limits, how to practice with Google Drive's Ask Gemini loop, how to run the daily Send-to-Antigravity workflow, how to protect your Google AI quota and academic integrity, and how to set up optional power-user upgrades.

## Quick Map: Pick What You Need

| What You Want to Do | Where to Go |
| :--- | :--- |
| Get a quick tour of every feature & command | Paste `/features` as the first line of a new chat message |
| Compare the 3 workspace modes | [Choose Your Workspace Mode](#choose-your-workspace-mode) |
| Import and organize a new Brightspace course | [1. Course Import and Screening](#1-course-import-and-screening) / [How to Install a New Course Correctly](#2-how-to-install-a-new-course-correctly) |
| Keep primary sources separate from AI summaries | [2. Course-Tile Sources Library](#2-course-tile-sources-library) |
| Set up NotebookLM rules and Studio presets | [3. NotebookLM Custom Summary and Studio Presets](#3-notebooklm-custom-summary-and-studio-presets) |
| Build Anki flashcards and image occlusion cards | [4. Anki Flashcards and Image Occlusion](#4-anki-flashcards-and-image-occlusion) |
| Build page-indexed exam Cheat Sheets & Excel walkthroughs | [5. Cheat Sheets and Interactive Excel Walkthroughs](#5-cheat-sheets-and-interactive-excel-walkthroughs) |
| Extract slide figures and compile verified Word/OMML study guides | [6. Local Slide Figure Extraction and Compile-and-Verify Drop-Zone](#6-local-slide-figure-extraction-and-compile-and-verify-drop-zone) |
| Match your writing voice, slides, and Gnuplot figures | [7. Writing Voice, Anti-AI Slides, and Gnuplot Style Matching](#7-writing-voice-anti-ai-slides-and-gnuplot-style-matching) |
| Search verified papers and sync live Zotero citations | [8. Literature Paper Finder and Live Zotero](#8-literature-paper-finder-and-live-zotero) |
| Use the optional Notion Hub and Auto AI Disclosure Log | [9. Optional Notion Master Semester Hub and Auto AI Disclosure Log](#9-optional-notion-master-semester-hub-and-auto-ai-disclosure-log) |
| Practice with Google Drive's Ask Gemini loop | [3. Google Drive "Ask Gemini" Cheat-Learn Practice and Refinement Tutorial](#3-google-drive-ask-gemini-cheat-learn-practice-and-refinement-tutorial) |
| Run the daily Gemini Web to Antigravity loop | [4. Daily "Send to Antigravity" Workflow](#4-daily-send-to-antigravity-workflow) |
| Protect your Google AI quotas, privacy, and uOttawa compliance | [5. Student Plan Quota & Privacy Survival Box](#5-student-plan-quota--privacy-survival-box) |
| Set up optional 24/7 FxckMcp or Two-Way Drive/Sheets Sync | [6. Optional Power-User Upgrades](#6-optional-power-user-upgrades) |

---

## Choose Your Workspace Mode

Start with **Path 1: Browser-First Standalone** (`127.0.0.1:9495` + free Gemini Web + NotebookLM, optional FxckMcp) if you do not use Antigravity or a paid Student Plan, or **Path 2: Extended Free-Tier Setup** if you run Antigravity/Claude Code alongside Gemini Web.

| Workspace Mode | Best For | Speed & Friction | Quota & Limits |
| :--- | :--- | :--- | :--- |
| **Local + Online (Hybrid)** *(Recommended)* | First-time setup, bulk Brightspace ZIP sorting, Drive/NotebookLM sync, and optional 24/7 FxckMcp Dual-Access Gemini Web | Automated in seconds; zero confirmation clicks for local reads with optional FxckMcp (50 MB body limit, ~91% gzip) | Uses Antigravity for setup/heavy builds; **zero Antigravity quota** for daily reading/drafting via optional [FxckMcp Bridge](FXCKMCP_BRIDGE.md) |
| **Local Only (Private PC)** | Offline study, local course folders (`sources/`, `pages/`), Anki decks, Zotero citations, and local slide figure extraction | Automated in seconds; everything stays strictly on your PC | Zero cloud uploads; no Google Drive or NotebookLM required |
| **Online Only (Browser & Drive)** | Chromebooks or locked-down lab PCs without local scripts | ~200 confirmation clicks (~13 min) on full-course Drive organization | **10 MB** per-file Drive download limit (always unzip locally first) |

---

## 1. All 9 Shipped Modules: When, Why, and How

### 1. Course Import and Screening
- **When to use:** At the start of a semester, after a professor posts new modules, or right after downloading a Brightspace Table of Contents (TOC) ZIP.
- **Why it exists:** Raw Brightspace downloads arrive with nested folders, duplicate filenames, and assessment links mixed into lecture slides. The sync pipeline screens every item, skips graded assessments and LTI links (`excluded_assessment`), and organizes primary files into a predictable course directory.
- **How it works:** Point Brightspace Study Sync (`/brightspace-sync`) at your downloaded Brightspace Table of Contents `.zip` files (`--from-dir` fallback works without `toc.json` for bulk term setup) or `toc.json` to screen out graded assessments and sort files into `sources/` and `pages/`. Smart inside-file title extraction reads real slide and chapter headings from Page 1 and Page 2 (replacing vague filenames), and `Table of Contents.html` link order groups chalkboards, workboards, worked examples, code, and model files right under their parent lecture (for example, `L03-1_Chalkboard-2026-09-23.pdf`), alongside `CH##` / `CH##-1` chapter anchors with PDF bookmark outlines in `COURSE_INDEX.md`. If you use the optional Chrome Brightspace Bridge extension, pair it via **Study Panel -> Settings -> Copy Pair Code** directly in Settings; its popup includes a clickable **Open Study Panel** link that follows your custom port. On first setup, `/brightspace-sync` offers a 3-way choice: bulk term setup in Antigravity (followed by an opt-in Brightspace link auto-sync prompt), FxckMcp + Gemini Web quota handoff, or direct browser sync. Staging artifacts, pending sync plans, and handoff payloads live in `.sync_staging/`.

<details>
<summary>Under the hood (optional CLI commands)</summary>

```bash
python scripts/course_sync.py screen-toc --course-dir "<COURSE_DIR>" --toc "<TOC_JSON>"
python scripts/course_sync.py ingest --course-dir "<COURSE_DIR>" --from-dir "<UNZIPPED_TOC_DIR>"
```

</details>

### 2. Course-Tile Sources Library
- **When to use:** Before generating study guides, practice drills, or literature drafts.
- **Why it exists:** Keeping primary lecture files separate from AI summaries prevents unverified claims from leaking into exam prep or assignments.
- **How it works:**
  - `sources/` holds primary course PDFs, slide decks, and downloaded readings. `sources/03-Discovery-Reports/` is quarantined for topic discovery only and is never treated as a primary citation source.
  - `pages/` holds extracted Brightspace HTML content pages.
  - Graded quizzes, exams, surveys, Gradescope, Crowdmark, Mobius, WeBWorK, and `/lti/` links are always skipped as `excluded_assessment`.
  - **Source Rules (Strictness Level):**
    - **Level 1 (Flexible):** Allows course files plus general background explanations for concept review.
    - **Level 2 (Research):** Enforces rubric quotas and requires verified full-text PDFs before drafting deliverables.
    - **Level 3 (Locked):** Restricts answers strictly to active, checked primary sources and halts with a Missing Full-Text banner if required sources are absent.

| Course Library & Folder Organization | Local vs. Drive Source Directory |
| :---: | :---: |
| ![Course Library](../assets/screenshots/01-course-library.png) | ![Source Directory](../assets/screenshots/03-source-directory.png) |

<details>
<summary>Under the hood (optional CLI commands)</summary>

```bash
python scripts/course_sync.py strictness --course-dir "<COURSE_DIR>" --set level_2_research
```

</details>

### 3. NotebookLM Custom Summary and Studio Presets
- **When to use:** Whenever you create or update a NotebookLM notebook for a course.
- **Why it exists:** NotebookLM's **Configure Chat > Custom** prompt accepts up to 10,000 characters, and Brightspace Study Sync caps generated instructions at `<= 9,500` characters. Putting course rules, strictness level, style cards, and study priorities into Configure Chat keeps your **Sources** panel clean so internal notes never appear as fake citation chips.
- **How it works:**
  - **2-way NotebookLM creation:** Create your notebook automatically via MCP when running `/setupfull course` or `/course-cloud-sync`, or create one manually in your browser (`notebooklm.google.com` -> **+ New notebook**), copy its URL, and paste it into **Study Panel -> Settings -> NotebookLM URL -> Save**. First-time courses also show a dismissible NotebookLM setup banner inside the Study Panel alongside collapsible **What is this Study Panel?** help and **Launch 6-Step Tour**.
  - Generate and copy your course instructions block directly from the Study Panel (**Copy Context Packet** when handing off context) or Antigravity.
  - Paste the output into NotebookLM **Configure Chat > Custom** and clear stale chat history whenever source checkboxes change.
  - Use **Queue Studio** in the Study Panel to check your active source mix bar, toggle between **NotebookLM Studio** and **Gemini Web / Local**, preview the exact prompt before queuing, and resize or collapse workspace sections using the **Workspace Layout Bar** (`Compact` / `Cozy` / `Grid`).

![Queue Studio in NotebookLM Mode](../assets/screenshots/04-queue-studio-notebooklm.png)

| 9 Output Formats | 14 Supported Languages |
| :---: | :---: |
| ![Studio Output Formats](../assets/screenshots/06-studio-formats.png) | ![Studio Languages](../assets/screenshots/07-studio-languages.png) |

**Source-Finding & Citation Matching in NotebookLM:** Because only primary course files enter **Sources**, every NotebookLM answer links back to the exact highlighted paragraph in your Brightspace page or lecture slide. Check out the **[Live Demo Notebook](../README.md#try-it-first-no-install-needed)** to explore finished Studio outputs (Flashcards, Mind Maps, Infographics, and Reports).

| Synced Primary Course Hub | Hover Citation & Jump to Highlighted Source |
| :---: | :---: |
| ![NotebookLM Course Hub](../assets/screenshots/11-notebooklm-hub.png) | ![NotebookLM Source Match](../assets/screenshots/13-notebooklm-source-match.png) |

<details>
<summary>More NotebookLM citation-matching views</summary>

| Citation Hover Excerpt | Section-Level Highlighting |
| :---: | :---: |
| ![Citation Hover](../assets/screenshots/12-notebooklm-citation-hover.png) | ![Values Highlight Match](../assets/screenshots/14-notebooklm-values-match.png) |

</details>

<details>
<summary>Under the hood (optional CLI commands)</summary>

```bash
python scripts/course_sync.py instructions --course-dir "<COURSE_DIR>" build --copy
python scripts/course_sync.py instructions --course-dir "<COURSE_DIR>" build --summary --copy
```

</details>

### 4. Anki Flashcards and Image Occlusion
- **When to use:** For memorization-heavy courses (anatomy, medicine, terminology, standard classifications) and diagram-heavy engineering courses (phase diagrams, free-body diagrams, soil profiles, circuit schematics).
- **Why it exists:** Manual card entry is slow and prone to formatting mistakes. The Anki helper validates cards before they enter your deck and pushes both text cards and occluded diagram cards directly into desktop Anki via AnkiConnect.
- **How it works:**
  - **Export:** Convert a JSON card list to an Anki-ready TSV file.
  - **Lint:** Check a TSV file for formatting or delimiter errors before importing.
  - **Push:** Send validated cards directly to AnkiConnect.
  - **Occlude:** Create Image Occlusion cards from an engineering or medical diagram with bounding boxes.

<details>
<summary>Under the hood (optional CLI commands)</summary>

```bash
python scripts/anki_sync.py export -i cards.json --deck "CourseName"
python scripts/anki_sync.py lint -i cards.tsv
python scripts/anki_sync.py push -i cards.json --deck "CourseName"
python scripts/anki_sync.py occlude -i diagram.png --boxes boxes.json --deck "CourseName"
```

</details>

### 5. Cheat Sheets and Interactive Excel Walkthroughs
- **When to use:** During midterm and final exam preparation, and when building engineering calculation spreadsheets.
- **Why it exists:** Most student cheat sheets waste half a page rewriting equations that are already printed on the professor's official formula sheet. Brightspace Study Sync uses **Page-Indexed Official Formula Sheet Cross-Reference Tagging** so your Cheat Sheet stays compact and high-yield.
- **How it works:**
  - **Page-Indexed Cross-Reference Tagging:** Equations already present on the official exam formula sheet are never duplicated. Instead, they receive a `(FS Pg. X)` tag pointing to the exact formula sheet page. Equations or rules not on the official sheet receive a `[MEM]` tag so you know what must be memorized or kept on your sheet.
  - **Three Cheat Sheet Formats:**
    1. **Default Zero-Redundancy Print-Ready 2-Page Landscape (`print_default`):** Strict uOttawa exam compliance. Symbolic formulas, decision trees, boundary conditions, and sign conventions only, with zero worked numerical examples and zero duplicated formula sheet equations.
    2. **Standalone Print-Ready:** Self-contained 2-page print layout when a course provides no official formula sheet.
    3. **Digital-Only Vertical (Portrait):** Multi-page screen-reading layout with expanded derivations and side-by-side notes for open-book or digital study.
  - **Interactive Excel Walkthroughs (`/interactive-excel-walkthrough`):** Starter workbooks paired with a concept-only `0_START_HERE` tab, clear input/check cues, and live recalculation verification (`F9` / `Ctrl+Shift+F9`) so you see how intermediate numbers update across linked sheets rather than reading static screenshots.
  - **What to do next:** Share the unfilled starter workbook for practice or TA labs, press `F9` after filling steps to verify live formulas match the solved sheet, or run `/notebook-studio` for review flashcards on the same topic.

<details>
<summary>Under the hood (optional CLI commands)</summary>

```bash
python scripts/compile_study_guide.py cheat-sheet --course CVG4181 --input sections.json --mode print_default
```

</details>

### 6. Local Slide Figure Extraction and Compile-and-Verify Drop-Zone
- **When to use:** When turning dense lecture slide PDFs and Markdown study notes into clean, figure-backed Word (`.docx`) study guides.
- **Why it exists:** Sending full slide decks or raw PDFs into an AI chat wastes context and invites hallucinated slide numbers. Extracting slide metadata and figures locally first delivers **88.1% local pre-match token savings** and verifies every figure reference against an **80%+ AF-3 Trust Bar** (the percentage of figure/citation references matched back to real slide pages) inside the Study Panel's Compile-and-Verify Drop-Zone.
- **How it works:**
  - **Local Slide Figure Extraction (`scripts/pdf_slide_indexer.py`):** Indexes lecture slide PDFs locally, extracts figure crops and page anchors, and saves a deterministic JSON manifest.
  - **Verified Word/OMML Study Guides (`scripts/compile_study_guide.py`):** Matches `[CHECK SLIDE #]` and figure placeholders locally against the slide manifest (skipping clean lines), converts LaTeX equations into native editable Word **OMML** (Office Math Markup Language, Microsoft Word's built-in equation format) equations, and displays the verified trust score in the Study Panel Drop-Zone.

<details>
<summary>Under the hood (optional CLI commands)</summary>

```bash
python scripts/pdf_slide_indexer.py --input lecture_slides.pdf --manifest slide_index.json
python scripts/compile_study_guide.py compile --input study_notes.md --manifest slide_index.json --docx study_guide.docx
```

</details>

### 7. Writing Voice, Anti-AI Slides, and Gnuplot Style Matching
- **When to use:** When drafting course reports, presentation speaker scripts, PowerPoint decks, Excel workbooks, or engineering plots that need to sound like you instead of generic AI prose.
- **Why it exists:** Standard AI drafts use recognizable filler phrases, em-dash run-ons, and cluttered slide layouts. Dropping one sample assignment, rubric, or deck into the style builder creates reusable rules that keep your voice consistent across Antigravity and Gemini Web.
- **How it works:**
  - Run `/build-course-style` (`skills/build-course-style/`) with a past assignment or sample deck to generate a course Style Card.
  - Share portable skill templates from `templates/gemini_skills/` with Gemini Web so both tools enforce the same writing voice, anti-AI slide layout rules, and Gnuplot figure proportions.

<details>
<summary>Under the hood (optional CLI / skill paths)</summary>

- Skill entry point: `skills/build-course-style/SKILL.md`
- Portable Gemini templates: `templates/gemini_skills/`

</details>

### 8. Literature Paper Finder and Live Zotero
- **When to use:** When writing literature reviews, term papers, or graduate research proposals.
- **Why it exists:** Language models frequently invent plausible-sounding DOIs, page numbers, or statutory citations. Separating discovery from verified full-text retrieval ensures every claim in your draft traces back to a real downloaded PDF and a real Zotero record.
- **How it works:**
  - Verify local paper-retrieval provider config (`.brightspace-sync/extensions.json`, including optional per-provider `fallback_urls`) and `.gitignore` readiness before searching.
  - Scaffold `01-Base-Papers/`, `02-Secondary-Sources/`, `03-Discovery-Reports/`, and `drafts/`, download verified PDFs across Open Access / DOI, configured extensions, and the `Sci-Primary` -> `Sci-Fallback-1`..`Sci-Fallback-4` placeholder fallback chain, and generate an Omni/ILL fallback list when papers remain unresolved.
  - Query your running Zotero desktop library (`127.0.0.1:23119`) or a local CSL-JSON export, and emit native Word OpenXML `ADDIN ZOTERO_ITEM CSL_CITATION` fields so live citations stay editable in `.docx` drafts.

<details>
<summary>Under the hood (optional CLI commands)</summary>

```bash
python scripts/paper_fetch.py --check-extensions
python scripts/zotero_sync.py --emit-xml
```

</details>

### 9. Optional Notion Master Semester Hub and Auto AI Disclosure Log
- **When to use:** When you want one visual Notion semester dashboard across all synced courses, and automatically whenever you generate study aids or research drafts.
- **Why it exists:** Students juggling four or five Brightspace courses need a single deadline and module overview, while University of Ottawa Academic Regulation A-4 and uOttawa Library AI guidelines expect transparent documentation of how AI tools were used.
- **How it works:**
  - **Optional Notion Master Semester Hub (`/notion-hub`, `skills/notion-hub/`):** Incrementally syncs your `COURSE_INDEX.md` and `DEADLINES.md` into relational Courses, Modules, and Deadlines databases in Notion after explicit opt-in.
  - **Auto AI Disclosure Log (`scripts/methodology_log.py`):** Appends timestamped, structured usage entries to your course methodology log, recording which tools, models, and verification steps ran without storing private passwords or raw copyrighted course files in the plugin repo.
  - **What to do next:** Re-run `/notion-hub` after future `/brightspace-sync` updates to pull in new modules and deadlines, and run `methodology_log.py` (or check the log file) before submitting coursework that asks for an AI disclosure statement.

<details>
<summary>Under the hood (optional CLI / skill paths)</summary>

```bash
python scripts/methodology_log.py --course-dir "<COURSE_DIR>"
```
- Notion Hub skill: `skills/notion-hub/SKILL.md`

</details>

---

## 2. How to Install a New Course Correctly

Choose one of the three canonical workspace modes when adding or working with a Brightspace course:

### Local + Online (Hybrid) *(Recommended)*
1. Open the course in Brightspace, go to **Table of Contents**, and click **Download** once to grab the full-course ZIP.
2. Point Brightspace Study Sync (`/setupfull course`) at the downloaded ZIP and your local course workspace (e.g., `<COURSES_DIR>\<COURSE_CODE>`).
3. Antigravity unzips locally, skips graded assessments, ingests files into `sources/` and `pages/`, generates `COURSE_INDEX.md` and `notebooklm_custom_instructions.txt`, and syncs to Google Drive + NotebookLM.
4. *(Optional)* Add the [24/7 FxckMcp Local Bridge](FXCKMCP_BRIDGE.md) so Gemini Web can read and edit both your jailed local course folder and Google Drive in one browser chat with zero Antigravity quota and a **50 MB** local body limit (~91% gzip).

### Local Only (Private PC)
1. Download the Brightspace Table of Contents ZIP once and run `/setupfull course` while keeping cloud sync disabled.
2. Antigravity unzips locally, screens out graded assessments, and keeps `sources/`, `pages/`, Anki exports, Zotero citations, and `scripts/pdf_slide_indexer.py` outputs strictly on your PC with zero cloud uploads.

### Online Only (Browser & Drive)
1. **Download once:** Open Brightspace **Table of Contents** and click **Download** once to grab the full-course ZIP file.
2. **Unzip locally on your PC:** Always extract the ZIP on your computer before uploading. Uploading the raw ZIP directly to Drive hits Gemini Web's **10 MB per-file Drive download limit** when Gemini tries to inspect it.
3. **Drag and drop:** Drag the unzipped course folder into your Brightspace Google Drive folder.
4. **Organize:** Open Gemini Web, paste the organizing prompt below into the chat, point it to the uploaded Drive folder, and send `"I am done, organize it"`:
   ```text
   Organize this Brightspace folder into sources/ (lectures, labs, readings) and pages/ (HTML content). Exclude graded quizzes, exams, Crowdmark, Mobius, WeBWorK, and /lti/ links, and keep sources/03-Discovery-Reports/ separate from primary files.
   ```
   *(Trade-off: Running multi-step file organization solely in Gemini Web + Drive requires roughly **200 confirmation clicks** and takes about **13 minutes** of active clicking for a full-semester course.)*

---

## 3. Google Drive "Ask Gemini" Cheat-Learn Practice and Refinement Tutorial

After your Cheat Sheet is compiled, passive reading will not tell you whether it actually works under exam pressure. Use Google Drive's built-in **Ask Gemini** workflow to stress-test your Cheat Sheet against novel problems.

For visual reference, follow the 9 step-by-step tutorial screenshots in `GitHub_Tutorial_Assets_Cheat_Sheet_Workflow`:
https://drive.google.com/drive/folders/1fXpi4AyXYZo_TvZMxxfmZLuPOPdGfWaC

### Why This Method Works: The 77-Exam Finding and Honest Model-Escalation
- **The 77-Exam Finding:** Across 77 evaluated exam scenarios, students who practiced solving unfamiliar, principle-based problems while restricted strictly to their two-page Cheat Sheet outperformed passive re-reading and recycled homework review. Testing under realistic constraints exposes missing boundary conditions, sign conventions, and unit conversions before exam day.
- **Honest Model-Escalation Rule:** Treat standard fast chat models as practice partners, not infallible graders. If a derivation feels suspicious, a unit check fails, or two equations conflict, escalate to a higher-reasoning model or verify directly against the professor's lecture PDF and official formula sheet before locking a rule onto your Cheat Sheet.

### The 7 Native Google Drive Controls
1. **Open the Ask Gemini side panel:** Open your Cheat Sheet PDF or lecture folder in Google Drive and click the **Ask Gemini** icon in the top-right corner to open the side panel.
2. **Attach lecture PDFs with `+ Add from Drive`:** Click `+ Add from Drive` inside the prompt box to attach the exact lecture slide decks, problem sets, or official formula sheet PDF for the module you are studying.
3. **Generate novel principle-based problems:** Ask Gemini to write a brand-new problem that tests the underlying physical or mathematical principle (not a recycled homework question with changed numbers). Instruct it to withhold the solution until you submit your attempt.
4. **Steer difficulty with the Inline Edit pencil (`Cancel` / `Update`):** Hover over your prompt and click the **Edit** pencil icon to tighten constraints, add a boundary condition, or raise difficulty. Click **Update** to rerun from that point cleanly, or **Cancel** to keep the current thread.
5. **Regenerate with `... -> Retry`:** If a generated problem is ambiguous or too easy, click the three-dot menu (`...`) on the response and choose **Retry** for an alternate problem or verification check.
6. **Save worked solutions and gap notes with `Export to Docs` / Copy:** Once you solve the problem and check your work against Gemini's solution, use **Export to Docs** or **Copy** to save the worked steps and a short list of every rule or assumption your Cheat Sheet lacked.
7. **Solve solely with the Cheat Sheet, then refine gaps back into it:** During your attempt, allow yourself only your printed/PDF Cheat Sheet and official formula sheet. Whenever you get stuck because a sign convention, unit factor, or `(FS Pg. X)` pointer was missing, patch that exact gap into your Cheat Sheet before moving to the next problem.

### Companion Modes: Audio Overview and Deep Research
- **Audio Overview (NotebookLM):** Generate an Audio Overview from your cleaned `sources/` after a study block to reinforce conceptual links while away from your desk.
- **Deep Research:** Use Deep Research only when you need to locate external peer-reviewed papers or broader engineering context beyond your lecture slides; keep discovery reports quarantined in `03-Discovery-Reports/` until full-text PDFs are verified.

<details>
<summary>Under the hood (optional CLI commands)</summary>

```bash
python scripts/course_sync.py deep-research --course-dir "<COURSE_DIR>" --topic "<TOPIC>"
```

</details>

---

## 4. Daily "Send to Antigravity" Workflow

> **Out of AGY Quota? Keep Studying in 3 Steps (AGY -> Gemini Web -> Back to AGY + FxckMcp)**
> 1. **Hand off from AGY:** If you are running low on Antigravity usage, run `/gemini-refine` (or save your work in your course folder) so your latest progress is saved locally.
> 2. **Keep going in Gemini Web (with FxckMcp):** With the optional **[FxckMcp Local Bridge](FXCKMCP_BRIDGE.md)** active, Gemini Web can read and edit your **exact same local study files** just like Antigravity, using **zero Antigravity quota** while your usage resets. You can also keep quizzing yourself in NotebookLM (separate free quota pool).
> 3. **Return to AGY:** Once your quota refreshes, reopen Antigravity and pick up directly from the updated local files (or `.sync_staging/response.md`) to run heavy builds like `.docx`/`.xlsx` compilation or Anki pushes.

To keep weekly Antigravity quotas healthy while still getting fast local builds, run a 4-step daily loop between Gemini Web and Antigravity:

1. **Plan & Stage in Gemini Web (Cap at 80% Context):** Scope your task, review course files, or write study notes inside Gemini Web (using FxckMcp across standard Gemini Web chats, or native local folders alongside FxckMcp inside Gemini Task chats, to stage specs into `.sync_staging/`). Stop adding new tasks to a Gemini planning chat once it reaches roughly **80% of its context window** so handoffs stay crisp.
2. **Copy the Locked Handoff Prompt:** Have Gemini Web emit one copy-ready Antigravity prompt with any slash commands (`/plan`, `/setupfull`, etc.) or `@` mentions (`@plugin`, `@file`) placed **as the first line of a new chat message**, and the task body starting on Line 2.
3. **Run Deterministic Local Builds in Antigravity:** Paste the prompt into Antigravity to execute file sorting, Anki pushes, `compile_study_guide.py` builds, Zotero XML sync, or unit tests cleanly on your PC.
4. **Return & Refresh:** Copy Antigravity's completion summary back into Gemini Web so it can log lessons learned and update your pipeline tracker via `learn` and `dev-pipeline-sync`.

---

## 5. Student Plan Quota & Privacy Survival Box

Protect your quotas, your privacy, and your academic standing with these five rules:

- **4 Isolated Google Compute Pools:** Gemini Web, NotebookLM, Google Workspace Ask Gemini, and Antigravity draw from separate pools; keep reading and practice in the first three to save Antigravity quota for builds.
- **Desktop BYOK Warning:** Never paste personal Gemini API keys into **Antigravity Settings > Models > API Keys** expecting student-plan billing; Desktop BYOK bills per token outside your student plan.
- **Free Tier API Training Warning:** Google AI Studio Free Tier keys can be logged for model training; keep coursework and unpublished research on your student/Workspace account or strictly local (`Local Only`).
- **Student Plan Verification:** Verify Google AI student access at **`one.google.com/ai-student`** using a **personal Gmail account** before **December 31, 2026** (`.edu` / `@uottawa.ca` Workspace accounts often block consumer promos).
- **uOttawa Regulation A-4 & Copyright:** Disclose AI use accurately via `methodology_log.py` when required by your syllabus, and never share copyrighted slides or textbooks outside your private workspace.

---

## 6. Optional Power-User Upgrades

Most students only need the local Brightspace Study Sync tools above. If you want extra automation, pick either (or both) of these two independent opt-in tracks:

### Upgrade A: 24/7 Local PC Bridge for Gemini Web (Optional FxckMcp, ~2 min, Zero Google Cloud Setup)
- **What it gives you:** Lets **standard Gemini Web chats** (`gemini.google.com`) read and edit a jailed local PC course or project folder alongside Google Drive in the same browser chat, spending zero Antigravity quota and avoiding Drive's 10 MB download limit.
- **FxckMcp vs. Gemini Task-Folders:**
  - **FxckMcp (All Gemini Web chats):** Stays pinned to one jailed study/project root, adds dedicated Git tools (`status`, `diff`, `log`, `blame`, `branches`), Rust-accelerated search, batch file ops, and interactive background processes/REPLs, with no native Google Drive transfer bridge.
  - **Gemini Task-Folders (Task chats only):** Connects any local folder(s) on demand (such as `Downloads` or `Documents`), natively uploads/downloads binary files between your PC and Google Drive (zero base64 chunking), exports Google Docs/Sheets/Slides straight to local Office/PDF files, inspects local audio/video/Office/PDFs, and runs sandboxed PowerShell commands.
  - **Best practice in Task chats:** Pair both: use FxckMcp for jailed repo work, Git, and `.sync_staging/` handoffs, and use Task-Folders for PC <-> Drive binary transfers and folders outside the jail.
- **Standalone Study Panel background mode & 3-mode clarity:** Run `python scripts/study_panel_mcp.py --serve --background --port 9495` to keep the local dashboard running silently without an open console window, and `--stop` to shut it down cleanly. The Study Panel header badge shows whether you are in **Standalone Dashboard** (`127.0.0.1:9495`), **In-Chat Panel** (interactive prompts), or **Sidebar (View-Only)** (browse, toggle, and copy prompts to paste into chat).
- **2-level Course Library folders & Customize Modules:** Create folders (`+ New Folder`), move courses into folders or back to root (`(Unfiled)`), inspect `Local (N)` vs. `Drive (N)` counts with the Source Directory Context Bar, and show/hide or reorder workspace cards via **Customize Modules** and **Customize Ribbon**.

| Queue Studio with Live Local Bridge | Customize Quick-Actions Ribbon |
| :---: | :---: |
| ![Queue Studio Local Bridge](../assets/screenshots/05-queue-studio-fxckmcp.png) | ![Customize Ribbon](../assets/screenshots/08-customize-ribbon.png) |
- **Copy-ready Antigravity setup prompt:**
  ```text
  Check my Git, Node.js (18+), and Tailscale setup, clone FxckMcp into ~/.fxckmcp-app, enable Tailscale Funnel on port 9494, and configure silent 24/7 auto-start jailed strictly to my chosen study folder without --rotate-token. Follow ~/.gemini/config/plugins/brightspace-study-sync/docs/FXCKMCP_BRIDGE.md and verify with node fxckmcp.js status --port 9494.
  ```
- **Full guide:** Follow **[docs/FXCKMCP_BRIDGE.md](FXCKMCP_BRIDGE.md)** for the full FxckMcp vs. Task-Folders comparison table, Windows/macOS/Linux setup, Safe Read-Only vs. Jailed Coding habits, and troubleshooting.

### Upgrade B: Automated Two-Way Google Drive and Sheets Sync
For power users who want automated two-way sync between local workspaces, Google Drive folders, and Google Sheets trackers (`global_drive_sync.py` + `wrap-sync`).

**Copy-ready Antigravity setup prompt:**
```text
Help me set up optional two-way Google Drive and Sheets sync following Upgrade B in docs/USER_GUIDE.md, using ~/.gemini/config/skills/wrap-sync/.venv and ~/.gemini/config/auth/client_secret.json, and verify it with a dry-run sync.
```

#### (a) Why Set It Up (Tier 0/2 vs. Tier 1 Value)
- **Tier 0 / Tier 2 (Standard):** Manual uploads or interactive MCP Doc/Sheet reads work well for single edits, but uploading binary PDFs, slide decks, or `.xlsx` files repeatedly by hand wastes time and creates duplicate versions.
- **Tier 1 (`global_drive_sync.py` + `wrap-sync`):**
  - **Zero manual copy-paste:** Automatically uploads changed deliverables to Drive and mirrors your resource table to the `Project_Resources` Google Sheet tab.
  - **Windows Schannel TLS reliability:** Injects the Windows OS certificate store via `truststore` alongside `certifi`, avoiding corporate or proxy TLS certificate errors.
  - **SHA-256 deduplicated uploads:** Computes a SHA-256 hash of every local file and skips unchanged binaries (`sha256_skipped`), updating existing Drive file IDs in place instead of creating duplicates.
  - **Windows DPAPI credential storage:** Encrypts your OAuth refresh token using Windows `CryptProtectData` at `~/.gemini/config/auth/token.dpapi.json` rather than leaving plaintext tokens on disk.
  - **Default-Keep tracking:** Maintains an 8-column inventory in `deliverables/PROJECT_RESOURCES.md` and a chronological log in `.sync_staging/session_ledger.md`.

#### (b) 5-Stage Step-by-Step Walkthrough

##### Stage 1: Personal Google Cloud OAuth Setup (Personal Mode)
1. Open Google Cloud Console, create (or select) a personal project, and enable the **Google Drive API**, **Google Docs API**, and **Google Sheets API**.
2. For hosted Workspace MCP (`gws-drive`, `gws-docs`, `gws-sheets`), select **Google Cloud Personal Mode** quick setup during OAuth consent configuration so your login does not expire every 7 days like External/Testing mode.
3. Create a **Desktop app** OAuth Client ID (for `global_drive_sync.py`) and download its JSON to `~/.gemini/config/auth/client_secret.json` (never commit this file to git).
4. For Antigravity's hosted Workspace MCP (`mcp_config.json`), create a **Web application** OAuth Client ID with redirect URI `https://antigravity.google/oauth-callback`, and record its `clientId` and `clientSecret`.

##### Stage 2: Copy Templates, Build an Isolated `.venv`, and Configure `mcp_config.json`
1. Copy the contents of `templates/global_sync_public/` into `~/.gemini/config/` (keeping `scripts/global_drive_sync.py`, `skills/wrap-sync/SKILL.md`, and `rules/global-pipeline-sync.md`).
2. Create an isolated Python virtual environment at `~/.gemini/config/skills/wrap-sync/.venv` and install the five required packages:
   ```powershell
   python -m venv "$env:USERPROFILE\.gemini\config\skills\wrap-sync\.venv"
   & "$env:USERPROFILE\.gemini\config\skills\wrap-sync\.venv\Scripts\python.exe" -m pip install google-auth google-auth-oauthlib requests truststore certifi
   ```
3. Merge the `gws-drive`, `gws-docs`, and `gws-sheets` blocks from `templates/global_sync_public/mcp_config.sample.json` into your Antigravity `~/.gemini/antigravity/mcp_config.json` (do not overwrite existing servers such as `study_panel`), replacing `YOUR_GOOGLE_CLIENT_ID` and `YOUR_GOOGLE_CLIENT_SECRET` with your **Web application** OAuth credentials. Keep `create_file`, `upload_file_revision`, and `trash_file` in `disabledTools` on `gws-drive` if you want binary uploads handled strictly by `global_drive_sync.py`.

##### Stage 3: Verify Setup (`--doctor`) and MCP OAuth Green Dots
1. Run the sync script pre-flight check to confirm Python dependencies, `~/.gemini/config/auth/client_secret.json`, and TLS initialization succeed:
   ```powershell
   & "$env:USERPROFILE\.gemini\config\skills\wrap-sync\.venv\Scripts\python.exe" "$env:USERPROFILE\.gemini\config\scripts\global_drive_sync.py" `
     --client-secret "$env:USERPROFILE\.gemini\config\auth\client_secret.json" `
     --token-path "$env:USERPROFILE\.gemini\config\auth\token.dpapi.json" --doctor
   ```
2. Open Antigravity's **MCP Servers** panel and complete OAuth sign-in for `gws-drive`, `gws-docs`, and `gws-sheets` until each active server shows a green status indicator.

##### Stage 4: Bind `.sync_staging/pipeline_binding.json`
Create `.sync_staging/pipeline_binding.json` in your workspace root with your own Drive folder, Doc, and Sheet IDs:
```json
{
  "sync_mode": "standard",
  "cursor_path": ".sync_staging/pipeline_state.json",
  "drive_deliverables_folder_id": "<YOUR_DRIVE_FOLDER_ID>",
  "dev_pipeline_doc_id": "<YOUR_PIPELINE_DOC_ID>",
  "build_tracker_sheet_id": "<YOUR_TRACKER_SHEET_ID>"
}
```
Use `"sync_mode": "brightspace_repo"` when working inside the main Brightspace Link to Antigravity repository so pre-work Spec Rev checks defer to `scripts/pipeline_sync.py`.

##### Stage 5: Dry-Run and Idempotency Test
1. Preview what will be uploaded and mirrored without changing Drive or Sheets:
   ```powershell
   & "$env:USERPROFILE\.gemini\config\skills\wrap-sync\.venv\Scripts\python.exe" "$env:USERPROFILE\.gemini\config\scripts\global_drive_sync.py" `
     --workspace "." `
     --client-secret "$env:USERPROFILE\.gemini\config\auth\client_secret.json" `
     --token-path "$env:USERPROFILE\.gemini\config\auth\token.dpapi.json" --sync --dry-run
   ```
2. Run `--sync` once to upload new deliverables and complete the initial OAuth browser sign-in (which writes `~/.gemini/config/auth/token.dpapi.json`).
3. Run `--sync` a second time immediately with no file edits. Confirm the output reports `uploaded=0` and `sha256_skipped=<N>` to verify SHA-256 idempotency.

#### (c) Daily Usage (`--register`, `wrap-sync`, and Ledger Checks)
1. **Register a new or updated deliverable:**
   ```powershell
   & "$env:USERPROFILE\.gemini\config\skills\wrap-sync\.venv\Scripts\python.exe" "$env:USERPROFILE\.gemini\config\scripts\global_drive_sync.py" `
     --workspace "." `
     --register `
     --path "deliverables/my_cheat_sheet.pdf" `
     --type "PDF" `
     --purpose "Final 2-page landscape cheat sheet for midterm"
   ```
2. **Run `wrap-sync` (`--sync`):**
   ```powershell
   & "$env:USERPROFILE\.gemini\config\skills\wrap-sync\.venv\Scripts\python.exe" "$env:USERPROFILE\.gemini\config\scripts\global_drive_sync.py" `
     --workspace "." `
     --client-secret "$env:USERPROFILE\.gemini\config\auth\client_secret.json" `
     --token-path "$env:USERPROFILE\.gemini\config\auth\token.dpapi.json" --sync
   ```
3. **Check your tracking files:** Confirm `deliverables/PROJECT_RESOURCES.md` shows the updated Drive Link / File ID across its 8 columns (`Resource ID | Relative Path | Type | Status | Last Updated | Purpose & Callable Summary | Drive Link / File ID | Notes`) and `.sync_staging/session_ledger.md` has a matching timestamped entry.

---

## 7. Dual-Track Styling Defaults

By default, CLI status tables and the Study Sources panel use neutral styling (`cat_compact` preset, `#1A73E8` panel accent, and explicit text labels beside every status marker). During `/setup` (or anytime from the CLI), you can choose Default (`cat_compact`), Compact (`minimal`), or Plain Mode (`plain` for ASCII-only `[OK]`/`[!]` markers with no mascot or emoji).

> **Browser-First Gemini Web Style Library:** Students who work primarily in Gemini Web (without local Office scripts) can paste `skills/build-course-style/references/default-starter-style.md` or their own institutional Style Card into a reusable Gemini Gem or NotebookLM **Configure Chat > Custom** prompt. Keep the public starter guide school-neutral and store any personal or university-specific hex tokens and logos strictly in your private course folder.

<details>
<summary>Optional: Customize CLI theme, accent color, or mascot outside Git</summary>

Personal overrides are saved outside the repository (`~/.config/brightspace-study-sync/style.json` or `PLUGIN_DATA/style.json`) so plugin updates never overwrite them:

```powershell
# Windows (PowerShell)
py -3 "$HOME\.gemini\config\plugins\brightspace-study-sync\scripts\course_sync.py" style init --global
py -3 "$HOME\.gemini\config\plugins\brightspace-study-sync\scripts\course_sync.py" style preset minimal --global
py -3 "$HOME\.gemini\config\plugins\brightspace-study-sync\scripts\course_sync.py" style set panel.accent_hex "#1A73E8" --global
```

```bash
# macOS / Linux
python3 ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py style init --global
python3 ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py style preset minimal --global
python3 ~/.gemini/config/plugins/brightspace-study-sync/scripts/course_sync.py style set panel.accent_hex "#1A73E8" --global
```

- **Presets:** `cat_compact` (default: cat banner with colored status dots), `minimal` (no mascot, tighter output), `plain` (Plain Mode: ASCII-only `[OK]`/`[!]` markers with no mascot or emoji, also offered during `/setup`).
- **Environment flags:** `NO_COLOR=1`, `TERM=dumb`, `BSS_STYLE_PRESET`, `BSS_GLYPH_MODE=ascii|unicode|auto`.
- **Custom mascot file:** Set `mascot_file` to a relative path inside your personal config directory (capped at 6 lines and 24 display columns; invalid or external paths fall back to the built-in cat).

</details>
