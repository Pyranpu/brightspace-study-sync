# Style Card: `technical-engineering-report`

Use for structured engineering, lab, and design reports requiring formal section numbering, numbered tables/figures, and wide landscape appendices.

## Page & Section Architecture

| Section | Orientation | Margins (dxa) | Page Numbering | Contents |
| :--- | :--- | :--- | :--- | :--- |
| Cover | Portrait (`12240 x 15840`) | `top/bottom=1440`, `left/right=1440` | Suppressed (`titlePg`) | Course code and title, report title, group/author block, instructor, submission date |
| Front Matter | Portrait | Same | Lowercase Roman starting at `ii` | `Executive Summary` (concise prose), `Table of Contents`, `List of Figures`, `List of Tables` |
| Main Body | Portrait | Same | Arabic starting at `1` | Auto-numbered `Heading1` (`1.`, `2.`) and `Heading2` (`1.1.`, `1.2.`), unnumbered `References` |
| Wide Appendices | Landscape (`15840 x 12240`) | Same | Continuous Arabic | `Appendix A: Raw Data`, `Appendix B: Calculation Sheets` |

## Typography & Styles (`word/styles.xml`)

- **`Normal`:** Times New Roman or Calibri `11 pt` (`sz=22`) or `12 pt` (`sz=24`), justified (`jc=both`), black (`000000`), `1.15` line spacing (`line=276`), `after=120`.
- **`Heading1`:** `15 pt` (`sz=30`) or `16 pt` (`sz=32`), Bold, Black, `before=320, after=80`, left-aligned, auto-numbered (`1.`, `2.`); suppress numbering (`numId=0`) on `References` and Appendices.
- **`Heading2`:** Based on `Heading1`, Bold (`13 pt`, `sz=26`), left-aligned (`ind left=0`), auto-numbered `1.1.`, Title Case.
- **`Caption` / `Table`:** `10 pt` (`sz=20`), Italic, Black, `after=160, line=240`, left-aligned (`Table` includes `keepNext` so table captions remain attached to the table below).
- **References:** Consistent course standard (e.g., IEEE numbered `[1]` or APA 7th hanging indent `left=640, hanging=640`).

## Table & Figure Styling

- Borders: `single`, `sz="4"`, `color="auto"` on top, bottom, left, right, insideH, insideV.
- Header Row Shading: `#E8E8E8` (`val="clear"`), bold text, `vAlign="center"`, `<w:tblHeader/>` enabled for multi-page header repeat.
- Key-Value Summary Tables: left column shaded `#E8E8E8` bold left-aligned; right column unshaded left-aligned.
- Row Protection: `<w:cantSplit/>` on every `<w:tr>` so rows never split mid-cell across pages.
- Wide Appendix Tables: `10 pt` (`sz=20`) text in Landscape (`15840 x 12240`).
