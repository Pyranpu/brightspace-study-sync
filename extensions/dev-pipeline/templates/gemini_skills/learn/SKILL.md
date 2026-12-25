---
name: learn
description: Capture user corrections, recurring setup fixes, and verified project conventions into durable rules, skills, or lesson notes so future sessions avoid repeating the same mistakes.
---

# Learn (Self-Improvement & Lesson Capture)

Use this skill when the user corrects an agent behavior, resolves a tricky environment or tooling issue, or asks to persist a workflow rule for future tasks.

## Quick Customization

Replace the `<PLACEHOLDER>` tokens below before installing this skill into your local skills directory:

- `<PROJECT_SCOPE>`: Name of your repository or `"global"` for cross-project lessons.
- `<LOCAL_RULES_PATH>`: Path to your persistent rules file (for example, `~/.gemini/config/rules/AGENTS.md` or `<WORKSPACE_ROOT>/.agents/rules/lessons.md`).
- `<KNOWLEDGE_BASE_DIR>`: Directory where detailed lesson notes or troubleshooting logs are stored (for example, `<WORKSPACE_ROOT>/docs/lessons`).
- `<SKILL_INSTALL_DIR>`: Target directory for reusable skills (for example, `~/.gemini/config/skills`).

## When to Trigger

- The user explicitly corrects an approach, command, or style choice.
- A multi-step setup or debugging session uncovers a non-obvious root cause (OS quirk, CLI flag, auth flow, or build constraint).
- The user runs `/learn` or asks to "remember this for next time."

## Workflow

1. **Identify the durable takeaway:** Distill the correction or fix into a single, verifiable rule or procedure. Include the exact symptom, root cause, and working command or pattern.
2. **Choose the right destination:**
   - **Short invariant (< 10 lines):** Add to `<LOCAL_RULES_PATH>` under `<PROJECT_SCOPE>`.
   - **Detailed troubleshooting or reference note:** Save a concise markdown note in `<KNOWLEDGE_BASE_DIR>/<topic-slug>.md`.
   - **Repeatable multi-step workflow:** Package or update a `SKILL.md` inside `<SKILL_INSTALL_DIR>/<skill-name>/SKILL.md`.
3. **Check for duplicates:** Search `<LOCAL_RULES_PATH>` and `<KNOWLEDGE_BASE_DIR>` first and update an existing entry rather than appending conflicting rules.
4. **Verify formatting:** Keep rules concise, use plain ASCII punctuation (zero em-dashes or en-dashes), and avoid hardcoding temporary tokens or machine-specific secrets.
5. **Confirm with the user:** Report the exact file path updated and summarize the rule in 1 to 2 sentences.
