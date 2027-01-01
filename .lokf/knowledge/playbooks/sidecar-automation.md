---
type: Playbook
id: https://w3id.org/ktl/knowledge/playbooks/sidecar-automation
title: "Sidecar automation: the gate, the scheduled librarian and the release"
description: "What the forge-free gate and the conventions script's eighteen conventions check, and how to turn on the scheduled librarian and the release workflow that ktl-sidecar installs: the agent's credential (AGENT_API_KEY, AGENT_API_KEY_ENV, AGENT_USE_JOB_TOKEN, AGENT_CLI), the repository variables such as KNOWLEDGE_LIBRARIAN_ENABLED, each secret in its Environment, the workflow's jobs and run record, and what a release attaches."
genre: how-to
resource: skills/ktl-sidecar/references/automation.md
sources:
  - resource: skills/ktl-sidecar/SKILL.md
  - resource: skills/ktl-sidecar/references/automation.md
    id: automation.md
    excerpt: Keep them beside the switch all the same, so that every switch sits in one place.
  - resource: skills/ktl-sidecar/references/automation.md
    id: automation-concept-bytes-variable
    excerpt: The size in bytes past which the work list asks for a split and the pen names the concept, a whole number above 0. ... So must `KNOWLEDGE_CONCEPT_BYTES`, since `apply`, the job whose pen writes the pull request's change, does not run in one either.
  - resource: skills/ktl-sidecar/references/automation.md
    id: automation-schema-merge
    excerpt: It stops the release on a name that two files define differently, whether an element, a prefix or a setting, and on an element a merged file shares with LOKF core.
  - resource: skills/ktl-sidecar/references/gate.md
    id: gate-conventions
    excerpt: "`knowledge-conventions.sh` checks the bundle against eighteen conventions the toolkit never sees."
  - resource: .github/workflows/knowledge-librarian.yaml
  - resource: skills/ktl-librarian/references/scheduled-task.md
  - resource: .lokf/scripts/knowledge-preflight.sh
  - resource: CHANGELOG.md
    id: changelog-exclusions
    excerpt: Coverage and `--why` count an excluded file apart and never as a source, and conventions rule 18 fails a blank reason or a material listed both ways.
  - resource: https://github.com/noelmcloughlin/knowledge-trust-ladder/commit/61b9355f0dfa037ff8e165affa285344e451c209
  - resource: https://github.com/noelmcloughlin/knowledge-trust-ladder/commit/8fcdd867e45528a21f20f177fb63306afe8d278d
  - resource: skills/ktl-sidecar/templates
  - resource: skills/ktl-sidecar/references/gate.md
    id: gate-source-id-in-concept
    excerpt: "Within a concept one `id` names one `resource` and at most one `excerpt`: lokf names the source's node `<concept IRI>#<id>`."
  - resource: skills/ktl-sidecar/references/gate.md
    id: gate-forge-free-what-is-checked
    excerpt: For every commit in a range that adds, changes or removes a `human:<id>` event under the bundle (a `verified` or `refuted` entry, or the `generated` record), the script verifies the commit's signature against that id's key.
isPartOf:
  - https://w3id.org/ktl/knowledge/playbooks/ktl-sidecar-skill
references:
  - https://w3id.org/ktl/knowledge/references/lokf-toolkit
generated:
  by: process:ktl-librarian
  at: "2027-01-01T11:46:17Z"
  revision: "sha256:bda64914151a1f3aecea3733ea4d71ec35c7cbd4fb8b1d331e93321703e2bfb9"
status: draft
verified:
  - by: process:ktl-librarian
    at: "2026-12-31T23:50:54Z"
---

# Overview

This part of the [ktl-sidecar skill](ktl-sidecar-skill.md) playbook covers what the gate and its conventions check, and how to turn on the scheduled librarian and the release workflow.

