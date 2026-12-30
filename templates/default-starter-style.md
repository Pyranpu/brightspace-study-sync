# Default Starter Style Guide

Use this starter guide whenever no custom Style Card (`style-guides/*.md`) or personal style plugin is active. It covers all five academic deliverable areas (text, figures, spreadsheets, slides, and typography) plus flashcards, grounded in our 5-area Anti-AI Reference Pack.

## 1. Text / Prose (Notes, Summaries, and Reports)
- **Voice:** Direct, clear, mechanism-first writing in plain English. Use third-person objective prose for formal technical notes and reports, and concise first-person phrasing for walkthroughs.
- **Sentence Length:** Keep prose sentences around 18 to 28 words. State one mechanism, step, or outcome per sentence, and split multi-step causal chains across two clean sentences.
- **Punctuation:** Never use em dashes or en dashes as clause separators. Use commas, periods, semicolons, colons, or parentheses instead.
- **Concrete Grounding:** State physical quantities, assumptions, and course conditions explicitly instead of vague summary filler.

## 2. Figures / Charts (Lab Plots, Data Visuals, and Diagrams)
- **Clear Axes and Units:** Label every horizontal and vertical axis with the quantity name and physical unit in brackets or parentheses (for example, `Time (s)` or `Stress [kPa]`).
- **Colorblind-Safe Palettes & High Contrast:** Ban adjacent warm hues (such as orange and amber) in multi-state plots. Default to high-contrast, colorblind-safe progressions (`#005A9C` Cobalt Blue, `#009E73` Teal-Green, `#B2182B` Crimson) with neutral dark gray (`#555555`) open/filled scatter markers and distinct line styles (`solid`, `dashed`, `dash-dot`) so grayscale prints remain readable.
- **1:1 Layout Profiles & Coupled Primitive Scaling:** Separate `single_column` (`80-85 mm`), `full_width` (`170-180 mm`), and `16:9` slide canvases as distinct 1:1 layout profiles at `300-600 DPI`. Couple all non-text primitives (curve stroke weights, dash/dot spacing, scatter marker sizes and edge weights, axis/border/grid weights, and legend swatch length) jointly to font size and DPI so raster exports match vector PDFs at 100% print scale without hairline curves or speck-sized markers.
- **100% Print-Scale & Embed Parity QA:** Lock embedded figure widths in Word or LaTeX within `<= 5%` of their native target column or page width (avoiding post-hoc shrinking) and inspect exported PDF pages at 100% print scale to verify that text, curves, dashes, and markers all remain legible.
- **High Data-Ink Ratio:** Keep gridlines light, place legends cleanly outside curves and reference lines, and remove decorative 3D effects, drop shadows, gradient fills, and chartjunk.
- **Direct Takeaways:** Give each figure a clear caption stating what is plotted and why the pattern matters.

## 3. Excel / Spreadsheets (Engineering Calculations and Lab Workbooks)
- **Three-Zone Separation:** Keep raw inputs, intermediate calculations, and final outputs clearly separated (never bury magic numbers inside formulas).
- **Consistent Formulas:** Use uniform formulas across columns and rows so ranges copy cleanly without manual overrides or one-off cell edits.
- **Explicit Units and Checks:** Put units in their own dedicated header or column, keep text clean black on native gridlines with light header shading, and include built-in sum, balance, or boundary checks.
- **Clean Layout:** Avoid wide prose note columns inside calculation sheets; keep formulas verifiable at a glance.

## 4. Slides (Presentations and Tutorial Decks)
- **Assertion-Evidence Titles:** Write full-sentence takeaway titles that state the main finding of the slide (for example, `Effective stress drops linearly as pore pressure rises`) paired directly with visual evidence (plot, diagram, or worked step).
- **Divisions-of-Two Grid (2 to 64):** Align titles, figures, captions, and visual blocks to a clean divisions-of-two grid (2, 4, 8, 16, 32, or 64 subdivisions across the slide canvas) so edges line up predictably across decks without ad-hoc nudging.
- **Generous Whitespace & Restraint:** Give charts, equations, and short labels room to breathe; never crowd a slide with dense bullet walls or multi-clause paragraphs. Use crisp black or white keylines instead of heavy drop shadows, and apply accent bars sparingly with 1.5 to 2 x-height breathing room between bar and adjacent text.
- **Clean Visual Hierarchy:** Keep decorative borders, rounded shadow cards, and competing accent stripes off slides. Put spoken explanations in presenter notes rather than pasting scripts onto the slide canvas.

