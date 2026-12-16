# Usability Test Script (`BSS-022` - `v0.7.0`)

Structured 5-student moderated think-aloud usability test script (`30-40 min` per participant) covering `v0.7.0` installation, course navigation, the Google Drive "Ask Gemini" Cheat-Learn practice loop, Cheat Sheet refinement, and tutorial discoverability.

## Participant Profile & Pre-Session Setup

### Target Participant Mix (`N = 5`)

Recruit 5 university students across two study profiles so both calculation-heavy and memorization-heavy workflows are tested:

- **3 Engineering / STEM students** (courses with official formula sheets, problem sets, and diagrams).
- **2 Memorization-heavy / Medical-style students** (anatomy, biology, pharmacology, nursing, or law courses requiring high-volume recall and labeled diagrams).

### Pre-Session Setup Checklist

- [ ] Confirm participant has a laptop with screen sharing enabled and a modern browser signed into Google Drive and Brightspace (or a prepared sample Brightspace TOC ZIP).
- [ ] Prepare a clean test directory or sandboxed profile so prior installs do not mask first-time friction.
- [ ] Open a blank observer log with timestamps, task completion codes, and severity tags (`P0-P3`).
- [ ] Remind the participant: this session tests the tool and documentation, not the student.
- [ ] **Think-aloud framing:** Ask the participant to narrate what they expect to happen before clicking, what confuses them, and where they look for next steps.
- [ ] **No leading hints:** Do not point to buttons, commands, or sections unless the participant is stuck for more than `90 seconds` (mark as `Assisted` if a hint is given).

---

## Moderated Session Script (`30-40 min`)

### Intro & Warm-Up (`3 min`)

> "Thanks for joining. Today we are testing Brightspace Study Sync v0.7.0. You will walk through four short tasks using the docs and interface while thinking out loud. There are no wrong answers; if something feels confusing or hidden, say so right away. Please share your screen when you are ready."

---

### Task 1: 10-Second Install, Menu-First Setup & Workspace Mode Choice (`8-10 min`)

**Goal:** Measure whether a student can run the 10-second install, navigate the minimal menu-first `/setup` flow, and choose between the 3 workspace modes without moderator help.

**Prompt to participant:**
> "Imagine you want to set up one of your current courses from Brightspace. Starting from `README.md` or `docs/SETUP_GUIDE.md`, install the tool, run `/setup` to see the menu-first status check, and choose one of the three workspace modes (`Local + Online (Hybrid)`, `Local Only (Private PC)`, or `Online Only (Browser & Drive)`) to set up your course."

**Observe & record:**
- Does the participant find the PowerShell/bash 10-second install command and the copy-ready `/setup` prompt quickly?
- Does the minimal menu-first `/setup` output make the next action clear without overwhelming terminal instructions?
- Ask: *"In your own words, what is the difference between Local + Online (Hybrid), Local Only (Private PC), and Online Only (Browser & Drive), and which one would you pick for this course?"*
- If they explore `Online Only (Browser & Drive)`, do they notice the 10 MB per-file Drive download limit and the ~200-click (~13 min) trade-off?
- Note any terminal friction, permission prompts, or unclear terminology.

---

### Task 2: Course-Tile Navigation & Source Verification (`6-8 min`)

**Goal:** Verify that students can locate downloaded course files, understand strictness levels, and see why graded items are excluded.

**Prompt to participant:**
> "Now open your synced course workspace (or the sample course tile). Find where your lecture PDFs and HTML pages live, check what strictness level is active, and verify what happened to any graded quizzes or external homework links."

**Observe & record:**
- Can the participant locate `sources/` and `pages/` without guessing?
- Can they identify the active strictness level (`Level 1`, `Level 2`, or `Level 3`) and explain what it restricts?
- Can they locate `excluded_assessment` entries (or confirm that graded quizzes, Crowdmark, Gradescope, or `/lti/` links were skipped)?

---

### Task 3: Google Drive "Ask Gemini" Cheat-Learn Practice Loop & Cheat Sheet Refinement (`10-12 min`)

**Goal:** Test the end-to-end active practice workflow: Drive PDF attachment, novel problem generation, solving solely with a `(FS Pg. X)` + `[MEM]` Cheat Sheet, in-place prompt refinement, and gap logging.