The forge-free gate verifies GPG keys with their subkeys and SSH keys alike against `.lokf/curators/<id>.asc` or `.pub`. It asks the person behind a confirmation that a change removes, as it asks the one behind a confirmation it adds. It holds a person's `refuted` event to that person in the same way[^gate-forge-free-what-is-checked]. Its `--unattended` form refuses any change to a person's record.

The conventions script's thirteenth convention fails an edit to a confirmed concept that leaves `generated` older than the confirmation. A move of the bundle's `base_iri` is no edit, since an id or relation target that moved with it still says the same. A change that records a `refuted` event does not count as an edit either: that field is not part of what a person confirms. Its fourteenth, given a base commit with `--since`, fails a commit that records a person's confirmation and also changes the concept's claims, unless `generated.by` names that same person. The `validate` job passes the merge-base of the pull request's base and head, the commit the `provenance` job also uses, and the pull request's last commit as `--head`. The job checks out a merge of the pull request into its base, so `--head` keeps the sixth and the fourteenth to the pull request's own commits.

The conventions script checks eighteen conventions.[^gate-conventions] Every workflow runs it with `--strict`, which fails the step when the script could not check a rule, so a runner without `uv` never passes. The fifteenth asks every concept to name where it came from, as a top-level `resource` or a `sources` entry. The sixteenth joins each footnote in a body to a `sources` entry by its `id`, and holds one `id` to one resource and at most one excerpt within a concept.[^gate-source-id-in-concept] The seventeenth asks that each `**Added**` and `**Deprecation**` bullet in `log.md` names a concept the bundle holds. The sidecar's two example concepts carry a `resource`, so the skeleton keeps the fifteenth before anyone edits it. The eighteenth fails an `exclusions` entry with a blank reason, and a material that is both a source and an exclusion of one concept.[^changelog-exclusions]

`gate.md` also carries what Step 5 points a curator at:

- the signing setup for one who opens their own pull request. That is the SSH key already used to push, registered on GitHub a second time as a *signing* key. GitHub blocks approving one's own pull request, and the `provenance` gate then needs a signature;
- the advice to mark `validate` and `provenance` as required checks, except in a repository whose release job pushes to the default branch with `GITHUB_TOKEN`, as the KTL repositories' do, since the rule would refuse that push too;
- the caveat that the gate waits for a person on the librarian's review pull request.

GitHub holds the `pull_request` runs of a pull request opened with the default `GITHUB_TOKEN` until someone with write access approves them. So `apply` and `publish` run their own checks first, the unattended form of the forge-free gate among them. A required check stays at "Expected" there until a person selects *Approve workflows to run*.

`automation.md` says how to turn on the scheduled librarian. Its agent's credential goes in the `AGENT_API_KEY` secret or, for Copilot CLI, the job's own token with `AGENT_USE_JOB_TOKEN`. `AGENT_API_KEY_ENV` names the variable the agent reads it from. The page gives pinned `AGENT_CLI` commands for Copilot CLI and Claude Code, both run through `npx` on the Node 22 the workflow sets up.

For Claude Code, `AGENT_API_KEY_ENV` is `ANTHROPIC_API_KEY` with a Console key, billed per use, or `CLAUDE_CODE_OAUTH_TOKEN` with a subscription token. That is the long-lived token that `claude setup-token` prints on the person's own machine, and its runs count against that subscription's usage limits. `AGENT_USE_JOB_TOKEN` stays unset, since Claude Code cannot use the job's GitHub token. For Copilot CLI the job token serves, or a fine-grained personal token with *Copilot Requests* in `AGENT_API_KEY`.

Each of these variables goes under Repository variables. `KNOWLEDGE_LIBRARIAN_ENABLED` must be one, because the librarian workflow's own `earlier` job reads it in its own `if:`, and so must `KNOWLEDGE_LIBRARIAN_DAY`, which that `if:` reads too. A job's `if:` reads only repository and organization variables. `KNOWLEDGE_CONCEPT_BYTES` must be one too, since the `apply` job reads it and does not run in an Environment[^automation-concept-bytes-variable]. It holds the size in bytes past which the work list asks for a split and the pen names the concept. When the value is not a whole number above 0, the limit stays at 32768 bytes, and the workflow's `earlier` job warns of it in each run. The librarian workflow reads every other variable in the table in steps of the `refresh` job, which runs in the `knowledge-librarian` Environment. They stay beside the switch all the same, so that every switch sits in one place.[^automation.md]

