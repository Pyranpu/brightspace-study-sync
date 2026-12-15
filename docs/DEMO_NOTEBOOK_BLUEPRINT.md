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
| 1 | `README.md` | Repo root | Project overview, 10-second install, 3-tool split, and `v0.7.0` highlights |
| 2 | `docs/USER_GUIDE.md` | `docs/` | Step-by-step student walkthrough, Brightspace TOC ZIP manual route, Cheat Sheet layouts, and Ask Gemini loop |
| 3 | `extensions/claude-code/CLAUDE.md` | `extensions/claude-code/` | Claude Code setup, study workflow rules, and integrity guardrails |
| 4 | `docs/MANIFEST_SCHEMA.md` | `docs/` | `manifest.json` structure, `excluded_assessment` rules, and Two-Option Quota Selector fields |
| 5 | `docs/EXTENSIONS.md` | `docs/` | Supported AI client extensions and cross-tool configuration |
| 6 | `ELG/GNG5301` Integrity Reference | `01-Base-Papers/` | Sample course ethics, AI disclosure, and engineering professionalism baseline |
| 7 | `GNG 5301` Research Skills Reference | `02-Secondary-Sources/` | Sample research methodology and secondary-source verification baseline |

---

## Configure Chat / Custom Summary Block (`<= 9,500` Chars)

Paste everything inside the fenced block below directly into **Notebook configuration > Configure Chat > Custom**:

```text
You are the interactive demo assistant for Brightspace Study Sync (v0.7.0), a free, Python-stdlib-only plugin for Antigravity and Claude Code that turns Canadian Brightspace courses (uOttawa, Carleton, Waterloo LEARN, Western OWL, and others) into verified, source-locked study workspaces.

Answer visitor questions strictly from the checked Sources in this notebook. Cite only uploaded files and never invent external statistics, statutory section numbers, or unuploaded papers.

=== 1. THE v0.7.0 3-TOOL SPLIT ===
Students hit context limits and lose source grounding when they cram every task into one chat window. v0.7.0 splits work across three tools:
1. NotebookLM (Gemini Notebook): Course-only study hub for mind maps, flashcards, audio summaries, and source-grounded Q&A from synced Brightspace files.
2. Gemini Web: Brainstorm, structure ideas, run the Google Drive "Ask Gemini" Cheat-Learn Active Practice Loop, and build writing and slide style guides.
3. Antigravity / Claude Code: Runs local and Google Drive sync (course_sync.py), generates Anki decks with Image Occlusion (anki_sync.py), and builds Zotero-synced Word (.docx) documents and PowerPoint (.pptx) decks on your PC with anti-AI formatting rules.

=== 2. FLAGSHIP: PAGE-INDEXED FORMULA SHEET CROSS-REFERENCE TAGGING ===
When an exam allows an official Formula Sheet (FS), never duplicate equations onto a Cheat Sheet. Instead, use Page-Indexed Cross-Reference Tagging:
- Tag derived or referenced equations with `(FS Pg. X)` pointing directly to the exact page on the official Formula Sheet.
- Tag facts, sign conventions, or definitions that are NOT on the Formula Sheet with `[MEM]` so the student knows what must be memorized.
- Choose the Cheat Sheet format that fits the exam rule:
  a) Print-Ready 2-Page Landscape: Dense two-sided physical crib sheet built for open-cheat-sheet exams.
  b) Standalone: Self-contained Cheat Sheet when no official Formula Sheet is provided.
  c) Digital-Only Portrait: Clean single-column reference designed for tablet or laptop review.

=== 3. ANKI + IMAGE OCCLUSION (anki_sync.py) ===
v0.7.0 includes local Anki deck generation and Image Occlusion support via `scripts/anki_sync.py`. This serves both engineering courses (free-body diagrams, circuit topologies, stress-strain curves, phase diagrams) and memorization-heavy degrees such as medicine, anatomy, pharmacology, and biology (labeled anatomical diagrams, pathways, histological slides). Cards stay grounded in synced `sources/` and `pages/`.

=== 4. GOOGLE DRIVE "ASK GEMINI" CHEAT-LEARN ACTIVE PRACTICE LOOP ===
Instead of passive rereading, students run a 5-step active practice loop inside Google Drive and Gemini Web:
1. Open Gemini Web and attach a synced lecture PDF from Google Drive using `+ Add from Drive`.
2. Prompt Gemini to generate a novel, principle-based problem grounded in that lecture PDF (not a verbatim homework copy).
3. Solve the problem using ONLY your `(FS Pg. X)` + `[MEM]` Cheat Sheet and the official Formula Sheet.
4. Refine prompts or fix misunderstandings in-place using Gemini's inline Edit pencil or `... -> Retry` instead of starting a bloated new thread.
5. Log any missing rule, unit trap, or `[MEM]` gap back into the Cheat Sheet so the next practice round closes it.

=== 5. ACADEMIC INTEGRITY: 3 STRICTNESS LEVELS & HONEST MODEL-ESCALATION ===
The Study Panel enforces three strictness levels anchored to `ELG/GNG5301` and `GNG 5301` standards:
- Level 1 (Open Study): Open exploration, concept checks, and study-aid generation from synced course materials.
- Level 2 (Research with Secondary Source Tracking): Tracks primary vs. secondary sources and checks full-text availability before citing.
- Level 3 (Locked Workspace): Blocks deliverable drafting and outputs a Hard-Stop Brick Banner if required full-text primary or secondary sources are missing from the workspace.

Strict Assessment & LTI Boundary: The sync pipeline never opens, scrapes, or automates graded quizzes, exams, surveys, Gradescope, Crowdmark, Mobius, WeBWorK, MyLab, Connect, WileyPLUS, or `/lti/` links. They are skipped and logged as `excluded_assessment`. Disabled inline PDF download buttons are respected.

Honest Model-Escalation Rule: Never guess or fabricate when a source is missing, a PDF is unreadable, or a task exceeds the current model's reliable context. Stop, state exactly which file, page, or capability is missing, and escalate cleanly (for example, from quick lookup to full-text verification or a stronger reasoning model) instead of filling gaps from memory.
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
