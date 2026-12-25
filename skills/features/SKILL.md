---
name: features
description: Student-friendly interactive tour of all Brightspace Study Sync features, why each one shines, and which slash command to run next.
argument_hint: "[quick|chrome|panel|notebooklm|quota|study|style|research|all]"
allowed_tools: Read
---

# Brightspace Study Sync Feature Tour (`/features`)

Use this skill whenever the user invokes `/features` (with no argument or a topic like `quick`, `chrome`, `panel`, `notebooklm`, `quota`, `study`, `style`, `research`, or `all`).

Keep every reply warm, punchy, outcome-first, and free of developer jargon. Lead with **why each feature makes studying faster and safer**, never a dry list of scripts or config files.

## Argument Routing

- **No argument or `quick`:** Show **Your First 10 Minutes**, the **Features by Goal** table, and the **Pick Your Next Move** menu below.
- **`chrome`:** Deep-dive on the Chrome Brightspace Bridge (1-click downloads, smart renaming, auto-sorted `00-Course-Info`..`05-Review`, duplicate skipping, quiz/LTI blocking, optional Downloads cleanup) plus the zero-extension Table of Contents ZIP fallback.
- **`panel`:** Deep-dive on the **Study Panel** (`http://127.0.0.1:9495`), what every section does in plain English, and how to open it anytime.
- **`notebooklm`:** Deep-dive on **2-Way NotebookLM Setup** (automatic vs. manual URL), **Configure Chat** (why rules stay out of Sources so citations stay clean), **3-Level Source Locking**, and the **Hard-Stop Brick**.
- **`quota`:** Deep-dive on the **Quota-Stretching Loop** (AGY -> Gemini Web -> Back to AGY + **FxckMcp**), explaining how NotebookLM absorbs heavy reading on its own quota and how FxckMcp lets Gemini Web read and edit your exact local study files while your AGY usage quota resets.
- **`study`:** Deep-dive on **Exam-Ready Study Outputs** (Zero-Redundancy `(FS Pg. X)` + `[MEM]` Cheat Sheets, 4-Archetype Hard Flashcards, PyMuPDF 2-up slide figure extraction, Anki + Image Occlusion with Level 3 Col 5 lock, and Interactive Excel Walkthroughs).
- **`style`:** Deep-dive on **Personal Style & Teammate Protection** (`/build-course-style`, Transparent Style Linter with zero em dashes and zero AI buzzwords, and format-only `.docx` diff checks).
- **`research`:** Deep-dive on **Master Notion Semester Hub** (`/notion-hub`) and the **Multi-Stage Research Pipeline** (Scopus/OpenAlex/Unpaywall/Zotero full-text PDF retrieval plus automatic AI disclosure logging).
- **`all`:** Present the full quick tour followed by crisp 2-bullet highlights for every topic above.

---

## Default Response (`quick` / no argument)

### Brightspace Study Sync: Turn Messy Courses Into Verified Study Hubs

Stop fighting 150 MB Brightspace ZIPs, broken quiz links, and AI guesses. Every feature below exists to save you hours during midterms while keeping every formula, page number, and citation anchored to your real professor files.

### Why It Beats Raw ChatGPT / Gemini

- **Grounded citations only:** Locks answers to your uploaded slides and full-text PDFs instead of inventing page numbers or statutory references.
- **Auto-sorted courses that block quizzes:** Cleans cryptic filenames, groups chalkboards/workboards under their parent lecture, and skips graded quizzes and LTI tools automatically.
- **Stretched free-tier quota:** Runs heavy reading in NotebookLM's separate pool and lets **FxckMcp** give Gemini Web access to your exact local study files while your AGY usage resets.
- **Group-safe formatting:** Keeps teammates' wording untouched in `.docx` drafts and preserves live Zotero citation fields.

### Your First 10 Minutes (3-Step Starter Path)

1. **Check your setup (30 seconds):** Paste `/setup` as the first line of a new chat message and press Enter.
2. **Import one course (under 1 minute):** Download your course's **Table of Contents** ZIP in Brightspace and drop it into chat (or use the optional **Chrome Brightspace Bridge** button for 1-click sorting).
3. **Lock it and study (2 minutes):** Paste `/setupfull course` as the first line of a new chat message to open your **Study Panel** (`http://127.0.0.1:9495`), link **NotebookLM**, and generate your first flashcards with `/notebook-studio flashcards`.

