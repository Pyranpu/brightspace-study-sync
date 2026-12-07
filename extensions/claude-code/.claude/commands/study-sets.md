Generate local study materials under `notes/study-sets/` strictly from primary course files in `sources/` and `pages/` (Note: NotebookLM RPC flashcard/quiz generation is not available in Claude Code, so generate cleanly here in `local_only` mode):

1. Ask or infer the desired format (`anki` CSV, `drill`, `walkthrough`, or `cheatsheet`) and module/exam scope.
2. Read `COURSE_INDEX.md`, `notes/summaries/`, and matching primary sources under `sources/` / `pages/` (skip `excluded_assessment`).
3. Save output cleanly under `notes/study-sets/<slug>.csv` or `.md` using exact `local_path` citations (`Question,Answer,Source,Tags` for Anki CSV).
