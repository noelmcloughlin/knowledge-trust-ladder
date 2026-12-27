---
type: Playbook
id: https://w3id.org/ktl/knowledge/playbooks/ktl-command
title: The ktl command
description: How the ktl package from PyPI installs and updates the six skills for an agent (ktl skills install, update, status, path) and sets the GitHub variables, secrets, Environments and rulesets their workflows need (ktl gh plan, apply, secrets, enable, prune, check), from each skill's repository-settings.json catalogue.
genre: how-to
resource: src/ktl/README.md
sources:
  - resource: src/ktl/README.md
    id: ktl-readme.md
    excerpt: The package has no dependencies and needs Python 3.11 or later.
  - resource: skills/ktl-sidecar/references/repository-settings.md
    id: repository-settings.md
    excerpt: It never loosens.
  - resource: docs/releasing.md
    id: docs-releasing.md
    excerpt: Required reviewers on it wait until releases have downstream users
  - resource: src/ktl
  - resource: skills/ktl-sidecar/references/repository-settings.json
    id: settings-run-records-ruleset
    excerpt: The branch holds the librarian's run records, which do not reach the default branch, so nobody can delete it or rewrite its history. The librarian's job still adds each record as a commit.
  - resource: skills/ktl-sidecar/references/repository-settings.json
    id: settings-librarian-day
    excerpt: The weekday a scheduled librarian run goes ahead. Unset, the repository's ID picks one, so repositories that share an agent account run on different days.
  - resource: skills/ktl-website/references/repository-settings.json
  - resource: .github/repository-settings.json
    id: repository-settings.json
    excerpt: A pushed tag runs its own copy of pypi.yml, so a required reviewer is the one check it cannot drop.
  - resource: pyproject.toml
  - resource: alias
  - resource: tests/test_gh.py
  - resource: CHANGELOG.md
relatedTo:
  - https://w3id.org/ktl/knowledge/playbooks/ktl-sidecar-skill
  - https://w3id.org/ktl/knowledge/playbooks/releasing
  - https://w3id.org/ktl/knowledge/references/gh-skill-cli
generated:
  by: process:ktl-librarian
  at: "2026-12-27T21:58:36Z"
status: draft
verified:
  - by: process:ktl-librarian
    at: "2026-12-27T11:58:36Z"
---

# Overview

`ktl` is the PyPI package that carries the six KTL skills and a command of the same name. The package has no dependencies and needs Python 3.11 or later.[^ktl-readme.md] With an older default Python, `uvx ktl` and pip take an earlier release and do not say so, and `uvx ktl@latest` fetches a newer Python. A second package, `knowledge-trust-ladder`, holds no code and installs `ktl` at the same version under the repository's name. The command's code is in `src/ktl/`, and it uses the standard library alone.

# Install the skills: `ktl skills`

- `ktl skills install` copies the six skills into the folder an agent reads. Without `--agent` it installs for GitHub Copilot. `--agent claude-code` or `--agent codex` installs for those agents, and `--dest` names any other agent's folder. `--scope` takes `user` or `project`, and `--skill` installs one skill. It leaves a `.ktl-release` file in each skill folder, which names the release it came from. The command says which agent it served, and names any other agent's folder at that scope whose KTL skills differ from the package's. With no `--agent`, it also says when the home folder holds another agent's settings and none of GitHub Copilot's.
- `ktl skills update` replaces the KTL skills in each folder that an agent reads and that already holds them, at project and user scope, whichever agent reads the folder. It does not add a skill. `--scope` limits it to one scope, and `--dest` names one folder. It names each folder it updated and the agent that reads it. A script that lost its executable bit gets it back. It leaves four kinds of copy, and names each: one that `gh skill install` made, which `gh skill update` updates, a link, one that a later release of `ktl` installed, and a skill the package does not carry.
- `ktl skills status` checks each folder an agent reads, and says whether each KTL skill there is the same as the package's. It exits 1 when a copy differs, and names `ktl skills update`. A copy that `gh skill install` made counts as the same when only gh's own rewrite of its `SKILL.md` differs.
- `ktl skills path` prints the folder that holds the skills, for `gh skill install --from-local`, `npx skills add` or a Claude Code plugin marketplace.