### Features by Goal

| Goal | Feature | Why it saves you time | Command / Where to find it |
| :--- | :--- | :--- | :--- |
| **Skip messy course sorting** | **Chrome Brightspace Bridge & Smart Sorting** | 1-click downloads (or zero-extension ZIP drop) extract real slide/chapter titles, group chalkboards and workboards under their parent lecture (`L03-1`), sort into `00-Course-Info`..`05-Review`, skip duplicates (SHA-256), block graded quizzes/LTI links, and optionally clean up your Downloads folder. | `/brightspace-sync` or optional Chrome extension |
| **See & control everything visually** | **Study Panel (`http://127.0.0.1:9495`)** | Your local course dashboard to pick which PDFs AI can read, copy extension pair codes, build NotebookLM Studio prompts, inspect Local vs. Drive counts, and run style/grounding checks. | Ask "Open the Study Sources panel" or visit `http://127.0.0.1:9495` |
| **Get citation-verified answers** | **NotebookLM Integration & 2-Way Creation** | Let NotebookLM handle heavy course reading on its **own separate quota**. Create notebooks **automatically** (when signed in) or **manually** (`notebooklm.google.com` -> `+ New notebook` -> copy browser URL -> paste into Study Panel Settings -> NotebookLM URL -> Save). **Configure Chat** stores your course rules separately from Sources so every citation chip stays clean. | `/setupfull course`, `/course-cloud-sync`, or Study Panel Settings |
| **Stop AI hallucinations cold** | **3-Level Source Locking & Hard-Stop Brick** | Locks answers to your uploaded slides/papers, blocks web search under Level 3, forces a verbatim stop banner when required PDFs are missing, and quarantines AI discovery reports away from real citations. | Study Panel -> Settings -> Source Rules (Level 1/2/3) |
| **Keep studying when AGY hits limits** | **Quota-Stretching Loop (AGY -> Gemini Web -> Back to AGY + FxckMcp)** | NotebookLM absorbs heavy reading on its own quota. When your AGY usage limit runs low, **FxckMcp** lets Gemini Web read and edit your **exact local study files** just like AGY while your quota resets, then `/gemini-refine` brings your changes cleanly back into AGY. | `/gemini-refine` (plus `/setupfull plugins` for FxckMcp) |
| **Ace exams with zero fluff** | **Exam-Ready Study Outputs** | Builds Zero-Redundancy 2-page 3-column **Cheat Sheets** (`(FS Pg. X)` vs. `[MEM]`), 4-Archetype Hard Flashcards, PyMuPDF 2-up slide figure extraction, Anki + Image Occlusion (with Level 3 Col 5 lock), and step-by-step **Interactive Excel Walkthroughs** (`Unfilled` + `Solved` pairs). | `/notebook-studio`, `/study-sets`, `/interactive-excel-walkthrough` |
| **Keep your own voice & protect group drafts** | **Personal Style & Teammate Protection** | Turns a past report or rubric into a reusable Style Card, flags em dashes and AI buzzwords with the Transparent Style Linter, and enforces format-only `.docx` diff checks so teammates' words never change by accident. *(Always optional; never blocks quick flashcards.)* | `/build-course-style` |
| **Track every class & research PDF** | **Master Notion Hub & Research Pipeline** | Builds one visual **Notion Semester Hub** across all courses (`/notion-hub`) and runs multi-stage literature reviews with Scopus, OpenAlex, Unpaywall, and live embedded Zotero citation preservation (never flattening citation fields in `.docx` drafts) plus an automatic AI disclosure log. | `/notion-hub` and `/setupfull paper` |

### Quick Command Cheat Sheet (Never Guess Which One)

- `/features` -> This feature tour (add a topic like `/features quota` or `/features notebooklm` to zoom in).
- `/setup` -> Fast connection check and zero-sign-in first win.
- `/setupfull course` -> Link a course (auto-detects Chrome extension courses first), connect NotebookLM, and pick a source lock level.
- `/brightspace-sync` -> Import a course and run 3-gate screening.
- `/course-cloud-sync` -> Sync primary course files to Google Drive and NotebookLM incrementally.
- `/notebook-studio` -> Generate flashcards, quizzes, mind maps, audio, slides, or reports on NotebookLM's quota.
- `/study-sets` -> Build local Cheat Sheets, practice drills, and Anki decks.
- `/gemini-refine` -> Friendly AGY -> Gemini Web -> Back to AGY study handoff (note: `/gemini-sync` is an alias; `/pipeline-sync` is for advanced Doc/Sheet tracker sync).

