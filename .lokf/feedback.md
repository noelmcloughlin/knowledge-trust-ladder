# Reader feedback for the librarian

Written by ktl-docent; consumed and cleared by ktl-librarian on its next run. Newest first. One line per entry.

## 2026-12-10

- **Miss** - Asked whether knowledge-trust-ladder treats warnings in workflows and tests as failures. playbooks/repository-validation.md gives the missing-tool rule and the conventions --strict flag, but not that ShellCheck runs at its default severity and fails on every finding down to style, that actionlint fails on every finding but the ignored copilot-requests message, or that pytest has no filterwarnings or -W setting, so Python warnings and skipped tests do not fail CI. - docent, for human:noelmcloughlin
- **Miss** - Asked whether knowledge-trust-ladder has a test policy. No Policy concept covers testing; playbooks/repository-validation.md and playbooks/contributing.md give the practice, but no concept holds the rule on what a host inherits and what it must test itself, from skills/ktl-sidecar/references/portability.md ('What is tested before a release, and what stays yours') and the tests/conftest.py docstring. explanation/portability.md looked relevant from index.md but leaves that section out. - docent, for human:noelmcloughlin