**Prompt to participant:**
> "You are preparing for an exam using the Google Drive 'Ask Gemini' Cheat-Learn loop. Attach a synced lecture PDF in Gemini Web using `+ Add from Drive`, ask it to generate a new principle-based problem from that lecture, and try solving it using only a `(FS Pg. X)` + `[MEM]` Cheat Sheet. If the first prompt or output is off, refine it using the inline Edit pencil or `... -> Retry`, then log one missing detail you noticed as a Cheat Sheet gap."

**Observe & record:**
- Does the participant find `+ Add from Drive` and attach the right PDF?
- Do they understand why equations are referenced with `(FS Pg. X)` instead of copied onto the Cheat Sheet, and what `[MEM]` marks?
- When adjusting the prompt or response, do they use the inline Edit pencil or `... -> Retry` rather than opening a brand-new chat?
- Can they identify a missing rule, unit trap, or `[MEM]` item and log it cleanly as a Cheat Sheet gap?

---

### Task 4: Interactive Tutorial & Studio Feedback (`5-7 min`)

**Goal:** Evaluate `docs/USER_GUIDE.md` clarity, Anki + Image Occlusion discoverability, and comprehension of the Honest Model-Escalation rule.

**Prompt to participant:**
> "Take a quick look through `docs/USER_GUIDE.md` and the Study Panel options. Suppose you wanted to turn labeled diagrams into flashcards, or you hit a situation where a required reading was missing. How would you handle each of those?"

**Observe & record:**
- Does the participant spot **Anki + Image Occlusion** (`anki_sync.py`) and recognize when to use it (especially memorization-heavy / medical-style students)?
- Ask: *"If the AI tells you a source is missing or a PDF cannot be read, what should happen next according to the docs?"* (Check comprehension of **Honest Model-Escalation** and the **Level 3** lock behavior.)
- Ask: *"Which section of `docs/USER_GUIDE.md` felt clearest, and which part made you pause?"*

---

## Post-Session Debrief Questions (`3-5 min`)

Ask these five short questions before ending the call:

1. Which step felt fastest or most intuitive?
2. Which step caused the most hesitation or required you to re-read instructions?
3. Would you actually use the `(FS Pg. X)` + `[MEM]` Cheat Sheet format for your next midterm? Why or why not?
4. For the Google Drive "Ask Gemini" loop, did attaching a lecture PDF and solving with only the Cheat Sheet feel realistic for your study habits?
5. If you could change one thing in `docs/USER_GUIDE.md` or the Study Panel before `v0.7.0` ships, what would it be?

---

## Scoring Rubric

### Task Completion Codes

| Code | Definition |
| :--- | :--- |
| **Success** | Completed the task independently without moderator hints. |
| **Assisted** | Completed the task after a moderator nudge (given after `> 90s` stuck or explicit request). |
| **Fail** | Could not complete the task, gave up, or hit a blocking error. |

### Issue Severity Scale (`P0-P3`)

| Severity | Meaning |
| :--- | :--- |
| **P0 (Blocker)** | Prevents installation, sync, or core workflow completion; no workaround found by participant. |
| **P1 (Major)** | Causes significant confusion, wrong action, or requires moderator assistance to recover. |
| **P2 (Minor)** | Temporary hesitation or wording friction; participant recovers independently. |
| **P3 (Cosmetic)** | Small visual, typo, or layout suggestion with no functional impact. |

---

## 5-Student Summary Table Template

Fill one row per participant after each session, then aggregate recurring `P0`/`P1` findings before finalizing `v0.7.0`.

| Participant ID | Study Profile (Eng / Med-Style) | Workspace Mode (`Local + Online` / `Local Only` / `Online Only`) | Task 1 (Install, `/setup` & Mode Choice) | Task 2 (Nav & Strictness) | Task 3 (Ask Gemini & Cheat Sheet) | Task 4 (Guide, Anki & Escalation) | Top Friction / Severity (`P0-P3`) | Notes & Quotes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `P1` | Engineering | | | | | | | |
| `P2` | Engineering | | | | | | | |
| `P3` | Engineering | | | | | | | |
| `P4` | Memorization / Med | | | | | | | |
| `P5` | Memorization / Med | | | | | | | |
