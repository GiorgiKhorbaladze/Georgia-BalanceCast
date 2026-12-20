# Instructions for Claude Code

Read AGENTS.md first. Key rules:
* Never invent data, dates or availability. Blank != zero. Preserve original values and labels.
* Do not commit raw source documents, secrets or non-public information.
* Feature branches + PRs only; no merge without ChatGPT QA of the exact HEAD and owner authorization.
* Keep docs consistent with implemented behaviour; mark proposals as proposals.
* Run `pytest` before pushing; live checks via `scripts/phase1a_audit.py`.
* Georgian text: "ელექტროენერგეტიკული სისტემა"; use hyphens, not em dashes.
