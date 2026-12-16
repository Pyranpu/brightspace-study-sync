# Brightspace Study Sync User Guide

This guide explains what each tool in Brightspace Study Sync does, how to install a new course without hitting Drive or browser limits, how to practice with Google Drive's Ask Gemini workflow, and how to set up optional power-user upgrades.

## Quick Map: Pick What You Need

| What You Want to Do | Where to Go |
| :--- | :--- |
| Import and organize a new Brightspace course | [Course Import & Screening](#course-import-and-screening) / [How to Install a New Course Correctly](#2-how-to-install-a-new-course-correctly) |
| Keep primary sources separate from AI summaries | [Course-Tile Sources Library](#course-tile-sources-library) |
| Set up NotebookLM rules and Studio presets | [NotebookLM Custom Summary and Studio Presets](#notebooklm-custom-summary-and-studio-presets) |
| Build Anki flashcards and image occlusion cards | [Anki Flashcards and Image Occlusion](#anki-flashcards-and-image-occlusion) |
| Build page-indexed exam Cheat Sheets & Excel walkthroughs | [Cheat Sheets and Interactive Excel Walkthroughs](#cheat-sheets-and-interactive-excel-walkthroughs) |
| Search verified papers and sync live Zotero citations | [Literature Paper Finder and Live Zotero](#literature-paper-finder-and-live-zotero) |
| Practice with Google Drive's Ask Gemini loop | [Google Drive "Ask Gemini" Cheat-Learn Practice](#3-google-drive-ask-gemini-cheat-learn-practice-and-refinement-tutorial) |
| Give Gemini Web 24/7 access to a jailed local PC folder | [Upgrade A: 24/7 Local PC Bridge for Gemini Web](#upgrade-a-247-local-pc-bridge-for-gemini-web-optional-fxckmcp-2-min-zero-google-cloud-setup) |
| Automate two-way Google Drive and Sheets sync | [Upgrade B: Automated Two-Way Google Drive and Sheets Sync](#upgrade-b-automated-two-way-google-drive-and-sheets-sync) |

---

## 1. In-Course Apps: When, Why, and How

### Course Import and Screening
- **When to use:** At the start of a semester, after a professor posts new modules, or right after downloading a Brightspace Table of Contents (TOC) ZIP.
- **Why it exists:** Raw Brightspace downloads arrive with nested folders, duplicate filenames, and assessment links mixed into lecture slides. The sync pipeline screens every item, skips graded assessments and LTI links (`excluded_assessment`), and organizes primary files into a predictable course directory.
- **How it works:** Point Brightspace Study Sync at your downloaded `toc.json` or full-course ZIP to screen out graded assessments before downloading, then sort downloaded files and HTML pages into `sources/` and `pages/`. Staging artifacts, pending sync plans, and handoff payloads live in `.sync_staging/`.

<details>
<summary>Under the hood (optional CLI commands)</summary>

```bash
python scripts/course_sync.py screen-toc --course-dir "<COURSE_DIR>" --toc "<TOC_JSON>"
python scripts/course_sync.py ingest --course-dir "<COURSE_DIR>" --toc "<TOC_JSON>"
```

</details>

### Course-Tile Sources Library
- **When to use:** Before generating study guides, practice drills, or literature drafts.
- **Why it exists:** Keeping primary lecture files separate from AI summaries prevents unverified claims from leaking into exam prep or assignments.
- **How it works:**
  - `sources/` holds primary course PDFs, slide decks, and downloaded readings. `sources/03-Discovery-Reports/` is quarantined for topic discovery only and is never treated as a primary citation source.
  - `pages/` holds extracted Brightspace HTML content pages.
  - Graded quizzes, exams, surveys, Gradescope, Crowdmark, Mobius, WeBWorK, and `/lti/` links are always skipped as `excluded_assessment`.
  - **Strictness Levels:**
    - **Level 1 (Flexible):** Allows course files plus general background explanations for concept review.
    - **Level 2 (Research):** Enforces rubric quotas and requires verified full-text PDFs before drafting deliverables.
    - **Level 3 (Locked):** Restricts answers strictly to active, checked primary sources and halts with a Missing Full-Text banner if required sources are absent.

<details>
<summary>Under the hood (optional CLI commands)</summary>

```bash
python scripts/course_sync.py strictness --course-dir "<COURSE_DIR>" --level level_2_research
```

</details>

### NotebookLM Custom Summary and Studio Presets
- **When to use:** Whenever you create or update a NotebookLM notebook for a course.
- **Why it exists:** NotebookLM's **Configure Chat > Custom** prompt accepts up to 10,000 characters, and Brightspace Study Sync caps generated instructions at `<= 9,500` characters. Putting course rules, strictness level, style cards, and study priorities into Configure Chat keeps your **Sources** panel clean so internal notes never appear as fake citation chips.
- **How it works:**
  - Generate and copy your course instructions block directly from the Study Panel or Antigravity.
  - Paste the output into NotebookLM **Configure Chat > Custom** and clear stale chat history whenever source checkboxes change.
  - Use **Studio Presets** inside NotebookLM for passive or visual review: **Audio Overview** for commute listening, **Mind Map** for module connections, and **Flashcards** for quick term checks.

<details>
<summary>Under the hood (optional CLI commands)</summary>

```bash
python scripts/course_sync.py instructions build --course-dir "<COURSE_DIR>" --copy
python scripts/instructions_builder.py --course-dir "<COURSE_DIR>" --summary --copy
```

</details>

### Anki Flashcards and Image Occlusion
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

### Cheat Sheets and Interactive Excel Walkthroughs
- **When to use:** During midterm and final exam preparation, and when building engineering calculation spreadsheets.
- **Why it exists:** Most student cheat sheets waste half a page rewriting equations that are already printed on the professor's official formula sheet. Brightspace Study Sync uses **Page-Indexed Official Formula Sheet Cross-Reference Tagging** so your Cheat Sheet stays compact and high-yield.
- **How it works:**
  - **Page-Indexed Cross-Reference Tagging:** Equations already present on the official exam formula sheet are never duplicated. Instead, they receive a `(FS Pg. X)` tag pointing to the exact formula sheet page. Equations or rules not on the official sheet receive a `[MEM]` tag so you know what must be memorized or kept on your sheet.
  - **Three Cheat Sheet Formats:**
    1. **Default Zero-Redundancy Print-Ready 2-Page Landscape (`print_default`):** Strict uOttawa exam compliance. Symbolic formulas, decision trees, boundary conditions, and sign conventions only, with zero worked numerical examples and zero duplicated formula sheet equations.
    2. **Standalone Print-Ready:** Self-contained 2-page print layout when a course provides no official formula sheet.
    3. **Digital-Only Vertical (Portrait):** Multi-page screen-reading layout with expanded derivations and side-by-side notes for open-book or digital study.
  - **Interactive Excel Walkthroughs:** Starter workbooks paired with a concept-only `0_START_HERE` tab, clear input/check cues, and live recalculation verification (`F9` / `Ctrl+Shift+F9`) so you see how intermediate numbers update across linked sheets rather than reading static screenshots.

<details>
<summary>Under the hood (optional CLI commands)</summary>

```bash
python scripts/compile_study_guide.py cheat-sheet --course-dir "<COURSE_DIR>" --mode print_default
```

</details>

### Literature Paper Finder and Live Zotero
- **When to use:** When writing literature reviews, term papers, or graduate research proposals.
- **Why it exists:** Language models frequently invent plausible-sounding DOIs, page numbers, or statutory citations. Separating discovery from verified full-text retrieval ensures every claim in your draft traces back to a real downloaded PDF and a real Zotero record.
- **How it works:**
  - Verify browser extension and `.gitignore` readiness before searching.
  - Scaffold `01-Base-Papers/`, `02-Secondary-Sources/`, `03-Discovery-Reports/`, and `drafts/`, download open-access PDFs where permitted, and generate an Omni/ILL fallback list when papers sit behind university paywalls.
  - Query your running Zotero desktop library (`127.0.0.1:23119`) or a local CSL-JSON export, and emit native Word OpenXML `ADDIN ZOTERO_ITEM CSL_CITATION` fields so live citations stay editable in `.docx` drafts.

<details>
<summary>Under the hood (optional CLI commands)</summary>

```bash
python scripts/paper_fetch.py --check-extensions
python scripts/zotero_sync.py --emit-xml
```

</details>

### Auto AI Disclosure Log
- **When to use:** Automatically on every research or study session, or manually when preparing an appendix for a course submission.
- **Why it exists:** University of Ottawa Academic Regulation A-4 and uOttawa Library AI guidelines expect transparent documentation of how AI tools were used (brainstorming, outlining, code debugging, or reference verification).
- **How it works:** The methodology logger appends timestamped, structured usage entries to your course methodology log, recording which tools, models, and verification steps ran without storing private passwords or raw course copyrighted files in the plugin repo.

<details>
<summary>Under the hood (optional CLI commands)</summary>

```bash
python scripts/methodology_log.py --course-dir "<COURSE_DIR>"
```

</details>

---

## 2. How to Install a New Course Correctly

Choose one of three routes when adding or working with a Brightspace course.

### Route A: 1-Click Antigravity TOC ZIP Route (Recommended First)
1. Open the course in Brightspace and download the **Table of Contents** ZIP once (or let the Brightspace Study Sync panel capture your course metadata).
2. Point the Study Sync setup at the downloaded ZIP and your local course workspace (e.g., `<COURSES_DIR>\<COURSE_CODE>`).
3. Antigravity unzips locally, screens out graded assessments, ingests files into `sources/` and `pages/`, and generates `COURSE_INDEX.md` and `notebooklm_custom_instructions.txt`.

### Route B: Dual-Access Gemini Web (Optional 24/7 FxckMcp Bridge)
1. Connect Gemini Web to your jailed local course folder alongside Google Drive using the [Optional 24/7 FxckMcp Bridge Guide](FXCKMCP_BRIDGE.md).
2. Read and edit both local course files and Google Drive in a single browser chat with zero Antigravity quota and a 50 MB local bridge body limit.

### Route C: 10-Second Manual Route (Browser-Only Drive)
1. **Download once:** Open Brightspace **Table of Contents** and click **Download** once to grab the full-course ZIP file.
2. **Unzip locally on your PC:** Always extract the ZIP on your computer before uploading. Uploading the raw ZIP directly to Drive hits Gemini Web's 10 MB per-file Drive download limit when Gemini tries to inspect it.
3. **Drag and drop:** Drag the unzipped course folder into your Brightspace Google Drive folder.
4. **Organize:** Open Gemini Web, point it to the uploaded Drive folder, and prompt: `"I am done, organize it"`.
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

## 4. Optional Power-User Upgrades

Most students only need the local Brightspace Study Sync tools above. If you want extra automation, pick either (or both) of these two independent opt-in tracks:

### Upgrade A: 24/7 Local PC Bridge for Gemini Web (Optional FxckMcp, ~2 min, Zero Google Cloud Setup)
- **What it gives you:** Lets Gemini Web (`gemini.google.com`) read and edit a jailed local PC course or project folder alongside Google Drive in the same browser chat, spending zero Antigravity quota and avoiding Drive's 10 MB download limit.
- **Copy-ready Antigravity setup prompt:**
  ```text
  Check my Node.js (18+) and Tailscale setup, install or verify FxckMcp in ~/.fxckmcp-app, enable Tailscale Funnel on port 9494, and configure silent 24/7 auto-start jailed strictly to my chosen study folder without --rotate-token. Follow docs/FXCKMCP_BRIDGE.md and verify the local health endpoint on 127.0.0.1:9494.
  ```
- **Full guide:** Follow **[docs/FXCKMCP_BRIDGE.md](FXCKMCP_BRIDGE.md)** for Windows, macOS, and Linux setup, Safe Read-Only vs. Jailed Coding habits, and troubleshooting.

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

##### Stage 1: Personal Google Cloud OAuth Setup
1. Open Google Cloud Console, create (or select) a personal project, and enable the **Google Drive API**, **Google Docs API**, and **Google Sheets API**.
2. Configure the OAuth consent screen (External, Testing mode with your Google account added as a Test User).
3. Create an **OAuth Client ID** for a **Desktop app** (for `global_drive_sync.py`) and download the JSON to `~/.gemini/config/auth/client_secret.json` (never commit this file to git).
4. If you also configure Antigravity's web/MCP OAuth client, register the redirect URI `https://antigravity.google/oauth-callback` in your Google Cloud OAuth client settings and record your `clientId` and `clientSecret`.

##### Stage 2: Copy Templates, Build an Isolated `.venv`, and Configure `mcp_config.json`
1. Copy the contents of `templates/global_sync_public/` into `~/.gemini/config/` (keeping `scripts/global_drive_sync.py`, `skills/wrap-sync/SKILL.md`, and `rules/global-pipeline-sync.md`).
2. Create an isolated Python virtual environment at `~/.gemini/config/skills/wrap-sync/.venv` and install the five required packages:
   ```powershell
   python -m venv "$env:USERPROFILE\.gemini\config\skills\wrap-sync\.venv"
   & "$env:USERPROFILE\.gemini\config\skills\wrap-sync\.venv\Scripts\python.exe" -m pip install google-auth google-auth-oauthlib requests truststore certifi
   ```
3. Copy `templates/global_sync_public/mcp_config.sample.json` into your Antigravity `mcp_config.json`, replacing `YOUR_GOOGLE_CLIENT_ID` and `YOUR_GOOGLE_CLIENT_SECRET` for `gws-drive`, `gws-docs`, and `gws-sheets`. Keep `create_file`, `upload_file_revision`, and `trash_file` in `disabledTools` on `gws-drive` if you want binary uploads handled strictly by `global_drive_sync.py`.

##### Stage 3: Verify Setup (`--doctor` / CLI Check) and MCP OAuth Green Dots
1. Run the sync script pre-flight check (`--doctor` if present in your local build, or `--help` followed by `--sync --dry-run` against a bound workspace) to confirm Python dependencies, `~/.gemini/config/auth/client_secret.json`, and TLS initialization succeed:
   ```powershell
   & "$env:USERPROFILE\.gemini\config\skills\wrap-sync\.venv\Scripts\python.exe" "$env:USERPROFILE\.gemini\config\scripts\global_drive_sync.py" --help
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
     --workspace "." --sync --dry-run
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
     --workspace "." --sync
   ```
3. **Check your tracking files:** Confirm `deliverables/PROJECT_RESOURCES.md` shows the updated Drive Link / File ID across its 8 columns (`Resource ID | Relative Path | Type | Status | Last Updated | Purpose & Callable Summary | Drive Link / File ID | Notes`) and `.sync_staging/session_ledger.md` has a matching timestamped entry.

---

## 5. Dual-Track Styling Defaults

By default, CLI status tables and the Study Sources panel use neutral styling (`cat_compact` preset, `#1A73E8` panel accent, and explicit text labels beside every status marker). During `/setup` (or anytime from the CLI), you can choose Default (`cat_compact`), Compact (`minimal`), or Plain Mode (`plain` for ASCII-only `[OK]`/`[!]` markers with no mascot or emoji).

<details>
<summary>Under the hood (optional CLI commands)</summary>

```bash
python scripts/course_sync.py style init --global
python scripts/course_sync.py style preset minimal --global
python scripts/course_sync.py style set panel.accent_hex "#RRGGBB" --global
```

</details>
