# Agents and workflow

Two AI workstreams only:
* **Claude Code** - implementation, tests, documentation, defect resolution, deployment preparation.
* **ChatGPT** - architecture decisions, requirements, independent code review, acceptance testing, release recommendation.
The Project Owner makes strategic decisions.

Workflow: tracking Issue -> sub-Issues -> feature branch -> PR (scope, linked issue, implementation summary,
test results, data validation results, known limitations, acceptance criteria, exact HEAD SHA) -> QA on exact
HEAD -> re-review on any change -> authorized merge. No self-approval.

Escalate: architecture, confidentiality, licensing, methodology decisions.
