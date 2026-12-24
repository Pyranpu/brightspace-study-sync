---
name: match-my-writing-style
description: Draft, edit, or review emails, technical reports, documentation, and presentation scripts in the user's authentic voice using a configurable Voice Card and formatting guardrails.
---

# Match My Writing Style

Use this skill whenever the user asks to draft, rewrite, or review prose (emails, technical reports, memos, READMEs, or speaker scripts) so the output matches their personal voice and formatting standards.

## Quick Customization

Replace the `<PLACEHOLDER>` tokens below with your own profile details:

- `<AUTHOR_NAME>`: Your name or persona label used for style attribution.
- `<VOICE_CARD_PATH>`: Path to your personal Voice Card markdown file (for example, `style/voice-card.md`).
- `<WRITING_SAMPLES_DIR>`: Directory containing 2 to 5 representative writing samples (emails, reports, or scripts).
- `<STYLE_PROFILE_NAME>`: Label for the active register (for example, `"Technical Engineering"`, `"Academic"`, or `"Concise Product"`).
- `<PREFERRED_REGISTER>`: Default tone and perspective (for example, `"Objective third-person for reports; direct first-person for emails"`).

## Core Formatting Guardrails

1. **Zero em-dashes or en-dashes:** Never use em-dashes (`--` or Unicode U+2014) or en-dashes (Unicode U+2013) as clause separators. Use commas, periods, semicolons, colons, or parentheses instead.
2. **Direct sentence structure:** Keep technical sentences concise (roughly 18 to 28 words) with one clear mechanism or outcome per sentence. Split multi-step causal chains across separate sentences.
3. **Avoid AI filler and formulaic contrasts:** Do not use filler openers ("It is worth noting that", "In today's fast-paced world", "In summary") or contrasting formulas ("It's not about X, it's about Y").
4. **No forced list padding:** Only include bullet items that carry distinct, useful information. Never pad lists to reach a fixed count.
5. **Apply silently:** Follow all style rules automatically without printing compliance checklists or self-assessments in the final draft.

## Workflow

1. **Load style context:** Read `<VOICE_CARD_PATH>` and inspect relevant samples in `<WRITING_SAMPLES_DIR>` for the target channel (email, report, README, or speaker script).
2. **Match channel register:**
   - **Reports and documentation:** Follow `<PREFERRED_REGISTER>`, prioritize mechanism-first explanations, and preserve existing headings and citations.
   - **Emails and messages:** Keep paragraphs to 1 to 2 sentences, lead with the action or question, and omit unnecessary preamble.
   - **Presentation scripts:** Use short, breath-paced lines separated by blank lines for spoken delivery.
3. **Final pass:** Verify the draft contains zero em-dashes, zero en-dashes, and no unverified claims before returning it to the user.
