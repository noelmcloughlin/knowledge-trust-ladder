---
type: Explanation
id: https://w3id.org/ktl/knowledge/explanation/why-a-distribution-repository
title: Why the skills live in their own repository
description: "Why the six skills are published from one installable repository: four install routes plus Microsoft 365 Copilot for the docent, one tag for all of them, one changelog, a bundle of its own that the docent answers from, and the repository's rename."
genre: explanation
resource: docs/install.md
sources:
  - resource: docs/install.md
  - resource: docs/architecture.md
  - resource: .claude-plugin/marketplace.json
  - resource: docs/m365.md
  - resource: .claude-plugin/plugin.json
  - resource: CHANGELOG.md
    id: changelog-daily-sync
    excerpt: Each host checks for a new release once a day, by itself.
  - resource: src/ktl/README.md
    id: ktl-readme.md
    excerpt: The package has no dependencies and needs Python 3.9 or later.
generated:
  by: process:ktl-librarian
  at: "2026-12-10T11:39:14Z"
  revision: "sha256:c6bba5bcc0f17fcf06f1040d12812a8e0f786b6fb5a26d733604561ae670a53b"
status: draft
references:
  - https://w3id.org/ktl/knowledge/references/gh-skill-cli
  - https://w3id.org/ktl/knowledge/references/open-skills-cli
  - https://w3id.org/ktl/knowledge/policies/versioning
  - https://w3id.org/ktl/knowledge/playbooks/docent-in-m365-copilot
verified:
  - by: process:ktl-librarian
    at: "2026-12-07T17:02:16Z"
---

# Overview

The skills are installed from this repository rather than copied into each project that uses them. The optional fifth and sixth skills, `ktl-prose` and `ktl-website`, install the same way. There are four routes to the same set:

- the `ktl` package on PyPI, which has no dependencies and needs Python 3.9 or later.[^ktl-readme.md] The install page gives one line for each agent. With no `--agent`, `uvx ktl skills install --scope user` installs for GitHub Copilot, the default. Adding `--agent claude-code` or `--agent codex` names another agent, and `--dest` takes any other agent's folder. To install one skill, add `--skill`. To update the skills for all three agents at once, `uvx ktl@latest skills update` replaces the KTL skills in each folder that Claude Code, Codex or GitHub Copilot reads, in the home folder and in the repository the reader is in. Without uv, `pipx run ktl` takes the place of `uvx ktl` and `pipx run --no-cache ktl` that of `uvx ktl@latest`, and pip works inside a virtual environment;
- the GitHub CLI (`gh skill install noelmcloughlin/knowledge-trust-ladder --all --scope user`, or a skill's name in place of `--all` to install only that one). `gh skill` knows many more agents by name. At a terminal it asks which to install for. Run by a script or an agent, it installs for GitHub Copilot unless `--agent` names another. The repository contract keeps every tracked `SKILL.md` under `skills/ktl-*/`, so `--all` installs the ktl- skills only;
- the Open Skills CLI (`npx skills add noelmcloughlin/knowledge-trust-ladder --global --skill <skill>`);
- a Claude Code plugin that bundles all six (`/plugin marketplace add noelmcloughlin/knowledge-trust-ladder`, then `/plugin install knowledge-trust-ladder@knowledge-trust-ladder`), declared by `.claude-plugin/plugin.json` and `marketplace.json`.

A user install keeps the instructions an agent follows under the user's control. The scheduled librarian run installs `ktl-librarian` from the `ktl` package that `.lokf/pyproject.toml` pins before it starts. A team that wants every member on one version installs into the repository instead: it leaves out `--global`, or passes `--scope project`, and commits the `skills-lock.json` that `npx skills` writes.

All six skills are released together under one `vMAJOR.MINOR.PATCH` tag with one `CHANGELOG.md`, so a set pinned to one tag agrees with itself. To pin it from PyPI, write the package version, which is the tag without its `v`, after the package name (`uvx ktl@X.Y.Z`). With the GitHub CLI, append the tag to the skill name (`ktl-docent@v0.16.0`) or pass `--pin`. A repository with a sidecar pins the `ktl` package once in `.lokf/pyproject.toml`, and its sync, which now runs each day, moves the pin.[^changelog-daily-sync] `docs/install.md` carries the commands, the pinning rule, and what each skill needs on the machine.

The repository also carries its own bundle, kept by its own skills, so a reader can install the docent anywhere and ask about this project. The docent answers from this repository's `.lokf/`, saying how far each answer has been checked. Microsoft 365 Copilot is a fifth route for the docent alone. Once the repository's `KNOWLEDGE_M365_ENABLED` variable is `true`, each release that changes the bundle carries the docent as a zip with a snapshot of the bundle inside, to upload to a declarative agent ([The docent in Microsoft 365 Copilot](../playbooks/docent-in-m365-copilot.md)).

The repository was renamed, and GitHub redirects the old clone and `npx skills add` paths, as `CHANGELOG.md` records. The skills themselves took the `ktl-` prefix. `CHANGELOG.md` lists their old names, and says that a host upgrading from a release before the prefix removes the old copies.

[^changelog-daily-sync]: CHANGELOG.md, 0.70.3, Changed
[^ktl-readme.md]: src/ktl/README.md, the paragraph after the title