`ktl skills` opens no network connection and runs nothing it copies.

# Set the GitHub settings: `ktl gh`

The workflows the skills install read repository variables, secrets kept in Environments, and a few repository settings. `ktl gh` compares what each catalogue asks for with a repository's settings, and sets what is missing. It calls the GitHub CLI with the user's own login, so it needs `gh auth login` and admin rights on the repository. On another forge, a person sets the same intent by hand.

- `plan` lists each missing or different item with the verb that deals with it and the reason. It changes nothing.
- `apply` creates each Environment the workflows name, limited to the refs the catalogue gives. It adds a missing branch rule, required reviewer, ruleset rule or setting. It never loosens a setting and never turns a switch on. It turns on again a workflow a catalogue describes that GitHub turned off, which GitHub does to a scheduled workflow in a public repository after 60 days with no activity there.[^repository-settings.md] `--recommended` also makes the hardening changes.
- `secrets` asks for each missing secret without an echo. It hands each value to `gh secret set` on standard input, never in an argument.
- `enable <switch>` turns one switch on once everything it needs is in place, and `--run` starts the workflow's first run.
- `prune` removes a variable or secret a release retired, such as `KNOWLEDGE_LIBRARIAN_CMD`. It also removes a switch set on an Environment, and a repository copy of a secret its Environment now holds.
- `check` lists only the gaps, and exits 1 while a required one remains. `--strict` counts the recommended items too.

Each verb that changes something prints the changes and asks first, unless `--yes` is given.

# The catalogues

A catalogue is a JSON file. It lists each variable, secret, Environment, setting and ruleset a set of workflows needs, with the reason. A `workflow` entry names an action that a workflow under `.github/workflows/` must use, since `ktl gh` writes no workflow itself. ktl-sidecar and ktl-website each carry one as `references/repository-settings.json`, and this repository describes its own workflows in `.github/repository-settings.json`. Each entry is `required`, `recommended` or `optional`.

The sidecar's catalogue marks the hardening `recommended`: rulesets on the default branch and on `v*` tags, a read-only default workflow token, secret scanning and push protection, and, on a public repository, a workflow that publishes an OpenSSF Scorecard result. A required reviewer on a `release` Environment is `optional`. The catalogue requires a ruleset on the branch `knowledge-run-records`, which holds the librarian's run records, so that nobody deletes the branch or rewrites its history,[^settings-run-records-ruleset] and it lists `KNOWLEDGE_LIBRARIAN_DAY`, an optional variable that names the weekday a scheduled librarian run goes ahead.[^settings-librarian-day] `plan` leaves that workflow to the person, and `check --strict` names a public repository without one. In this repository, required reviewers on `release` wait until releases have downstream users.[^docs-releasing.md] Its catalogue requires its Scorecard and CodeQL workflows, and recommends a required reviewer on the `pypi` and `testpypi` Environments, since a pushed tag runs its own copy of `pypi.yml`.[^repository-settings.json] `tests/test_gh.py` holds the catalogues to the templates, to the table of switches and secrets in `automation.md`, and to the retired names the changelog gives.

[^ktl-readme.md]: src/ktl/README.md, the paragraph after the title
[^repository-settings.md]: skills/ktl-sidecar/references/repository-settings.md, What each verb does, `apply`
[^docs-releasing.md]: docs/releasing.md, the paragraph after the table of repositories
[^repository-settings.json]: .github/repository-settings.json, the `pypi` and `testpypi` Environment entries

[^settings-run-records-ruleset]: skills/ktl-sidecar/references/repository-settings.json, the `why` of the `run records` ruleset
[^settings-librarian-day]: skills/ktl-sidecar/references/repository-settings.json, the `why` of the `KNOWLEDGE_LIBRARIAN_DAY` variable