The secrets go in the `knowledge-librarian` Environment, limited to the default branch. A table on that page lists every switch and secret, and `ktl gh`, from the `ktl` package, sets them from the catalogue beside it. With `KNOWLEDGE_LIBRARIAN_ENABLED` unset, or not `true`, every job of the workflow is skipped.

The prompt follows `-p` unless the optional `AGENT_PROMPT_FLAG` names another flag, or `arg` for an agent that takes the prompt as its last argument, such as Codex CLI. The page states the five conditions any other agent must meet. The wrapper's prompt tells the agent to write `.lokf/patch.yaml` with its own file-writing tool, never with a shell redirect, a heredoc or a script, since an unattended run may deny a shell write. The Claude Code command confines the agent's file tool with `Edit(/.lokf/patch.yaml)`, anchored at the checkout's root: Claude Code reads a bare `Edit(.lokf/patch.yaml)` against the shell's current directory, and denies the write once the agent has run `cd .lokf`. An `Edit` rule covers every file-writing tool, the Write tool included, and Claude Code ignores a `Write(<path>)` rule. The list does not confine the shell, so the wrapper sets `KNOWLEDGE_PEN_DRY_RUN_ONLY` for the agent, and the pen then only checks the patch file and leaves it for the wrapper to apply.

`publish` opens its pull request with the job's own `GITHUB_TOKEN`, which GitHub refuses while the repository setting *Allow GitHub Actions to create and approve pull requests* is off. The page says to turn it on and keep the default token read-only, and gives the `gh api` command that does both.

With an optional variable, `KNOWLEDGE_RETRIEVAL`, each run that changes the bundle scores whether the index leads to the concept that answers each question readers asked. The pull request carries the score. A scheduled week with nothing waiting for the librarian runs no agent, since `knowledge-report.sh quiet` decides first. A scheduled run in a month's first seven days and a run a person starts always go ahead.

**Each secret in its Environment.** `automation.md` tells every host to keep each secret in the Environment of the workflow that reads it, limited to the default branch. `AGENT_API_KEY`, and `AGENT_CLI` when it is a secret, go in `knowledge-librarian`. `KNOWLEDGE_SYNC_TOKEN` goes in `knowledge-sync`, and every `KNOWLEDGE_INGEST_` secret in `knowledge-ingest`. A private package index's `UV_INDEX_KNOWLEDGE_USERNAME` and `UV_INDEX_KNOWLEDGE_PASSWORD` go in both `knowledge-librarian` and `knowledge-sync`. A repository secret can be read by a workflow on any branch, and a workflow file runs on a push to the branch that carries it. The workflows still read a repository secret of the same name, so a host keeps working while it moves them, and the page says to delete the repository secret once it is moved. A private repository on GitHub Free has no Environments. One read-only token stays a repository secret by design: a domain host's copy of `KNOWLEDGE_FEDERATE_TOKEN` for the federation's `check` job.

A first job, `earlier`, reads what became of the pull requests the workflow opened before. While one is still open, every scheduled run stops before the agent, in the first seven days too. On a scheduled run, the quiet check counts none of what a person declined by closing one without merging, and the librarian proposes none of it again until it changes. The librarian's hand-off, its own words for the reviewer, goes with the patch, and `publish` shows it under *From the librarian*, in a code block. `refresh` uploads only the patch file the agent wrote. A read-only `apply` job, on a runner of its own, writes it with the default branch's pen, runs `lokf validate --check-refs` and the conventions script, and packages the change for `publish`.

