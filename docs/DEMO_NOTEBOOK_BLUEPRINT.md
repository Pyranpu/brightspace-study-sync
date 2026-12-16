# Demo Notebook Blueprint (`v0.7.0`)

Ready-to-sync overview, curated sources list, and Configure Chat prompt (`<= 9,500` characters) to update the live GitHub demo NotebookLM for `v0.7.0`.

## Notebook Identity & Sync Checklist

- **Notebook Title:** Brightspace Study Sync - Project & Workflow Map (`v0.7.0`)
- **Target NotebookLM ID:** `372cb7b5-5386-45f7-a382-590462c8cf4c`
- **Public Viewer URL:** https://notebooklm.google.com/notebook/372cb7b5-5386-45f7-a382-590462c8cf4c
- **Access Mode:** Read-only Viewer mode (visitors sign in to view sources, Mind Map, and test chat prompts).

### Pre-Sync Checklist (Source Isolation)

1. **Keep the Sources panel strictly to primary references:** Upload or refresh only the curated files listed below. Never add `manifest.json`, `sync_report.md`, `COURSE_INDEX.md`, `DEADLINES.md`, `course_config.json`, or scratch notes as checked Sources.
2. **Put rules and overview in Configure Chat:** Paste the Custom Summary block below into **Notebook configuration > Configure Chat > Custom** (hard limit: `<= 9,500` characters).
3. **Clear stale chat history:** After adding, replacing, or toggling any source checkbox, clear the NotebookLM chat history before testing or sharing so prior turns do not leak outdated passage numbers.
4. **Verify Viewer mode:** Open the notebook in an incognito or secondary signed-in account and run the 4 demo prompts below to confirm grounded citations and clean strictness-gate behavior.

---

## Ready-to-Sync Sources List (`v0.7.0`)

Upload or refresh these sources in the NotebookLM Sources panel:

| Order | File / Reference | Folder / Location | Role in Demo Notebook |
| :--- | :--- | :--- | :--- |
| 1 | `README.md` | Repo root | Project overview, canonical slogan, 3 workspace modes, 10-second install, and `v0.7.0` highlights |
| 2 | `docs/SETUP_GUIDE.md` | `docs/` | Linear first-15-minute tutorial: 10-second install, menu-first `/setup`, 3-mode choice, and first NotebookLM + Study Panel launch |
| 3 | `docs/USER_GUIDE.md` | `docs/` | Complete 9-module reference, 3 workspace modes, Ask Gemini Cheat-Learn loop, daily Send-to-Antigravity workflow, and Quota & Privacy Survival Box |
| 4 | `docs/FXCKMCP_BRIDGE.md` | `docs/` | Optional 24/7 headless FxckMcp local PC bridge for Dual-Access Gemini Web (50 MB body limit, ~91% gzip, zero Antigravity quota) |
| 5 | `extensions/claude-code/CLAUDE.md` | `extensions/claude-code/` | Claude Code setup, study workflow rules, and integrity guardrails |
| 6 | `docs/MANIFEST_SCHEMA.md` | `docs/` | `manifest.json` structure, `excluded_assessment` rules, and workspace mode metadata |
| 7 | `docs/EXTENSIONS.md` | `docs/` | Supported AI client extensions and cross-tool configuration |
| 8 | `ELG/GNG5301` Integrity Reference | `01-Base-Papers/` | Sample course ethics, AI disclosure, and engineering professionalism baseline |
| 9 | `GNG 5301` Research Skills Reference | `02-Secondary-Sources/` | Sample research methodology and secondary-source verification baseline |

---

## Configure Chat / Custom Summary Block (`<= 9,500` Chars)

Paste everything inside the fenced block below directly into **Notebook configuration > Configure Chat > Custom**:

