---
name: interactive-excel-walkthrough
description: Build synchronized before-and-after interactive Excel walkthrough workbook pairs (.xlsx) with a concept-only 0_START_HERE tab, gold/soft-yellow/red-border pedagogical cues, live F9 / Ctrl+Shift+F9 iterative refresh across all downstream sheets, pre-solve heatmaps, XML cached value preservation, and LibreOffice PDF-to-PNG QA.
argument_hint: "<topic or workbook_path>"
disable_model_invocation: true
allowed_tools: Bash, Read, Write, Edit
---

# Interactive Excel Walkthrough

Design learnable, self-guided Excel walkthrough workbooks (`.xlsx`) that teach engineering and quantitative models step by step across Microsoft Excel and LibreOffice Calc.

Check for an active course Style Card (`<course_dir>/style-guides/*.md`) first, or fall back to `skills/build-course-style/references/default-starter-style.md` for base spreadsheet restraint: native gridlines ON, plain `#000000` black text, zero prose note/source columns inside calculation tables, and zero em dashes or en dashes.

## 1. Matching Before-and-After Pair

Deliver **exactly two** synchronized `.xlsx` workbooks with identical instructions, visual formatting, conditional formatting, print setup, and cell coordinates:

1. **Unfilled (`0 / N checkpoints passed | Ready to begin`):** Starting seed formulas in gold cells are present, drag zones and formula-entry cells are ready for the learner, and checkpoint statuses show `To do` until completed.
2. **Solved (`N / N checkpoints passed | All complete!`):** Identical instructions, layout, and formatting with every step filled in, all checkpoints passing (`Pass`), and all converged cached formula `<v>` values saved cleanly.

Avoid generating redundant separate `Blank` or `Solutions` copies unless the user explicitly asks for them.

## 2. Big-Picture vs. Cell-by-Cell Separation

Keep high-level orientation strictly separated from cell-level formula steps:

- **`0_START_HERE` Tab (Concept and Navigation Only, Zero Cell References):**
  - Compact top progress strip (`0 / N checkpoints passed | Ready to begin` vs. `N / N checkpoints passed | All complete!`).
  - Color legend explaining the three pedagogical cell cues:
    - **Gold fill:** Pre-built starting formulas already provided as anchors.
    - **Soft-yellow fill:** Interactive drag zones or learner formula-entry ranges.
    - **Red-bordered cells:** Untouched anchor stop lines (never overwrite or drag across).
  - 1-minute iterative setup banner listing **Microsoft Excel** and **LibreOffice Calc** menu paths on **two separate rows** (Excel: `File > Options > Formulas > Enable iterative calculation`; LibreOffice Calc: `Tools > Options > LibreOffice Calc > Calculate > Iterations`).
  - Step-by-step roadmap table with native `Open ->` worksheet jump links and live `Pass` / `To do` status cells driven by the working tabs.
  - Zero specific cell coordinates (`B8`, `C12:F40`) on `0_START_HERE`.
- **Working Tabs (Cell-by-Cell Execution):**
  - Place a clean walkthrough instruction card right beside each data or solver table.
  - Add a high-contrast `<- Start` return button at the top of each working tab using **white fill (`#FFFFFF`) and dark accent text** so LibreOffice Calc's default blue hyperlink text stays legible.
  - Display live per-sheet checkpoints updating automatically as steps are completed.
  - Add local helper callouts right beside lower tables that scroll below Row 35 so the learner does not have to scroll back to Row 1 for guidance.

## 3. Pedagogy and Writing Rules

- **Blend physical meaning and spreadsheet action directly inside `Step X.Y`:** Do not use parenthetical step headers (like `Step 1.2 (Boundary Flux)`) or standalone `Why` labels. Explain why the step matters physically inside the step sentence itself.
- **Always preface cell references with `cell` or `cells`:** Write `gold cell B8`, `cells B8:AP128`, or `red-bordered cell B129`, never bare `B8` or `B8:AP128`.
- **Explain the fill handle once in full:** On the very first drag step in the workbook, explain how to grab and drag the bottom-right fill handle in full; on every later drag step, refer to it concisely as `the fill handle`.
- **End with a takeaway card:** Close the final working tab with a crisp `What you just discovered` takeaway card summarizing the engineering insight learned from the solved grid or plot.
- **Zero em dashes or en dashes:** Never use em dashes (`\u2014`) or en dashes (`\u2013`) anywhere in instruction cards, legends, banners, or takeaway cards.