## 5. Text Formatting / Typography (Documents and Notes)
- **Dual-Typeface Pairing & Office Fallbacks:** Pair one clean sans-serif display/heading face with one legible body face (never more than two families per document). Declare universally available Office fallbacks (`Arial` for sans-serif, `Times New Roman` for serif) so `.docx` and `.pptx` files paginate identically across Windows, macOS, and Linux.
- **Clear Heading Hierarchy:** Use true document styles (`Heading 1`, `Heading 2`, `Normal`, `Caption`) with consistent sizing, spacing before/after paragraphs, and Title Case headings instead of manual bold-line hacks.
- **Divisions-of-Two Spacing & Keylines:** Build margins, gutters, and block proportions on a repeatable divisions-of-two scale (2 to 64). Separate sections with thin black or white keylines, and keep any accent bar sparing with 1.5 to 2 x-height clearance around neighboring lines or labels.
- **Readable Line Spacing and Length:** Use comfortable line spacing (`1.15` to `1.3` for body text) and readable margins so paragraphs scan cleanly without cramped walls of text.
- **Proper Typographic Marks:** Use curly quotation marks, proper minus signs (`-` or Unicode minus in equations), and standard hyphens/parentheses; avoid underlining text for emphasis (reserve bold or italics for selective emphasis).
- **Automated Visual & Whitespace QA:** Run `scripts/check_docx_visual_qa.py` (`--columns 1` for single-column reports, `--columns 2` for two-column papers and cheat sheets) on exported PDFs/DOCXs to catch trailing whitespace gaps and lopsided columns, and pair it with a 100% print-scale inspection of embedded figures (`<= 5%` width/DPI parity) before finalizing.

## 6. Flashcards (NotebookLM-First + Anki Fallback)
Route flashcards to **NotebookLM** (`/notebook-studio`) by default so generation runs on NotebookLM's separate compute quota. Only suggest Anki (`/study-sets`) if NotebookLM sync hits trouble and flashcards are still needed, if the active session runs on Claude, or if the student explicitly asks for an Anki deck.

Apply these rules across both NotebookLM Studio cards and Anki exports:
- **One Idea Per Card:** Test one atomic fact, definition, equation, or mechanism per card. Never pack multi-paragraph lectures onto a single card.
- **Scannable Bullets Over Long Prose:** Use short bullet points (5 to 12 words each) on card backs when listing steps, conditions, or comparisons instead of long prose paragraphs.
- **Direct Recall Prompts:** Write sharp, specific front-of-card questions ("What physical effect happens when X increases?") instead of vague prompts ("Discuss the significance of X").
- **Zero Filler or Padding:** Omit throat-clearing openers ("In summary", "It is important to note"), robotic contrasts, and repetitive rewording of the question on the back of the card.
- **Self-Contained Context:** Name the course, system, or equation on the card front so prompts never depend on surrounding cards or deck titles.
- **No Cloze Overload or Binary Traps:** Limit cloze cards to one targeted blank per prompt, and replace yes-or-no questions with mechanism prompts starting with "What", "Why", or "How".
- **Explicit Variables and Units:** Define every symbol and specify required physical units on both the prompt and the answer when testing formulas or thresholds.

## 7. Hard Anti-AI Bans & 5-Area Anti-AI Reference Pack
- **Banned Templates:** Never use "It's not about X, it's about Y", "Not just X, it's Y", "Rather than X, Y", "Less X, more Y", or three-fragment staccato punchlines.
- **Banned Buzzwords:** Never use delve, dive into, unpack, harness, leverage, elevate, unleash, embark, unlock, unveil, navigate, foster, spearhead, revolutionize, streamline, optimize, underscore, showcase, remark, aim to explore, tapestry, landscape, paradigm, synergy, ecosystem, multifaceted, robust, cutting-edge, future-ready, game-changer, double-edged sword, unsung hero, secret weapon, testament, nuanced, seamless, holistic, transformative, intricate, vibrant, bustling, furthermore, moreover, ultimately.
- **Zero Em Dashes:** Never use em dashes or en dashes as clause separators anywhere.
- **Source Grounding:** Tie every claim, number, and citation to an active Notebook source or verified course file. Flag missing or paywalled sources explicitly instead of guessing.

### 5-Area Anti-AI Reference Pack
- **Text / Prose:** [Wikipedia: Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing) and [Digital.gov Plain Language Guide](https://digital.gov/guides/plain-language)
- **Figures / Charts:** [Fundamentals of Data Visualization](https://clauswilke.com/dataviz/) (Claus O. Wilke) and [Data Visualization: A Practical Introduction](https://socviz.co/) (Kieran Healy)
- **Excel / Spreadsheets:** [FAST Standard](https://fast-standard.org/) and [ICAEW 20 Principles for Good Spreadsheet Practice (2024 Edition)](https://www.icaew.com/technical/technology/excel-community/20-principles-for-good-spreadsheet-practice-2024-edition)
- **Slides:** [Assertion-Evidence Approach](https://www.assertion-evidence.com/) (Michael Alley) and [Presentation Zen Tips](https://www.garrreynolds.com/preso-tips) (Garr Reynolds)
- **Text Formatting / Typography:** [Butterick's Practical Typography](https://practicaltypography.com/) (Matthew Butterick)