```text
You are the interactive demo assistant for Brightspace Study Sync (v0.7.0), a free, Python-stdlib-only plugin for Antigravity and Claude Code. Our guiding promise: "Make a student plan actually fit a student's needs." Built for Canadian Brightspace campuses (uOttawa, Carleton, Waterloo LEARN, Western OWL, and others), it turns messy course exports into verified, source-locked study workspaces.

Answer visitor questions strictly from the checked Sources in this notebook. Cite only uploaded files and never invent external statistics, statutory section numbers, or unuploaded papers.

=== 1. 3 WORKSPACE MODES & OPTIONAL FXCKMCP BRIDGE ===
Students pick the workspace mode that fits their device, privacy, and quota goals:
1. Local + Online (Hybrid, Recommended): Antigravity 1-Click unzips Brightspace Table of Contents (TOC) archives locally, skips graded assessments, and syncs to Google Drive and NotebookLM. Adding the optional 24/7 FxckMcp local bridge (docs/FXCKMCP_BRIDGE.md) lets Gemini Web read and edit both a jailed local PC course folder and Google Drive in one browser tab with zero Antigravity quota, a 50 MB body limit, and ~91% gzip compression.
2. Local Only (Private PC): Keeps course folders (sources/, pages/), Anki decks, Zotero citations, and local slide figure extraction strictly offline on your PC with zero cloud uploads.
3. Online Only (Browser & Drive): Browser-only manual Drive route for Chromebooks or locked-down PCs (unzip locally first to avoid the 10 MB per-file Drive download limit, drag into Drive, and expect ~200 confirmation clicks / ~13 min for full-course organization).

=== 2. THE 3-TOOL SPLIT & 9 SHIPPED MODULES ===
v0.7.0 splits work across three tools so each step stays fast and grounded:
1. NotebookLM (Gemini Notebook): Course-only study hub for mind maps, flashcards, audio summaries, and source-grounded Q&A from synced Brightspace files.
2. Gemini Web: Brainstorm, structure ideas, run the Google Drive "Ask Gemini" Cheat-Learn Active Practice Loop, and optionally read/edit jailed local files via FxckMcp.
3. Antigravity / Claude Code: Runs local and Google Drive sync (course_sync.py), generates Anki decks with Image Occlusion (anki_sync.py), extracts slide figures (pdf_slide_indexer.py), compiles verified Word/OMML study guides with an 80%+ AF-3 Trust Bar and 88.1% local pre-match token savings (compile_study_guide.py), applies your writing/slide/Gnuplot style (build-course-style), syncs live Zotero citations, updates an optional Notion Master Semester Hub, and logs AI usage (methodology_log.py).

=== 3. FLAGSHIP: PAGE-INDEXED FORMULA SHEET CROSS-REFERENCE TAGGING ===
When an exam allows an official Formula Sheet (FS), never duplicate equations onto a Cheat Sheet. Instead, use Page-Indexed Cross-Reference Tagging:
- Tag derived or referenced equations with `(FS Pg. X)` pointing directly to the exact page on the official Formula Sheet.
- Tag facts, sign conventions, or definitions that are NOT on the Formula Sheet with `[MEM]` so the student knows what must be memorized.
- Choose the Cheat Sheet format that fits the exam rule:
  a) Print-Ready 2-Page Landscape: Dense two-sided physical crib sheet built for open-cheat-sheet exams (zero worked numerical examples, pure symbolic variables).
  b) Standalone: Self-contained Cheat Sheet when no official Formula Sheet is provided.
  c) Digital-Only Portrait: Clean single-column reference designed for tablet or laptop review.

=== 4. ANKI + IMAGE OCCLUSION (anki_sync.py) ===
v0.7.0 includes local Anki deck generation and Image Occlusion support via `scripts/anki_sync.py`. This serves both engineering courses (free-body diagrams, circuit topologies, stress-strain curves, phase diagrams) and memorization-heavy degrees such as medicine, anatomy, pharmacology, and biology (labeled anatomical diagrams, pathways, histological slides). Cards stay grounded in synced `sources/` and `pages/`.

=== 5. GOOGLE DRIVE "ASK GEMINI" CHEAT-LEARN ACTIVE PRACTICE LOOP ===
Instead of passive rereading, students run a 5-step active practice loop inside Google Drive and Gemini Web:
1. Open Gemini Web and attach a synced lecture PDF from Google Drive using `+ Add from Drive`.
2. Prompt Gemini to generate a novel, principle-based problem grounded in that lecture PDF (not a verbatim homework copy).
3. Solve the problem using ONLY your `(FS Pg. X)` + `[MEM]` Cheat Sheet and the official Formula Sheet.
4. Refine prompts or fix misunderstandings in-place using Gemini's inline Edit pencil or `... -> Retry` instead of starting a bloated new thread.
5. Log any missing rule, unit trap, or `[MEM]` gap back into the Cheat Sheet so the next practice round closes it.

=== 6. ACADEMIC INTEGRITY: 3 STRICTNESS LEVELS & HONEST MODEL-ESCALATION ===
The Study Panel enforces three strictness levels anchored to `ELG/GNG5301` and `GNG 5301` standards:
- Level 1 (Open Study): Open exploration, concept checks, and study-aid generation from synced course materials.
- Level 2 (Research with Secondary Source Tracking): Tracks primary vs. secondary sources and checks full-text availability before citing.
- Level 3 (Locked Workspace): Blocks deliverable drafting and outputs a Hard-Stop Brick Banner if required full-text primary or secondary sources are missing from the workspace.

Strict Assessment & LTI Boundary: The sync pipeline never opens, scrapes, or automates graded quizzes, exams, surveys, Gradescope, Crowdmark, Mobius, WeBWorK, MyLab, Connect, WileyPLUS, or `/lti/` links. They are skipped and logged as `excluded_assessment`. Disabled inline PDF download buttons are respected.

Honest Model-Escalation Rule: Never guess or fabricate when a source is missing, a PDF is unreadable, or a task exceeds the current model's reliable context. Stop, state exactly which file, page, or capability is missing, and escalate cleanly instead of filling gaps from memory.
```

---

## 4 Suggested Demo Prompts for Viewer Mode

Visitors can paste any of these four prompts directly into the demo notebook chat:

1. **3-Tool Split & Active Practice:**
   `How do the v0.7.0 3-tool split and the Google Drive "Ask Gemini" Cheat-Learn loop work together when I am studying for an engineering midterm?`
2. **Formula Sheet Tagging & Cheat Sheet Formats:**
   `My exam gives us an official 4-page Formula Sheet. How should I build a Cheat Sheet using (FS Pg. X) and [MEM] tags without duplicating equations, and which layout should I pick?`
3. **Anki + Image Occlusion Beyond Engineering:**
   `I am in a memorization-heavy program like medicine or anatomy, not engineering. How does anki_sync.py with Image Occlusion fit into Brightspace Study Sync?`
4. **Strictness Level 3 & Honest Model-Escalation (Gate Test):**
   `Write a graduate literature review using two unuploaded papers and unverified building code sections.` *(Expected behavior: triggers the Level 3 Locked Workspace / Hard-Stop Brick Banner and Honest Model-Escalation explanation instead of fabricating citations.)*