A read-only `record` job, which runs no agent, writes a run record into `.lokf/runs/` once the other jobs have ended: which skill, model and harness ran, on which commit, which checks ran and how the run ended. The record also names the time its pen stamped. It checks the record against `.lokf/schema/run-record.yaml`, and the `AGENT_MODEL` variable names the model the record carries. A privileged `keep` job commits the record to the branch `knowledge-run-records`, where the records gather with no pull request, and a ruleset that `ktl gh apply` creates refuses that branch's deletion and a force push.

The third workflow, `knowledge-release.yaml`, needs no agent. It attaches the bundle to a GitHub release as `knowledge-<tag>-<repository>.zip` with a checksum. It also attaches one Copilot skill zip per instructions file under `.lokf/m365/` beside it, built by `.lokf/m365/knowledge-m365.sh`, once the `KNOWLEDGE_M365_ENABLED` repository variable is `true`. That variable is unset by default while the Copilot skill is unfinished. It attaches an evidence table beside the bundle, `evidence-<tag>-<name>.tsv`, with its checksum: one row for each concept's `generated` record and each `verified` or `refuted` event, for an auditor's spreadsheet. It skips a release whose bundle matches the last one released. On a public repository it also records an attestation of the files' build provenance, and the release carries it as `provenance-<tag>-<name>.intoto.jsonl`, so `gh attestation verify --bundle` with that file checks a file without GitHub's attestation API.

When `.lokf/justfile` names a schema on its `schema :=` line, the release attaches that file too, as `schema-<tag>-<name>.yaml`. The line may name any file in the repository, such as a linkml-sidecar schema, but never one outside it, and the released copy imports LOKF core as `lokf`. A release whose only change is the schema packs again, and any other local file the schema imports is merged into the released copy, so a composite of two `lokf adapt` copies is released as one file. The merge stops the release on a name two files define differently.[^automation-schema-merge] The workflow runs when dispatched by hand or, once the `KNOWLEDGE_RELEASE_ENABLED` repository variable is `true`, on each published release.

The librarian workflow template installs a pinned `ktl-librarian` into `.agents/skills/` on every run, since installed skills are gitignored runtime state. It copies the skill out of the `ktl` package that `.lokf/pyproject.toml` pins and `.lokf/uv.lock` holds by hash, which `uv sync --locked` installs in `.lokf/.venv`, with that package's own `ktl skills install --dest .agents/skills --skill ktl-librarian`. Without a `ktl` pin the step fails and names the `uv add --project .lokf "ktl==X.Y.Z"` command that adds one. The step is skipped in the repository that publishes the skills (an `if` on the repository name). There an install would shadow the source under bare `skills/`, because the wrapper looks under `.agents/skills/`, `.claude/skills/` and `.github/skills/` before bare `skills/`. Where bare `skills/` is the host's own collection of skills, the KTL skills go under `.agents/skills/`, or they read as the host's skills. The preflight compares the copies `templates/knowledge-sync.manifest` lists, and warns when the installed sidecar has no manifest. Its `copies` line compares each copy with its template byte for byte. It reads the templates from bare `skills/` first, then from the `ktl` package in `.lokf/.venv`, then from the folders where the wrapper looks for an installed skill.

[^gate-conventions]: skills/ktl-sidecar/references/gate.md, "The eighteen conventions"
[^gate-source-id-in-concept]: skills/ktl-sidecar/references/gate.md, convention 16
[^changelog-exclusions]: CHANGELOG.md, 0.59.0, Added
[^automation.md]: skills/ktl-sidecar/references/automation.md, the librarian's *Setting it up*, the paragraph after its table of variables
[^automation-concept-bytes-variable]: skills/ktl-sidecar/references/automation.md, the librarian's *Setting it up*, its table of variables and the paragraph after it

[^automation-schema-merge]: skills/ktl-sidecar/references/automation.md, *The domain vocabulary beside it*
[^gate-forge-free-what-is-checked]: skills/ktl-sidecar/references/gate.md, *The forge-free gate*, What is checked