## 4. Iterative Solvers and Pre-Solve Heatmaps

- **1-Step Live Animation Settings:** Configure iterative calculation to `Maximum Iterations = 1` (Microsoft Excel) and `Steps = 1` (LibreOffice Calc) with `Maximum Change = 0.0001` so pressing `F9` (Excel) or `Ctrl+Shift+F9` (LibreOffice Calc) animates one solver iteration at a time cleanly.
- **Explicit Refresh Cues Across ALL Downstream Sheets:** Put explicit `F9` (Excel) and `Ctrl+Shift+F9` (LibreOffice Calc) iteration cues on **every** downstream sheet that reads from the iterative solver sheet (not only on the solver sheet itself), so learners remember to recalculate downstream profiles, fluxes, and charts.
- **Pre-Solve Heatmap Setup:** Place the conditional-formatting color-scale heatmap setup step **immediately before** the iterative solve step so learners watch temperature, head, or saturation evolve visually on every `F9` step. Specify explicit Min/Mid/Max hex colors, decimal places, font size, row heights, column widths, and sheet zoom level in the build.

## 5. Dual Compatibility, XML Caching, and Visual QA

- **Native OOXML Hyperlinks Only:** Use native worksheet hyperlinks (`cell.hyperlink = "#'Sheet'!Cell"`) for `Open ->` and `<- Start` navigation links; never use `=HYPERLINK(...)` formula strings for internal tab jumps.
- **XML Cached `<v>` Preservation on Solved Workbooks:** `openpyxl` writes formulas without cached evaluation results and often leaves empty `<v/>` tags or strips iterative convergence. On `Solved N/N` workbooks, run Excel COM or inject exact converged numeric `<v>` values directly into the saved worksheet XML so formulas render cleanly before manual recalculation in LibreOffice Calc, viewers, and static readers.
- **LibreOffice PDF-to-PNG Visual QA Workflow:** Export every sheet via LibreOffice (`soffice --headless --convert-to pdf` then `pdftoppm -png`) and visually inspect rendered pages to verify zero `###` overflow, zero clipped instruction text, legible white-fill `<- Start` buttons, and clean chart placement before delivery.
- **Gotchas to Avoid:**
  - Never leave `<- Start` hyperlink text on dark-filled cells where LibreOffice turns visited or unvisited hyperlinks dark blue and unreadable.
  - Never omit `Maximum Change = 0.0001` or leave `Maximum Iterations` at Excel's default `100` when the walkthrough teaches step-by-step `F9` convergence.
  - Never skip `F9` / `Ctrl+Shift+F9` reminders on downstream summary or plotting tabs.
  - Keep generated walkthrough `.xlsx` files out of NotebookLM Sources (store under `<course_dir>/notes/study-sets/` or deliverables, not `sources/`).

## What to do next

Tell the student where both matching workbooks (`Unfilled` and `Solved`) were saved (`<course_dir>/notes/study-sets/` or their chosen deliverables folder) and remind them: open the `Unfilled` file first, turn on iterative calculation in Excel or LibreOffice Calc (listed on `0_START_HERE`), and press `F9` (`Ctrl+Shift+F9` in Calc) to step through the solver. Offer these copy-ready commands to paste as the first line of a new chat message:
- **Pair this spreadsheet with a Cheat Sheet or practice drill:** Paste `/study-sets`.
- **Generate flashcards or a quiz on NotebookLM's quota:** Paste `/notebook-studio flashcards`.
- **Customize spreadsheet styling to a sample workbook (optional):** Paste `/build-course-style`.
- **See all plugin features:** Paste `/features`.