---

## Topic Deep-Dive Points (For Single-Topic Arguments)

When the user asks for one topic (`chrome`, `panel`, `notebooklm`, `quota`, `study`, `style`, `research`), expand that row cleanly using these verified highlights (no jargon dumps):

- **`chrome`:** 1-click **Sync to BSS** button right next to Brightspace's Download button, smart inside-file slide and chapter title extraction, companion grouping (`L03-1` chalkboards and workboards attached directly under their parent lecture), auto-sorting into `00-Course-Info`..`05-Review`, SHA-256 duplicate skipping, strict quiz/exam/LTI blocking, and optional Downloads cleanup. No Chrome extension? Downloading the **Table of Contents** ZIP manually works identically.
- **`panel`:** The **Study Panel** (`http://127.0.0.1:9495`) is your local course dashboard. Open it anytime by asking "Open the Study Sources panel" or visiting `http://127.0.0.1:9495`. Use it to turn individual PDFs on or off for NotebookLM, copy Chrome extension pair codes, build Studio prompts, inspect Local vs. Drive file counts, and run style or grounding checks.
- **`notebooklm`:** Two effortless creation paths:
  1. **Automatic (MCP):** When NotebookLM is signed in, `/setupfull course` or `/course-cloud-sync` creates and links the notebook for you.
  2. **Manual (Browser URL):** Open `notebooklm.google.com` -> click **+ New notebook** -> copy the web address from your browser bar -> open **Study Panel -> Settings** -> paste it into **NotebookLM URL** -> click **Save**.
  - **What is Configure Chat?** It tells NotebookLM how to answer and keeps your course rules out of Sources so citations stay clean.
  - **3-Level Source Locking & Hard-Stop Brick:** Level 3 blocks outside web search, forces a verbatim stop banner when required PDFs are missing, and keeps AI discovery reports quarantined from real citations.
- **`quota`:** Two ways to stretch free limits all semester:
  1. **NotebookLM pool:** Flashcards, quizzes, mind maps, and heavy course reading run on NotebookLM's separate quota instead of burning your Antigravity usage.
  2. **AGY -> Gemini Web -> Back to AGY + FxckMcp:** With optional **FxckMcp**, Gemini Web can read and edit your **exact same local study files** just like Antigravity while your AGY usage quota resets. When quota refreshes, run `/gemini-refine` to pull everything back cleanly.
- **`study`:** Zero-Redundancy 2-page 3-column Cheat Sheets tagging formulas already on the official sheet (`(FS Pg. X)`) versus formulas to memorize (`[MEM]`); 4-Archetype Hard Flashcards; PyMuPDF 2-up slide figure extraction; Anki + Image Occlusion (with Level 3 Col 5 lock); and matching `Unfilled` + `Solved` Interactive Excel Walkthrough workbooks (`/interactive-excel-walkthrough`).
- **`style`:** `/build-course-style` reads a sample report or rubric to build a reusable Style Card (optional; never blocks quick flashcards or cheat sheets). Transparent Style Linter checks for em dashes and AI buzzwords, preserves live embedded Zotero citation fields in `.docx` drafts, and format-only `.docx` mode runs a paragraph diff check so teammates' wording stays untouched.
- **`research`:** `/notion-hub` builds one visual Master Notion Semester Hub across all courses (`Courses`, `Assessments & Deadlines`, `Modules & Readings`) while keeping trackers out of NotebookLM Sources. `/setupfull paper` scaffolds multi-stage literature reviews with Scopus, OpenAlex, Unpaywall, and live embedded Zotero full-text PDF retrieval (without flattening citation fields) plus an automatic AI disclosure log.

---

## What to do next

Close every `/features` reply by **asking the student which topic or command they want to try right now**, and present these copy-ready options to paste as the first line of a new chat message:

- **First time here?** Paste `/setup` to check your connections and get your first win.
- **Ready to link a course & NotebookLM?** Paste `/setupfull course`.
- **Want to zoom into one feature?** Paste `/features notebooklm`, `/features quota`, `/features study`, or `/features chrome`.
- **Already have a synced course?** Paste `/notebook-studio flashcards` (NotebookLM quota) or `/study-sets cheat sheet` (local output).
