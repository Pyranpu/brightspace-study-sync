---
name: build-course-style
description: Extract formatting rules, section architectures, and submission checklists from course rubrics and sample reports into reusable Style Cards and workflow guides, while enforcing format-only protection and diff_docx.py checks on existing .docx drafts.
---

# Build Course Style

Use this skill to turn a synced course's rubrics, guidelines, and sample reports into a reusable formatting Style Card, an optional workflow guide, and an optional reference `.docx` template inside `<course_dir>/style-guides/`.

> **Built-In Starter Style:** When a user has not added custom local style files or course rubrics yet, apply [default-starter-style.md](references/default-starter-style.md) as the default starter style.

## Guardrails

- **Format-Only Mode is ON by Default:** When formatting or revising an existing `.docx` draft (especially a group report), preserve 100% of teammates' wording, headings, arguments, and citations. Only adjust prose if the user explicitly asks to edit text.
- **Mandatory Post-Edit Diff Check:** After every `.docx` edit or formatting pass, run `scripts/diff_docx.py` and report exact `Unchanged`, `Modified`, `Added`, and `Removed` paragraph counts.
- **Keep Style Guides Out of NotebookLM Sources:** Never upload `<course_dir>/style-guides/` or `<course_dir>/AGENTS.md` to NotebookLM Sources. Reference them locally via `<course_dir>/AGENTS.md` and summarize key constraints in `notebooklm_custom_instructions.txt`.

## Step 1: Locate Course Rubrics and Exemplars

Scan `<course_dir>/sources/` (especially `00-Course-Info/`, `03-Assignments-Projects/`, `04-Readings-References/`) and `<course_dir>/pages/` for:
- Assignment instructions, formatting rubrics, and grading sheets
- Sample reports, lab templates, or citation/style guidelines

Read only the relevant sections needed to capture structural, typographic, citation, and grading rules.

## Step 2: Generate the Style Card

Create `<course_dir>/style-guides/<style-id>.md` using [sample-report-style.md](examples/sample-report-style.md) as a structural guide. Document concrete, verifiable specifications:
- **Page & Section Architecture:** Orientation (Portrait vs. Landscape for wide appendices), page size in dxa, margins, header/footer rules, and page numbering restarts (suppressed cover, Roman front matter, Arabic body).
- **Typography & Styles (`word/styles.xml`):** Exact font family, point sizes (`sz` in half-points), line spacing, alignment, indentation, and heading numbering hierarchy (`Heading1`, `Heading2`, `Caption`, `Table`, `References`).
- **Table & Figure Conventions:** Border weights, header shading hex color, `<w:tblHeader/>`, `<w:cantSplit/>`, caption placement (`keepNext` on table captions), and figure numbering.
- **Citation & Section Requirements:** Required sections (e.g., Executive Summary, Methodology, Contribution/Disclosure appendix), citation style (IEEE, APA 7th, ASCE, etc.), and rubric-specific constraints.

## Step 3: Optional Workflow Guide & Reference `.docx` Template

If the course includes multi-stage deliverables (such as literature reviews, lab sequences, or design reports):
1. Create `<course_dir>/style-guides/<course>-workflow.md` capturing stage-by-stage tool routing (e.g., primary literature queries via locked `notebooklm` MCP, local calculations/drafting in Antigravity), required tables or logs, and pre-submission checks.
2. Optionally build `<course_dir>/style-guides/<style-id>.docx` following strict OOXML hygiene:
   - Write all XML parts in UTF-8 **without** a UTF-8 BOM (`EF BB BF` breaks Word's OPC loader).
   - Use forward-slash `/` ZIP entry paths (`word/document.xml`), never `\`.
   - Enforce OOXML child order: `w:pPr`, `w:rPr`, `w:tblPr`, `w:trPr`, and `w:tcPr` must be child `0` of their parent; `w:pStyle` must be child `0` of `w:pPr`; `w:sectPr` must be the last child of `w:pPr`.
   - Define `Normal`, `Heading1`, `Heading2`, `Caption`, `Table`, and `Footer` in `word/styles.xml` rather than relying on ad-hoc direct overrides.

## Step 4: Link in Course `AGENTS.md`

Append a concise pointer in `<course_dir>/AGENTS.md` listing:
- The active Style Card path (`style-guides/<style-id>.md`) and optional workflow path
- Reminder that format-only mode is default for existing `.docx` drafts and `diff_docx.py` is mandatory after `.docx` edits

*(Do NOT modify `course_config.json` or `manifest.json` to mark style guides as primary NotebookLM sources.)*

## Step 5: Mandatory `.docx` Diff Verification (When Editing Drafts)

Whenever you create a formatted version from an existing `.docx` draft, run:

```bash
python ~/.gemini/config/plugins/brightspace-study-sync/scripts/diff_docx.py "<original.docx>" "<revised.docx>" --html-out "<course_dir>/notes/docx_diff.html"
```

Report the printed summary (`Original`, `Revised`, `Unchanged`, `Modified`, `Added`, `Removed`) directly to the user. In format-only mode, `Modified`, `Added`, and `Removed` should be `0` unless explicit text fixes were approved.
