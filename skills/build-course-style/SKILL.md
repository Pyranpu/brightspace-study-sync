---
name: build-course-style
description: Drop in a past assignment, rubric, slide deck, or sample report so future study notes, slides, figures, Word docs, and Excel sheets match your writing voice and layout, while keeping existing .docx drafts protected with format-only edits and diff checks.
argument_hint: "<sample file path>"
allowed_tools: Bash, Read, Write, Edit
---

# Build Course Style

Use this skill before generating study materials whenever you want your outputs to match how you write and format coursework. Drop in a past lab report, assignment rubric, slide deck, or sample spreadsheet from `<course_dir>/sources/` (or any file you share), and this skill turns those habits into a reusable Style Card inside `<course_dir>/style-guides/` so future notes, slides, figures, Word docs, and Excel sheets stay consistent.

> **Optional Style Customization:** Running `/build-course-style` is optional and never blocks quick flashcards or cheat sheets. When no custom style files or course rubrics exist yet, skills automatically apply [default-starter-style.md](references/default-starter-style.md), which covers prose, figures, spreadsheets, slides, typography, and flashcards using the 5-area Anti-AI Reference Pack.
>
> **Optional Personal Voice Card (`voice_card.md`):** For automatic Transparent Style Score checks in the Study Panel, students can keep a gitignored personal voice card at `.brightspace-sync/voice_card.md` (global) or `<course_dir>/style-guides/voice_card.md` (per-course override). Public defaults stay 100% school-neutral and personal rules never enter Git.

## Guardrails

- **Format-Only Mode is ON by Default:** When formatting or revising an existing `.docx` draft (especially a group report), preserve 100% of teammates' wording, headings, arguments, and citations. Only adjust prose if the user explicitly asks to edit text.
- **Mandatory Post-Edit Diff Check:** After every `.docx` edit or formatting pass, run `scripts/diff_docx.py` and report exact `Unchanged`, `Modified`, `Added`, and `Removed` paragraph counts.
- **Keep Style Guides Out of NotebookLM Sources:** Never upload `<course_dir>/style-guides/` or `<course_dir>/AGENTS.md` to NotebookLM Sources. Reference them locally via `<course_dir>/AGENTS.md` and summarize key constraints in `notebooklm_custom_instructions.txt`.

## Step 1: Locate Course Rubrics and Exemplars

Scan `<course_dir>/sources/` (especially `00-Course-Info/`, `03-Assignments-Projects/`, `04-Readings-References/`) and `<course_dir>/pages/`, or inspect any sample assignment, lab report, slide deck, or spreadsheet the student shares for:
- Assignment instructions, formatting rubrics, and grading sheets
- Sample reports, lab templates, slide decks, spreadsheets, or citation guidelines

Read only the relevant sections needed to capture voice, structural, typographic, figure/table, citation, and grading rules.

## Step 2: Generate the Style Card

Create `<course_dir>/style-guides/<style-id>.md` using [sample-report-style.md](examples/sample-report-style.md) as a structural guide. Document concrete, verifiable specifications:
- **Voice & Writing Tone:** Sentence length, perspective (first-person walkthrough vs. third-person formal report), level of technical detail, and formatting preferences across notes, slides, figures, and spreadsheets.
- **Page & Section Architecture:** Orientation (Portrait vs. Landscape for wide appendices), page size in dxa, margins, header/footer rules, and page numbering restarts (suppressed cover, Roman front matter, Arabic body).
- **Typography & Styles (`word/styles.xml`):** Exact font family, point sizes (`sz` in half-points), line spacing, alignment, indentation, and heading numbering hierarchy (`Heading1`, `Heading2`, `Caption`, `Table`, `References`).
- **Table & Figure Conventions:** Border weights, header shading hex color, `<w:tblHeader/>`, `<w:cantSplit/>`, caption placement (`keepNext` on table captions), and figure numbering and axis/unit rules.
- **Citation & Section Requirements:** Required sections (e.g., Executive Summary, Methodology, Contribution/Disclosure appendix), citation style (IEEE, APA 7th, ASCE, etc.), and rubric-specific constraints.

### University Brand Compliance Checklist (Optional, School-Neutral)

When a course, department, or institution supplies official brand guidelines, verify these four items inside the course Style Card (keep all school names and hex codes in the student's gitignored course folder, never in public defaults):
- [ ] **Logo Clear Space:** Minimum margin around the institutional mark matches the guideline ratio (typically 1x cap-height or emblem width on all four sides) with zero stretching, recoloring, or overlap.
- [ ] **Primary / Secondary Hex Tokens:** Exact brand hex codes are recorded as named tokens (primary accent, secondary neutral, dark ink, subtle tint) with no ad-hoc eye-dropped approximations.
- [ ] **Typography Fallback Pair:** Official display/body fonts are paired with safe Office fallbacks (`Arial`, `Times New Roman`) so `.docx` and `.pptx` renders stay stable on machines without licensed fonts.
- [ ] **WCAG Contrast (>= 4.5:1):** Body text, headings, slide callouts, and table headers meet a minimum `4.5:1` contrast ratio against their background in both digital and grayscale print output.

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

## What to do next

Tell the student where their new Style Card was saved (`<course_dir>/style-guides/<style-id>.md`) and offer these copy-ready commands to paste as the first line of a new chat message:
- **Use your new style for Cheat Sheets or drills:** Paste `/study-sets`.
- **Use your new style in NotebookLM Studio:** Paste `/notebook-studio flashcards` or `/notebook-studio report`.
- **Push updated rules to NotebookLM Configure Chat:** Paste `/course-cloud-sync`.
- **Check your Style Score visually:** Ask `"Open the Study Sources panel"` or visit `http://127.0.0.1:9495`.
