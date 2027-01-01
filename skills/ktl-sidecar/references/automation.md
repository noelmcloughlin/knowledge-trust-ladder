# Step 5 automation: what the files do and how to set them up

You install these files once. This page covers the librarian loop, the release asset and the feedback script, and how to set each up. [gate.md](gate.md) covers the registrar workflow and the two scripts it runs, and ktl-librarian's [scheduled-task.md](../../ktl-librarian/references/scheduled-task.md) says how the librarian loop behaves at run time. The workflows apply only to a **git-tracked** `.lokf/` on **GitHub**; SKILL.md Step 5 says why a gitignored bundle makes them a permanent no-op. [portability.md](portability.md#not-github-gitlab-codeberg-forgejo-gitea-another-forge-or-none) says what GitLab, Codeberg, Forgejo or Gitea keep of them, and what a port rewrites.

Each file has a section on one of the two pages. Read the one you are setting up.

| File | What it does | What you set up | Where |
| --- | --- | --- | --- |
| `knowledge-registrar.yaml` | Validates the bundle, and checks that each new human confirmation is backed by its person | Nothing to set up. Curators sign their commits; the attestation environment is optional | [gate.md](gate.md) |
| `knowledge-conventions.sh` and `.py` | The checks the gate runs that `lokf validate` cannot | Nothing | [gate.md](gate.md) |
| `knowledge-provenance.sh` | The signature check, with no forge needed, and the check that an unattended change does not touch a person's record | A public key per curator under `.lokf/curators/`; nothing for the unattended form | [gate.md](gate.md) |
| `knowledge-librarian.yaml` | Runs the librarian agent weekly when work waits for it, and opens a review pull request | Repository variables, and a secret for the agent's key in the `knowledge-librarian` Environment | below |
| `knowledge-librarian.sh` | The wrapper the librarian workflow runs | Nothing, unless the skills live in an unusual directory | below |
| `knowledge-apply.sh`, `knowledge-apply.py` | The librarian's only pen: applies `.lokf/patch.yaml` to the bundle; the wrapper runs it after the agent | Nothing | ktl-librarian's `references/patch.md`, or `--format` |
| `knowledge-report.sh` | What a program can say about the bundle: each trust label, the health line, the librarian's work list, whether any work waits, what a change does to the record, the retrieval score, and the tracked files that no concept names. It also draws the curator's sample and prints the evidence table | Nothing, or one variable for the retrieval score | below |
| `knowledge-release.yaml` | Attaches the bundle to a GitHub release as a zip file | One variable to turn it on, or run it by hand | below |
| `knowledge-feedback.sh` | Records a reader's gap without reading the file | Nothing. It never runs in CI | below |
| `knowledge-federation.yaml` and `knowledge-federate.py` *(a domain host only)* | Build the workspace of a domain host from the released bundles its member concepts name, publish it, and keep the members current | One variable to turn it on, Pages taken from Actions, and `AGENT_CLI` set to the script | below |
| `knowledge-sync.yaml`, `knowledge-sync.sh` and `PULL_REQUEST_TEMPLATE/knowledge-sync.md` | Keep the sidecar copies and the skills pin at the newest release of the skills repository, and open the pull request that moves them | One secret in the `knowledge-sync` Environment, so the workflow can open the pull request; without it the run attaches the change | below |
| `knowledge-ingest.yaml`, `knowledge-ingest.sh` and `PULL_REQUEST_TEMPLATE/knowledge-ingest.md` *(a host with `.lokf/ingest.yaml`)* | Mirror the sources outside the repository that the manifest names into `.lokf/mirror/`, and open one pull request with what changed | One variable to turn it on, and the secrets the manifest names in the `knowledge-ingest` Environment | [below](#knowledge-ingestyaml-knowledge-outside-the-repository) |

## Switches and where they go

Every variable below is a **repository variable**: Settings, Secrets and variables, Actions, Variables, under the Repository heading. Never set one on an Environment, or under the Agents tab, which is the Copilot cloud agent's store. A job's `if:` reads only repository and organization variables, so a switch set anywhere else stays off without a word. Every secret goes in the Environment of the workflow that reads it, as [the next section](#keep-each-secret-in-its-environment) says.

| Name | Kind | Workflow | What it does |
| --- | --- | --- | --- |
| `KNOWLEDGE_LIBRARIAN_ENABLED` | variable | `knowledge-librarian.yaml` | `true` runs the agent; anything else skips it |
| `KNOWLEDGE_LIBRARIAN_DAY` | variable | `knowledge-librarian.yaml` | optional: the weekday a scheduled run goes ahead, `Monday` to `Sunday` or `1` (Monday) to `7`; unset, the repository's ID picks one ([below](#knowledge-librarianyaml-the-scheduled-refresh-loop)) |
| `AGENT_CLI` | variable, or a secret in `knowledge-librarian` when it must embed a credential | `knowledge-librarian.yaml` | the agent command ([below](#setting-it-up)) |
| `AGENT_PROMPT_FLAG` | variable | `knowledge-librarian.yaml` | optional: where the prompt goes, `-p` by default ([below](#any-other-agent)) |
| `AGENT_MODEL` | variable | `knowledge-librarian.yaml` | optional: the model's id, which each run record names ([below](#the-run-record)) |
| `AGENT_API_KEY_ENV` | variable | `knowledge-librarian.yaml` | the name the agent reads its credential from |
| `AGENT_API_KEY` | secret, in `knowledge-librarian` | `knowledge-librarian.yaml` | the agent's key or token; never a variable, which anyone with access can read |
| `AGENT_USE_JOB_TOKEN` | variable | `knowledge-librarian.yaml` | `true` for Copilot CLI, which pays with the job's token, and for a domain host's members script, which verifies attestations with it |
| `KNOWLEDGE_RETRIEVAL` | variable | `knowledge-librarian.yaml` | optional: `true` scores retrieval on each run that changes the bundle |
| `KNOWLEDGE_CONCEPT_BYTES` | variable | `knowledge-librarian.yaml` | optional: the size in bytes past which the librarian is asked to split a concept's body, 32768 unless set ([below](#knowledge-reportsh-what-a-program-can-say-about-the-bundle)) |
| `KNOWLEDGE_RELEASE_ENABLED` | variable | `knowledge-release.yaml` | `true` attaches the bundle to each published release |
| `KNOWLEDGE_RELEASE_NAME` | variable | `knowledge-release.yaml` | optional: the name in the zip file when the repository's own name is not the one it publishes under |
| `KNOWLEDGE_M365_ENABLED` | variable | `knowledge-release.yaml` | optional: `true` attaches a Microsoft 365 Copilot skill zip beside the bundle ([m365.md](m365.md)); leave it unset while that skill is unfinished |
| `KNOWLEDGE_ATTEST_PRIVATE` | variable | `knowledge-release.yaml`, `knowledge-federation.yaml` | optional: `true` attests the release of a private or internal repository, which needs GitHub Enterprise Cloud; a domain's build verifies each member's attestation |
| `KNOWLEDGE_WEBSITE_ENABLED` | variable | `knowledge-website.yaml` | `true` publishes the site to GitHub Pages, as ktl-website's [deploy.md](../../ktl-website/references/deploy.md) says |
| `KNOWLEDGE_FEDERATION_ENABLED` | variable | `knowledge-federation.yaml` | `true` builds the workspace on each release and deploys the site with it; a domain host leaves `KNOWLEDGE_WEBSITE_ENABLED` unset, since this workflow is its one Pages deployer |
| `KNOWLEDGE_FEDERATE_TOKEN` | secret, in `knowledge-federation` | `knowledge-federation.yaml` | optional: a read-only token for the members of a domain host that are in private or internal repositories ([below](#knowledge-federationyaml-the-workspace-of-a-domain-host)) |
| `UV_INDEX_KNOWLEDGE_USERNAME` | secret, in `knowledge-sync` and `knowledge-librarian` | `knowledge-sync.yaml`, `knowledge-librarian.yaml` | optional: the user name for a private package index that `.lokf/pyproject.toml` names `knowledge` ([below](#in-a-locked-down-organisation)) |
| `UV_INDEX_KNOWLEDGE_PASSWORD` | secret, in `knowledge-sync` and `knowledge-librarian` | `knowledge-sync.yaml`, `knowledge-librarian.yaml` | optional: that index's password or token |
| `KNOWLEDGE_RUNNER` | variable | every workflow | optional: the runner every job runs on, `ubuntu-latest` unless set: a runner's label, or JSON for a runner group or a list of labels ([Customising](#customising)) |
| `KNOWLEDGE_UV_INDEX` | variable | every workflow | optional: the address of the package index uv reads, for a runner that reaches no PyPI ([Customising](#customising)) |
| `KNOWLEDGE_SYNC_TOKEN` | secret, in `knowledge-sync` | `knowledge-sync.yaml` | a fine-grained personal access token for this repository, with Contents, Pull requests and Workflows set to read and write ([below](#knowledge-syncyaml-keeping-the-sidecar-current)). The workflow pushes its branch and opens the pull request with it. Unset, each run attaches its change and opens nothing |
| `KNOWLEDGE_INGEST_ENABLED` | variable | `knowledge-ingest.yaml` | `true` turns the ingest on; unset or anything else, the workflow does nothing ([below](#knowledge-ingestyaml-knowledge-outside-the-repository)) |
| `KNOWLEDGE_INGEST_*` | secrets, in `knowledge-ingest` | `knowledge-ingest.yaml` | the credentials `.lokf/ingest.yaml` names, one secret per name; the workflow hands these names over and no other secret |
| `KNOWLEDGE_CURATION_ENVIRONMENT` | variable | `knowledge-registrar.yaml` | optional: the Environment whose required reviewers may attest a curation that no signature backs ([gate.md](gate.md#if-you-cannot-sign-the-attestation-job)) |

The librarian also needs one repository setting: Settings, Actions, General, Workflow permissions, *Allow GitHub Actions to create and approve pull requests* ([below](#before-turning-on-the-schedule)).

`ktl gh`, a command of the `ktl` package, sets what this page asks of GitHub from the catalogue beside it: `uvx ktl gh plan` lists what is missing, and `ktl gh apply`, `secrets` and `enable` set it, as [repository-settings.md](repository-settings.md) says.

## Keep each secret in its Environment

Do this on every host, for every secret above. A repository secret can be read by a workflow on any branch, and a workflow file runs on a push to the branch that carries it. So anyone who can push a branch can read every repository secret, and so can a change that reaches a branch before review. A secret in an Environment limited to the default branch reaches only jobs that run there and name that Environment. Each workflow names its own.

| Environment | Its secrets | Read by |
| --- | --- | --- |
| `knowledge-librarian` | `AGENT_API_KEY`, `AGENT_CLI` when it is a secret, and a private index's `UV_INDEX_KNOWLEDGE_` pair | `knowledge-librarian.yaml`'s `refresh` job |
| `knowledge-sync` | `KNOWLEDGE_SYNC_TOKEN`, and a private index's `UV_INDEX_KNOWLEDGE_` pair | `knowledge-sync.yaml`'s `publish` job, for the token alone; `earlier`, `sync` and `lock` read the index pair alone |
| `knowledge-ingest` | every `KNOWLEDGE_INGEST_` secret | `knowledge-ingest.yaml`'s `ingest` job |

For each one, under Settings, Environments:

1. Open the Environment, or create it under that name. A workflow run that names it creates it with no rules.
2. Under *Deployment branches and tags*, choose *Selected branches and tags* and add the default branch. Not *Protected branches only*: GitHub does not count a ruleset there, and with no classic protection rule every branch passes.
3. Add the secret under *Environment secrets*.
4. Delete the repository secret of the same name. While it stays, a workflow on any branch can still read it.

With gh, for `knowledge-sync` on a default branch named `main`:

```sh
gh api -X PUT repos/{owner}/{repo}/environments/knowledge-sync \
  -F 'deployment_branch_policy[protected_branches]=false' -F 'deployment_branch_policy[custom_branch_policies]=true'
gh api -X POST repos/{owner}/{repo}/environments/knowledge-sync/deployment-branch-policies -f name=main -f type=branch
gh secret set KNOWLEDGE_SYNC_TOKEN --env knowledge-sync
gh secret delete KNOWLEDGE_SYNC_TOKEN
```

Do not add required reviewers to these three: the librarian and the sync run on a schedule, and each run would wait for a click. The jobs do not record a deployment.

The workflows still read a repository secret of the same name, so a host keeps working while it moves. That is a step on the way, not a place to stay. One secret stays on the repository by design, a read-only token for what it reads: a domain host's copy of `KNOWLEDGE_FEDERATE_TOKEN` for the federation's `check` job. A private repository on GitHub Free has no Environments: GitHub ignores their rules and secrets there, so the secrets stay repository secrets, and any branch's workflow can read them. Environments are a GitHub feature; on another forge, keep each secret to the protected branch the way that forge allows, as [portability.md](portability.md#not-github-gitlab-codeberg-forgejo-gitea-another-forge-or-none) says.

## `knowledge-librarian.yaml`: the scheduled refresh loop

It runs once a week, on a weekday of the repository's own, and on demand, in six jobs:

- **`earlier`** decides whether today is the repository's day, and reads what became of the pull requests this workflow opened before. Its token can read pull requests and nothing else. It checks nothing out and does not run an agent.
- **`refresh`** is read-only. It checks out the full history, sets up `uv`, installs the sidecar, runs the reviewed agent wrapper, and diffs `.lokf/knowledge/` only, so tool artifacts such as a fresh `uv.lock` never trigger a pull request. If anything changed it uploads the patch file the agent wrote, and nothing it made from it. The agent shares this job's runner, so the job's own pen and checks only stop a bad run early.
- **`apply`** is read-only and does not run an agent, on a runner of its own. It installs the sidecar from its lock, writes the patch file with the default branch's pen, runs `lokf validate --check-refs` and the conventions script, and packages the change as a patch artifact. The patch carries `.lokf/feedback.md`, the reader-feedback file ktl-docent writes and the librarian consumes, and `.lokf/questions.md`, the ledger a handled entry moves into. The hand-off the pen took from the patch file is uploaded beside it.
- **`publish`** is the privileged job and does not run agent code. It applies that patch on a clean checkout and checks the result before it commits. Then it commits to a fresh `knowledge-librarian/<date>-<run_id>` branch and opens a review pull request via `github-script`. It fills that pull request itself, with `knowledge-report.sh` on its own checkout: the bundle's health line, and what the change does to the record. The pull request also says how `lokf validate` and the conventions script ended in `apply`, since the registrar's gate runs on a pull request this workflow opens only once a person approves its runs. The hand-off goes under *From the librarian*, as the agent's own words.
- **`record`** is read-only and does not run an agent. If `earlier` succeeded, it runs after the others, however they ended, and writes the run record ([below](#the-run-record)).
- **`keep`** holds `contents: write`, checks out nothing and runs no repository code. It commits the record to the branch `knowledge-run-records`, and does not open a pull request.

**A quiet week does not run an agent.** A scheduled run asks `knowledge-report.sh quiet` first, in a step before the agent's, and skips the agent when nothing waits for it. Work waits when a source moved after its concept's stamp, its own body changed since, or a person's note or a refutation came after the librarian last wrote or checked that concept. It waits too when reader feedback is on file, or a concept has no stamp, as the skeleton's do. A scheduled run in a month's first seven days goes ahead regardless. The work list never fetches a source given as a URL and does not name a file that the source map leaves out, so the librarian reads both at least monthly. A run you start from the Actions tab always runs the agent. Change the cadence in the `run` line of the step that decides, *Decide whether the agent runs*.

On a [domain host](#knowledge-federationyaml-the-workspace-of-a-domain-host), which carries `knowledge-federation.yaml`, every scheduled run goes ahead. Its members' sources are release URLs, which the work list does not fetch, so its members script runs each week.

**One weekday for each repository.** The schedule fires daily at 05:17 UTC, away from the start of the hour, when GitHub delays scheduled runs most. A scheduled run goes ahead only on the repository's own weekday: `KNOWLEDGE_LIBRARIAN_DAY` when it is set, otherwise the repository's numeric ID modulo seven, which a rename or a transfer keeps. Repositories that share one agent account share its usage limit.

On the other six days, a repository that sets `KNOWLEDGE_LIBRARIAN_DAY` skips every job, so the run reads as skipped and does not start a runner. Without the variable, a job's condition cannot take the ID modulo seven, so the run ends after `earlier`, green with nothing done. Neither leaves a record. The schedule has one line for each weekday, and a run takes its day from the line that started it. A run that GitHub starts late, or that you run again on a later day, still counts for its own day. A run you start goes ahead on any day.

A moved source stops making work once the librarian's own question covers it: an open question of its own that names the source's path, committed no earlier than the source's last change. The usual case is a concept a person confirmed whose source is then deleted. Only the curator retires that concept, so the librarian asks once and the week is quiet again. The source makes work again when it changes after the question. A question from a run of this workflow does not cover what somebody else changed while its pull request waited. A question carries a day and no time, so a stamp from the same pull request says which run asked it, or else its day and the day the run's record says it stamped.

**A scheduled run waits its turn.** `earlier` finds the pull requests this workflow opened by their branch, `knowledge-librarian/...` in this repository, and reads two things off them:

- **One is still open.** The default branch is where it was, so the agent would propose the same change again. A scheduled run stops before `refresh`, and the run's log names the pull request.
- **A person closed one without merging.** That person declined what it changed. `earlier` hands the next scheduled runs a record of it: its number, its base commit, the concepts it touched or added, and a hash of each feedback entry it handled. `knowledge-report.sh` counts none of that as work, and the work list names it, so the librarian proposes none of it again.

Each declined item makes work again once it changes after that pull request: its source moves, a person leaves a new note or refutes the concept again, or a reader asks again. A run you start from the Actions tab does not read a record or wait for an open pull request, so starting one is how you ask the librarian to try again. The pull request it opens then names the earlier one. `earlier` reads the three hundred newest pull requests, and keeps the ten newest of this workflow's that were closed without merging.

**The hand-off is the agent's words, and the pull request says so.** The patch file may carry `handoff`, up to ten lines for the reviewer, such as a send-back that came up twice or a source that did not answer. The pen in `apply` accepts each only as one line of printable text with no backtick, and writes them nowhere in the bundle. `publish` cleans them again and shows them in a code block, where no link, image, mention or HTML renders. Both take out every character a reader cannot see, as Unicode marks it: a control, a zero-width space, a bidirectional mark, a tag character or a variation selector.

The guardrails:

- Only `publish` and `keep` can write: `publish` holds `contents: write` and `pull-requests: write`, and `keep` holds `contents: write` alone. Only the push step of `publish` holds the token, and `keep` writes the record through the API without checking anything out. The agent runs in a `contents: read` job with no persisted credentials.
- The agent's job does not save a uv or npm cache, and `apply`, the release's `pack` and the registrar's gate do not restore a uv cache. setup-uv's cache key does not name a job, so a cache the agent's job saved could be what the release packs.
- It never pushes to the default branch and never auto-merges.
- It does not open a pull request when nothing changed, or run an agent in a scheduled week when nothing waits or while a pull request of its own is still open.
- `earlier` holds `pull-requests: read` alone. It passes on numbers, dates, commits, concept paths and hashes, each matched against a pattern, and does not read a title, a body or a comment.
- What runs is the reviewed `.lokf/scripts/knowledge-librarian.sh`, at a fixed path, not an arbitrary command string.
- `publish` refuses a patch that touches a path outside the bundle, the feedback file and the ledger, that renames, copies or links a file or changes its mode, or that touches a person's record. It reads the record off the patched tree with `knowledge-provenance.sh --unattended`, so a `human:` event in any YAML layout, a person's note and text a person wrote are all covered. A host with no copy of that script fails the run.

### Setting it up

The workflow is **inert until set up**. With `KNOWLEDGE_LIBRARIAN_ENABLED` unset (or not `true`) every job is skipped until you set these:

| Repository variable | Value |
| --- | --- |
| `KNOWLEDGE_LIBRARIAN_ENABLED` | `true`: turns on the scheduled run; anything else (or unset) leaves every job skipped |
| `KNOWLEDGE_LIBRARIAN_DAY` | optional. The weekday a scheduled run goes ahead: `Monday` to `Sunday`, or `1` to `7`. Unset, the repository's numeric ID picks one. A value that does not name a weekday fails each scheduled run, and a run you start goes ahead with a warning. On a host that runs the [ingest](#knowledge-ingestyaml-knowledge-outside-the-repository), a Sunday run starts about an hour after the ingest opens its mirror pull request, so it reads each mirror a week late: pick another day there |
| `AGENT_CLI` | your non-interactive agent command; the wrapper appends `-p "<prompt>"`. The two commands below are the ones this file vouches for, and [any other agent](#any-other-agent) says what a third must do. Keep the credential out of it; if it must embed one, make it a *secret* named `AGENT_CLI` instead, which the workflow also reads |
| `AGENT_PROMPT_FLAG` | optional. The flag the prompt follows, `-p` unless set, or `arg` for an agent that takes the prompt as its bare last argument. Leave it unset for the two commands below |
| `AGENT_API_KEY_ENV` | the environment variable the agent reads its credential from: `COPILOT_GITHUB_TOKEN` for Copilot CLI, `ANTHROPIC_API_KEY` for Claude Code |
| `AGENT_USE_JOB_TOKEN` | `true`: the job's own `GITHUB_TOKEN` is the credential, passed under that name. Copilot CLI accepts it, and so does a [domain host's](#knowledge-federationyaml-the-workspace-of-a-domain-host) members script; leave it unset for any other agent |
| `KNOWLEDGE_RETRIEVAL` | optional. `true`: each run that changes the bundle makes one more agent call and the pull request carries a retrieval score ([below](#knowledge-reportsh-what-a-program-can-say-about-the-bundle)). Unset, nothing is scored |
| `KNOWLEDGE_CONCEPT_BYTES` | optional. The size in bytes past which the work list asks for a split and the pen names the concept, a whole number above 0. Unset, it is 32768 |
| `AGENT_MODEL` | optional. The model's id, such as `claude-opus-5-5`, which each run record names ([below](#the-run-record)). The workflow does not pass it to the agent: name the same model in `AGENT_CLI` when the agent should run it. Unset, the record names no model |

Set each one under **Repository variables** (Settings, Secrets and variables, Actions, Variables), or with `gh variable set <name> --body <value>`. `KNOWLEDGE_LIBRARIAN_ENABLED` must be one, because this workflow's `earlier` job reads it in its own `if:`, and a job's `if:` reads only repository and organization variables. `KNOWLEDGE_LIBRARIAN_DAY` must be one too, since `earlier` does not run in an Environment. So must `KNOWLEDGE_CONCEPT_BYTES`, since `apply`, the job whose pen writes the pull request's change, does not run in one either. This workflow reads every other variable in the table in steps of the `refresh` job, which runs in the `knowledge-librarian` Environment. Keep them beside the switch all the same, so that every switch sits in one place.

| Secret, in the `knowledge-librarian` Environment ([above](#keep-each-secret-in-its-environment)) | Value |
| --- | --- |
| `AGENT_API_KEY` | the agent's API key or token, when `AGENT_USE_JOB_TOKEN` is not set. The wrapper hands it to the agent under the `AGENT_API_KEY_ENV` name and to nothing else |

### What the wrapper refuses

The wrapper splits `AGENT_CLI` on whitespace and does not honour quotes, so no flag value may contain a space; both commands below are written that way. It refuses to start when:

- `knowledge-apply.sh` or its Python half is not beside it, since the bundle is written through them alone;
- only one of the credential and `AGENT_API_KEY_ENV` is set;
- the name does not end `_API_KEY`, `_TOKEN` or `_KEY`, so a slip cannot overwrite `PATH` or `LD_PRELOAD`;
- the name starts `GITHUB_`, `GH_`, `GIT_`, `RUNNER_` or `ACTIONS_`, because `gh`, git and the runner read those too;
- `AGENT_PROMPT_FLAG` is anything but a short flag, a long flag or the word `arg`, so the variable can move the prompt and add nothing else.

The key reaches the agent's environment only, never an argument list or the wrapper's own git commands. The workflow sets up Node 22 before the agent step, since both commands below run through `npx`.

### Copilot CLI

Copilot CLI needs three settings and no key to keep:

| Setting | Value |
| --- | --- |
| `AGENT_CLI` | `npx -y @github/copilot@1.0.88 --no-ask-user --allow-tool=read --allow-tool=write --allow-tool=shell(git:*) --allow-tool=shell(uv:*) --allow-tool=shell(uvx:*) --allow-tool=shell(just:*) --allow-tool=shell(bash:*)` |
| `AGENT_API_KEY_ENV` | `COPILOT_GITHUB_TOKEN` |
| `AGENT_USE_JOB_TOKEN` | `true` |

The `refresh` job requests `copilot-requests: write`, which lets the job token pay for the requests. On a personally owned repository they are billed to the owner's Copilot seat. In an organisation the policy *Allow use of Copilot CLI billed to the organization* must be on; it is on by default wherever Copilot CLI is enabled. The token holds `contents: read` besides, and expires with the job.

The flags pre-approve what the skill runs: reading and writing files, and the git, uv, uvx, just and bash commands. A `-p` run can prompt no one, so any other tool call is denied and shown in the log; widen the list when a log shows a denied call the skill needed. `--no-ask-user` stops the CLI asking a question instead. The `write` approval is not scoped to the bundle: the wrapper refuses a run that wrote outside it, and the `publish` job checks the patch again.

A personal access token can stand in for the job token. Use a fine-grained token owned by the person, not by an organisation, with the account permission *Copilot Requests*; a classic `ghp_` token is ignored. Put it in the `AGENT_API_KEY` secret and leave `AGENT_USE_JOB_TOKEN` unset. The requests are then billed to that person's seat, and that person's plan decides which models are available.

### Claude Code

| Setting | Value |
| --- | --- |
| `AGENT_CLI` | `npx -y @anthropic-ai/claude-code@2.1.281 --permission-mode dontAsk --allowedTools Read,Edit(/.lokf/patch.yaml),Bash(git:*),Bash(uv:*),Bash(uvx:*),Bash(just:*),Bash(bash:*)` |
| `AGENT_API_KEY_ENV` | `ANTHROPIC_API_KEY` with a Console key, or `CLAUDE_CODE_OAUTH_TOKEN` with a subscription token |
| `AGENT_API_KEY` (secret) | an API key from the Claude Console, or the token `claude setup-token` prints |
| `AGENT_USE_JOB_TOKEN` | unset. Claude Code cannot use the job's GitHub token |

Pay for the runs in one of two ways. A Console API key is billed per use, apart from any subscription, and the Console can cap its spending. A Pro or Max subscription does not need API billing: run `claude setup-token` on your own machine, and it prints a long-lived token for your account. The runs then count against that subscription's usage limits, which your own sessions share.

`dontAsk` denies any call that would otherwise prompt, so a run never waits for a person, and `--allowedTools` names what the skill needs. `Edit(/.lokf/patch.yaml)` confines the agent's file tool to the patch file, which the wrapper applies with `knowledge-apply.sh` after the run; the bundle itself is on none of the lists. Its leading slash anchors the rule at the directory the agent started in, the checkout's root. Claude Code reads a bare `Edit(.lokf/patch.yaml)` against the shell's current directory, which moves when the agent runs `cd .lokf` for the toolkit; the write of the patch file is then denied, and the run ends green with nothing changed. An `Edit` rule covers every file-writing tool, the Write tool included; Claude Code ignores a `Write(<path>)` rule and says so in the log. `dontAsk` denies a shell write through a command not on the list, such as `echo` or `cat`, so the wrapper's prompt tells the agent to write the patch file with its own file tool. `Bash(git:*)` is the prefix form, and it is why no pattern has a space: a rule such as `Bash(git log:*)` cannot be passed, since the wrapper splits on spaces.

The list does not confine the shell: `Bash(bash:*)` and `Bash(uv:*)` run the sidecar's scripts, the pen among them. So the wrapper sets `KNOWLEDGE_PEN_DRY_RUN_ONLY` for the agent, and the pen then only checks the patch file and leaves it for the wrapper to apply. The wrapper refuses a run that changed anything else.

### Any other agent

The wrapper is written for no one vendor. It runs the command `AGENT_CLI` names, puts the prompt where `AGENT_PROMPT_FLAG` says, hands the credential over under the name `AGENT_API_KEY_ENV` gives, and checks the result the same way whoever ran. So a third agent works when it meets five conditions:

1. It runs one prompt without a terminal and exits when the prompt is done, as `-p` does for the two above.
2. It takes that prompt after a flag or as its last argument, with no quoting in between. Set `AGENT_PROMPT_FLAG` to the flag, or to `arg`.
3. It does not ask a question in that run, and denies rather than waits where it would ask. A denied call shows in the log; a call that waits for an answer runs until the job's timeout.
4. It can write `.lokf/patch.yaml` with its own file tool, and run `git`, `uv`, `uvx`, `just` and `bash` in the checkout. Pre-approve those in the command. Where the agent lets you scope the file approval to a path, scope it to the patch file; where it does not, the wrapper's post-run check still refuses a run that wrote anywhere else.
5. It reads its credential from one environment variable whose name ends `_API_KEY`, `_TOKEN` or `_KEY`. Name it in `AGENT_API_KEY_ENV` and put the value in the `AGENT_API_KEY` secret.

Two agents known to fit, neither of which this file has run unattended:

| Agent | What differs |
| --- | --- |
| Gemini CLI | `-p`, as the two above, and `GEMINI_API_KEY`. Approval is `--approval-mode yolo`, which pre-approves every tool, so the wrapper's post-run check is the one boundary |
| Codex CLI | `codex exec` takes the prompt as its last argument, and `-p` names a profile. Set `AGENT_PROMPT_FLAG` to `arg`. The credential is `CODEX_API_KEY`, and the sandbox must be `--sandbox workspace-write` for the patch file to be written |

The job sets up Node 22 and uv before the agent step, so a command that runs through `npx` or `uvx` does not need an install step. An agent installed another way needs a step of its own in the workflow, before the wrapper runs, in a copy you maintain.

Whichever agent, the wrapper's prompt does not name a vendor. It tells the agent to write the patch file with its own file-writing tool, since an unattended run may deny a shell write, and the skill it follows says the same.

### The run record

Every run that gets past `KNOWLEDGE_LIBRARIAN_ENABLED` on the repository's day leaves one file in `.lokf/runs/` on the branch `knowledge-run-records`, named by the day it ended and its run id, such as `2026-12-08-14230911-1.yaml`. It says:

- which software ran: the ktl-librarian skill at its release, or at the commit in the skills repository itself; the model `AGENT_MODEL` names; and the harness, `AGENT_CLI` as the variable gives it;
- what the run used and generated: the commit it read, the time its pen stamped, and the digests of the work list the agent started from and of the patch file it wrote;
- which checks ran and how each ended: the write scope, the pen, `lokf validate`, the conventions script and the check `publish` makes on the patch; a check that did not run is left out;
- how the run ended: `changed`, `no_change`, `quiet`, `held` while a pull request of its own was open, `agent_failed` when the agent's command exited with an error, or `failed`; the agent's exit status; and the pull request it opened.

`record` writes it, in a job that runs no agent, once `.lokf/scripts/knowledge-runs.py` has checked it against `.lokf/schema/run-record.yaml`; a record the schema refuses is not written, and `record` fails. `keep` commits it to the branch `knowledge-run-records`. The first record starts that branch from the default branch, and a later run does not reset it. `ktl gh apply` gives the branch a ruleset, `run records`, which refuses its deletion and a force push and lets `keep` add a commit. They do not go through a pull request, so a clone's default branch holds only the records merged before, from the records pull request that an earlier copy of this workflow opened. If that pull request is still open, close it or merge it: later records go to the branch all the same. To read them, run `git remote set-branches --add origin 'knowledge-run-records*' && git fetch origin` once and open `.lokf/runs/` on `origin/knowledge-run-records`; every later `git pull` brings the new ones, and the pattern asks for no branch before the first run makes it. The gate checks again the records the default branch holds, weekly, and those a pull request adds. `just lokf-check-runs` checks the records of the branch you have checked out.

The work list reads the records. A run's pull request can wait for days, and `knowledge-report.sh` needs the commit the run read to list what changed on the default branch meanwhile ([below](#knowledge-reportsh-what-a-program-can-say-about-the-bundle)). It reads the branch in the clone itself or on `origin`, and not on another remote, which can be a fork. It misses such a change in a clone whose settings do not fetch the branch, so run that command first. In a clone made with `--single-branch`, the list tells you to.

A record is not a concept: it sits outside `.lokf/knowledge/`, no trust label reads it, and a run with no record blocks nothing. The record quotes `AGENT_CLI`, so keep a credential out of that variable, as the table above says; an `AGENT_CLI` kept as a secret is never read for the record, which then names no harness.

### Before turning on the schedule

Type every value in the Settings form without quotes. GitHub stores exactly what you type, so a quote becomes part of the value: `AGENT_API_KEY_ENV` is then refused, and `AGENT_CLI` passes the quote to the agent.

Both commands pin the CLI's version, as every action in the workflow is pinned, so a run executes the code you tried. A new CLI release reaches the librarian only when you move the pin. Move it on purpose, from the CLI's release notes; nothing bumps a repository variable for you.

Let the workflow open its pull request. `publish` opens it with the job's own `GITHUB_TOKEN`, and GitHub refuses that with a 403 while the repository setting *Allow GitHub Actions to create and approve pull requests* is off, as it is by default. Turn it on under Settings, Actions, General, Workflow permissions, and keep the default token read-only, or run:

```sh
gh api -X PUT repos/<owner>/<repo>/actions/permissions/workflow -f default_workflow_permissions=read -F can_approve_pull_request_reviews=true
```

The same setting lets a workflow approve a pull request. None of the workflows that the sidecar installs does, and the registrar's gate counts an approval only from the person a confirmation names, so a workflow's approval never stands in for one.

Whichever agent, set the switch, then run the workflow once by hand from the Actions tab before its first scheduled run, and read the agent's log for denied tool calls. `ktl gh enable librarian --run` does both. A run that ends with *the agent wrote no `.lokf/patch.yaml`* on a bundle with work waiting usually means a denied write, and the run then carries a warning annotation: look for the agent's file tool in the log, and anchor or widen the approval to the patch file.

## `knowledge-librarian.sh`: the agent wrapper

It is generic, with no placeholders. It resolves the repository root from its own location and finds `ktl-librarian/SKILL.md` under `.agents/skills/`, where the scheduled workflow installs the pinned skill, then `.claude/skills/`, `.github/skills/` or `skills/`. If your repository uses another directory, extend the `candidate` list and run the script once to confirm. It then builds a prompt telling the agent to follow that skill, and calls `$AGENT_CLI -p`.

The workflow relies on this contract:

- the agent writes one file, `.lokf/patch.yaml`, and the wrapper applies it with `knowledge-apply.sh`, so the bundle, a handled feedback entry and its ledger line change only through that script;
- before it applies the file, the wrapper copies it as the agent wrote it to the file `KNOWLEDGE_PATCH_OUT` names, which the workflow hands on. It refuses a patch file that is a link, a refused run does not leave a copy, and a retrieval call that changes the copy refuses the run;
- the patch file's hand-off reaches the file `KNOWLEDGE_HANDOFF_OUT` names through the same script, when one is named. The wrapper removes that file, the copy's and the retrieval score's once the agent returns. So the workflow reads only what was written after the agent, and a link that the agent left there cannot send a write into the checkout. The retrieval test calls the agent a second time, so the wrapper writes the pen's hand-off there again after that call;
- the agent command's exit status reaches the file `KNOWLEDGE_AGENT_STATUS_OUT` names once the agent returns, for the run record. An agent that exits with an error fails the run with that status, and nothing it wrote is applied;
- a run in which the agent changed any other path, or whose result touches a person's record, is refused;
- it never commits, pushes or opens pull requests;
- it exits 0 whether or not anything changed. The workflow diffs the tree to decide about a pull request. With `KNOWLEDGE_SKIP_QUIET` set to `true`, a bundle `knowledge-report.sh quiet` finds quiet ends the run before the agent is called. The workflow makes that decision in a step of its own, so that its run record reads it, and does not call the wrapper on a quiet week. That step asks on every run whether work waits. When it does, the step sets `KNOWLEDGE_WAITING` to `true` for the wrapper, which then warns of a run whose agent does not write a patch file;
- `KNOWLEDGE_DECLINED`, which the workflow sets on a scheduled run, names the record of what a person declined. The wrapper passes it on untouched, and `knowledge-report.sh` reads it for the quiet check and for the agent's work list.

## `knowledge-release.yaml`: the bundle as a release asset

It attaches `.lokf/knowledge` to a GitHub release as `knowledge-<tag>-<repository>.zip`, with a `.sha256` file beside it, so a reader can take the bundle as it stood at that release without cloning the repository. Every operating system opens a zip file with its own tools. It does not run an agent or need an LLM. It never commits or pushes.

It starts in two ways:

- **By hand, always.** Run it from the Actions tab, or `gh workflow run knowledge-release.yaml -f tag=<tag>`, naming an existing release's tag.
- **On each published release, once turned on.** Set the `KNOWLEDGE_RELEASE_ENABLED` repository variable to `true`, under Repository variables and not on an environment. Unset, each release shows the run as skipped.

`<repository>` is the repository's name. A host that publishes under another name, such as a package renamed for PyPI, sets it in the `KNOWLEDGE_RELEASE_NAME` repository variable: letters, digits, `.`, `_` and `-`. The Copilot skill zips take the same name. The release carries them only once the `KNOWLEDGE_M365_ENABLED` repository variable is `true`, and it is unset by default while that skill is unfinished.

GitHub does not start a workflow for a release made with the default `GITHUB_TOKEN`. When your release job makes releases that way, have it dispatch this workflow after it creates the release, with `actions: write` on the job: `gh workflow run knowledge-release.yaml --ref "$TAG" -f tag="$TAG"`. The skills repository's own `publish.yml` does this.

### An unchanged bundle gets no zip

The `pack` job compares the bundle's git tree at the tag with its tree at the newest other published release that carries a knowledge bundle, as a zip or as the tarball earlier releases attached. The tree changes only when a tracked file in the bundle does. The job compares the domain vocabulary too: the `schema :=` line, the file it names and the local files that file imports in turn, but not `lokf.yaml`, which the released copy imports by name. So a release that changed only the schema packs again.

When the bundle and the schema both match, the run ends green with a notice naming that release, and nothing is uploaded. A reader who wants the bundle for such a release takes it from the release the notice names. To attach a zip anyway, for example to repair a release's assets, start the workflow by hand with `force` ticked.

### The domain vocabulary beside it

When the host's `.lokf/justfile` names a schema on its `schema :=` line, the release carries that file too, as `schema-<tag>-<name>.yaml` with its own `.sha256` and attestation. A domain that admits the bundle names it as a second distribution of the member concept and validates the bundle against it, rather than against LOKF core alone. The line is read as text, relative to `.lokf/`, and names a copy in `.lokf/schema/`. The release also takes a file elsewhere in the repository, as an older linkml-sidecar names its project's schema, but never one outside it. A domain puts the released schema beside the bundle with LOKF's own `lokf.yaml`, so the released copy imports LOKF core as `lokf`. A relative import of `.lokf/lokf.yaml`, as an older linkml-sidecar writes it, or of `.lokf/schema/lokf.yaml` is rewritten to `lokf` in the copy.

Any other local file the schema imports would not resolve beside the bundle, so it is merged into the released copy, with the files it imports in turn. A host's composite that imports two `lokf adapt` copies is released this way as one file. The merge writes out each merged element's IRI as LinkML derives it, and carries each file's settings and CURIE maps, so the copy validates and projects as the composite does. It stops the release on a name that two files define differently, whether an element, a prefix or a setting, and on an element a merged file shares with LOKF core. LinkML would keep the last definition and say nothing. The merge also stops on an import from outside the repository. A merged copy is written out as plain YAML, without its comments.

### The evidence table beside it

The release carries `evidence-<tag>-<name>.tsv` too, with its own `.sha256` and attestation. `pack` writes it with the host's `knowledge-report.sh evidence`: one row for each concept's `generated` record and one for each `verified` or `refuted` event, for an auditor's spreadsheet. A sidecar whose script predates the `evidence` form gets a notice and no table.

### What the zip holds

When the bundle changed, `pack` runs the registrar's two checks, so a release never carries a bundle its own gate would fail. It then packs the bundle under a read-only token:

- The zip holds the tracked files under a `knowledge/` root.
- It is reproducible. Every file carries the time of the last commit that touched the bundle, so a reader can rebuild it from the tag and compare checksums, and an unchanged bundle gives the same checksum at every release.
- A link inside the bundle is stored as a link and never followed, so the zip can hold nothing from outside the bundle. A bundle normally carries none; the `knowledge_bundle` doorway sits at the repository root, outside it.
- It is built with `zip` and checked with `unzip`, which GitHub's hosted Ubuntu runners carry. A self-hosted runner needs both installed.

The `attach` job holds `contents: write`, does not run third-party packages, checks each file against its checksum and uploads them all, replacing an earlier upload of the same name. On a public repository it also records a build-provenance attestation; check one with `gh attestation verify <file> -R <owner>/<repo>`. The release carries it too, as `provenance-<tag>-<name>.intoto.jsonl`, so `--bundle` with that file checks one without GitHub's attestation API. A private repository needs GitHub Enterprise Cloud for attestations, so the step skips itself there unless `KNOWLEDGE_ATTEST_PRIVATE` is `true`.

## `knowledge-federation.yaml`: the workspace of a domain host

A domain host is one whose bundle names other bundles. Each `MemberBundle` concept (or `MemberCatalogue`, when that bundle is a domain catalogue in turn) names one released zip and its checksum. A person confirms that it belongs, and the workspace is the graph built from those releases, one named graph per bundle. The design is the skills repository's `docs/federation.md`, and `templates/catalogue.yaml` is its domain vocabulary. Three files make it run, and nothing in them runs a model.

- **The build.** `uv run --project .lokf .lokf/scripts/knowledge-federate.py build --tag <tag>` resolves the members into `snapshot/workspace.lock.yaml`. It fetches each zip into a temporary folder and removes the folder when the run ends, as the members script does, unless `--cache <folder>` names a folder to keep the files in by digest. It fetches over http or https from a public address only: a local path or `file://` address needs `--allow-local`, and a private address a person's `private_addresses: allow` on the top Catalogue concept, for a forge on the host's own network.

  It checks each zip against the checksum the member concept names. It refuses a zip holding a symbolic link, a path outside its root, a hidden file such as a `.git` folder, or any file but Markdown and images. It also refuses a distribution name that is not one plain file name, or that does not end `.zip` for a zip and `.jsonld` for a served file, and a member's schema that imports anything but `lokf` and `linkml:` names. For a GitHub release it verifies the attestation with `gh attestation verify`, pinned to the member's `knowledge-release.yaml`, or to its `knowledge-federation.yaml` for a workspace; without `gh` it stops, unless run with `--no-attestation`. It checks that the zip's `index.md` names the `base_iri` the concept declares.

  A member in a private or internal GitHub repository is fetched through `gh`. GitHub answers 404 to a request without a credential for such a repository. So the build asks the release address first, as for a public member, and when that does not give the file a person confirmed, `gh` fetches the asset from the GitHub API. The checksum decides either way, and the script does not send a credential in a request of its own. A credential GitHub refuses stops the build. One that cannot read the repository leaves the member held or left out, as an address that does not answer does, since GitHub answers 404 for both.

  A member that does not release a zip names the `concepts.jsonld` its site serves instead; the build checks that file against its checksum, writes it out as the bundle and keeps it beside the folder. It then registers and exports each bundle with the toolkit and loads one named graph per bundle, with blank nodes relabelled so the same releases give the same bytes. It writes the lock as a graph of its own, and once the gate passes, moves `snapshot/` aside and renames `snapshot.new/` into its place.

- **The gate.** A typed relation whose target lies in none of the members' namespaces, or does not name a concept of the member whose namespace holds it, stops the build or is reported, as the domain's `unowned_targets` says. The links that pass are counted between members in the lock and the workspace index, and `graph.json` holds every bundle's concepts with those links, for a site's graph page.
- **The last good state.** Given `--previous`, the workspace the release before built, a member whose file cannot be fetched, because its address does not answer or serves other bytes now, is held as that workspace holds it. The lock entry says why under `held`, the registry's `status` is `last-good`, and the index lists the member. When that workspace holds an earlier release, the member is held at it, except a release zip that serves other bytes, which is held only at the release a build fetched before. A member that workspace did not hold is left out and listed under `unfetched`. A check never holds or leaves out a member its pull request proposes. A file that fails a check still stops the build. The build checks a `workspace-<tag>.zip` against its repository's attestation first, and goes on without it when that fails.
- **Sensitivity.** A member concept's `sensitivity` is `public` unless it says `internal` or `confidential`, and the top `Catalogue` concept's is the most sensitive member a person has cleared the workspace to hold. A member above that stops the build, a confidential one always, and an internal one when the repository is neither private nor internal. A sensitivity raised, or a clearance lowered, in a text that no person has confirmed counts at once. The workflow passes the repository's visibility; by hand, the script asks `gh`, and `--visibility` says it where `gh` cannot. The workflow attaches a workspace that holds internal metadata to the release alone, and deploys the site without it.
- **The check.** `build --verify-only` runs every step up to the gate in a temporary folder. It verifies this domain's member concepts as they stand, since those are what a pull request asks a person to confirm. Its gate then judges the workspace the next release build would make. It reads from the same history which members that build would take, and a link into the namespace of a member it would leave out fails the check, with the member named. So a link into a namespace that no member owns, or into a member that no person has confirmed, fails the pull request, not the release build after the merge. With `--previous` it holds a member as the release build would.
- **Which members join.** The build takes each member as a person last confirmed it. A member moved by a merged pull request that no person has confirmed is built at the newest release the default branch held confirmed, while that person's `verified` event still stands. A member that no person confirmed is left out, and a link into its namespace counts as unowned; the gate names the member. A retired member is left out too, and so is one whose `status` OKF does not define, such as `archived`. The lock lists both kinds under `waiting`, and the workspace index under *Waiting for a person*. The top `Catalogue` concept's `unowned_targets`, `max_depth` and `sensitivity` count the same way.
- **Members of a member catalogue.** A member whose zip is itself a domain catalogue is followed, tier by tier, as deep as `max_depth` allows (3 unless set), and there a member joins as confirmed in that release. One that waits there joins at the release that catalogue's own build took. The build reads that release from the lock in the catalogue's `workspace-<tag>.zip` when the `MemberCatalogue` concept names that zip and its checksum, and leaves the member out otherwise. A bundle two catalogues name at one release joins once, named by both in the lock; named at two releases it stops the build.
- **The workspace a member catalogue releases.** The members script names it. A domain host attaches it after its bundle zip, so when a release gains one after the member moved, the script proposes it on its own. A run of that workflow started by hand attaches the workspace again with other bytes, and then the script proposes the new checksum. A member names the files of one release: the build refuses a schema or a workspace from another.
- **The workflow.** On a release of the host, `build` runs the build from the tag, and the website build when there is one. The host's release job dispatches it, since a release made with `GITHUB_TOKEN` does not start a workflow. `attach` attaches `workspace-<tag>.zip` with its checksum and attestation to the release, and `deploy` deploys the Pages artifact with the workspace under `/workspace/`. On a push to the default branch it rebuilds the site and reuses the newest released workspace. On a pull request that changes the domain bundle it runs the check. On a pull request that the librarian's job token opened, GitHub holds that job until a person approves its runs, or pushes to the pull request, as the curator's confirmation commit does. The librarian's workflow runs the members script each week, on the host's own weekday.
- **One run at a time.** A release build runs in a concurrency group of its own, named by its tag, so a push that arrives while it waits does not take its place. The deploys of every run wait for one another, and a release keeps its assets whatever happens to its deploy. A pull request's check is cancelled by the pull request's next push.
- **The previous workspace.** On a release, `build` takes the workspace the release before carries, and passes it to the build as `--previous`. The check takes the newest released workspace the same way.
- **The release notes.** On a release, `build` compares the workspace with the one the release before carries, and `attach` adds what changed to the release notes: the members that joined, moved or left, and the links between them. A run started again replaces what an earlier run added.
- **The members script.** `knowledge-federate.py members` lists each member's releases through the public GitHub API, or through `gh` for a private or internal repository, picks the newest release that carries a `knowledge-*.zip`, and verifies it. It writes the change as `patch` and `question` operations in `.lokf/patch.yaml` for the pen, with what it verified in the hand-off lines. A member a person wrote gets the question alone.
- **What a move changes.** The patch moves the old tag, zip name and release day in the description and the body as well as in the frontmatter, and names the `schema-<tag>-<name>.yaml` released beside the zip as a second distribution when there is one. A release pruned from the list has no day in it, so the day the text writes right after the old tag moves with the tag, and only there. When the new release's `index.md` names another `base_iri`, the patch sets it, and moves the old namespace where the text gives it as code. A namespace the build would refuse leaves the member as it is: one that does not end in `/` or `#`, or that nests with the domain's or another member's. A body line the script cannot change safely stays as it is, and the question says how many stay and how many still name the old namespace.
- **Running the members script.** Set `AGENT_CLI` to `uv run --project .lokf .lokf/scripts/knowledge-federate.py members`; the wrapper's `-p` prompt is ignored. Set `AGENT_USE_JOB_TOKEN` to `true` and `AGENT_API_KEY_ENV` to `KNOWLEDGE_FEDERATE_TOKEN` too. The script then hands the job's read-only token to gh alone, and stops before writing anything when it has no credential. gh verifies attestations with it, and lists the releases the API refuses to list as rate limited. So the change is verified when it is written, before the `check` job can run on it. The pen restamps `generated`, so a moved member a person confirmed reads "edited since a person confirmed it" until the curator confirms the new release. A member it cannot check stays as it is, named first in the hand-off, and the others still move. By hand, `members --add <owner>/<repo>` drafts a new member concept from that repository's newest bundle release the same way, as a `create` with a question, and as a `MemberCatalogue` when that release is a domain.
- **Members in private repositories.** The job's token reads its own repository alone. So where members are in private or internal repositories, leave `AGENT_USE_JOB_TOKEN` unset, and store as `AGENT_API_KEY` a token that reads those repositories' contents and attestations and this repository's pull requests.
- **A member its site serves.** For a member that does not release a zip, the members script asks for its `concepts.jsonld`. Once the member concept names the file the site served at the last look, the request is conditional, with the validators kept in `.lokf/.cache/federation/validators.json`, so an unchanged file is not downloaded again. The saving holds where that folder lasts from one run to the next. The librarian workflow starts from a fresh checkout and does not keep a cache of the validators, since a record the agent's job could write would hide a change. So each of its runs reads the served file whole. When the file has changed, the members script proposes the new checksum, with the day the file last changed as the `version`, from its `Last-Modified` header, else the day it was read. `members --add <address>` drafts a member from the file a site serves, its title and description from the `index.md` the site serves beside it.
- **The readers.** `knowledge-federate.py mcp` is the `lokf-registry` MCP server over the snapshot (`resolve_iri`, `neighbors`, `subgraph`, `federated_sparql`, `read_document`, each bounded, the workspace index as its instructions). It loads a member's graph when a walk first reaches its namespace, from where the lock says it lies in `graph.nq`, checked against the digest the lock gives. A walk that steps to an IRI that no bundle owns loads the graphs the lock lists as sharing it. `read_document` reads the workspace's copy of a release, else its `concepts.jsonld`, else its source. `serve` is the toolkit's SPARQL endpoint and graph page, and `query` a one-off query, which takes a stored query by name. `diff <old> <new>` says what changed between two workspaces. The curator's [domain-bundle.md](../../ktl-curator/references/domain-bundle.md#reading-the-workspace) says how to use each, and how to serve `graph.nq` read-only from a container.
- **Where a reader reads.** Each reader takes `--snapshot` as a folder, a `workspace-<tag>.zip` read in place, or the address of the site that serves the workspace, which it reads a graph at a time by range request. `--member <slug>`, or a bundle's base_iri, reads those bundles alone: only their graphs load, and an IRI of another bundle reads as one that no member owns. Such a reader leaves out the lock graph, so it refuses `links.rq`, `unowned.rq` and `members.rq`.

To set it up:

1. Tell Pages once to take its site from Actions (`gh api -X POST repos/{owner}/{repo}/pages -f build_type=workflow`). Let its `github-pages` Environment admit the release tags as well as the default branch, since `deploy` deploys from the release's tag. The push trigger names `main`, so with a default branch of another name the site rebuilds only on a release or by hand.
2. Set `KNOWLEDGE_FEDERATION_ENABLED` to `true`, and leave `KNOWLEDGE_WEBSITE_ENABLED` unset.
3. Set `AGENT_CLI`, `AGENT_USE_JOB_TOKEN` and `AGENT_API_KEY_ENV` as above, with `KNOWLEDGE_LIBRARIAN_ENABLED` `true`.
4. Let the workflow open its pull request as [Before turning on the schedule](#before-turning-on-the-schedule) says.
5. Add `gh workflow run knowledge-federation.yaml --ref "$tag" -f tag="$tag"` to the host's release job, beside its dispatch of `knowledge-release.yaml`.
6. Where members are in private or internal repositories, store a token that reads their contents and attestations as the secret `KNOWLEDGE_FEDERATE_TOKEN` in the `knowledge-federation` Environment. The release build runs on the release's tag, so the Environment's rule names the release tags beside the default branch. The `check` job reads a repository secret of the same name, which any branch can read, so store one there only when the token reads the members and nothing else. Without it the check fails on such a member and says so. By hand, `gh auth login` is enough.

## `knowledge-sync.yaml`: keeping the sidecar current

A release of the skills repository changes the templates, and a host carries copies of them. The host pins the release in `.lokf/pyproject.toml` as `ktl==X.Y.Z`, the package that carries the skills, and `.lokf/uv.lock` holds its hashes. The copies and the pin move together, because the skill a release installs is written against that release's wrapper, gate and preflight. The pin also decides which instructions the scheduled librarian follows unattended. This workflow moves them.

It runs each day at 04:10 UTC and on demand, in four jobs. The workflow file holds only the triggers and each job's permissions, Environment and secrets. The steps' logic is in `.lokf/scripts/knowledge-sync.sh` (`--workflow <step>`), so a fix to it reaches the host in its next sync pull request, and the workflow file seldom changes.

- **`earlier`** reads the pin, asks the host's package index for the newest `ktl` that the host's `requires-python` allows, with `uv pip compile`, and reads what became of this workflow's last pull request and of its branch. Its token reads the repository and its pull requests, and it does not read a pull request's title, body or comment. When the pin is at the newest release, the run stops there.
- **`sync`** is read-only, and does not run code from the release. It runs the host's own `.lokf/scripts/knowledge-sync.sh`, which moves the pin and runs `uv lock`, then installs that `ktl` package, at the lock's hash and unbuilt, into a temporary folder and reads its `knowledge-sync.manifest`: each template a host may carry, its copy, and the rule for it. The script writes the release's templates over the host's copies, adds a template a file here needs, and writes the changelog entry, which names the release in one bold sentence, under `## [Unreleased]` and `### Changed`, replacing what earlier syncs wrote there. Where the host carries `.lokf/schema/lokf.yaml`, it writes the `lokf.yaml` of the `lokf` release the lock pins over it. It points the link to LOKF's schema in `.lokf/README.md` at the commit tagged with the `lokf` floor. The commit is typed `chore(sidecar)`, so a sync releases nothing in the host; the host's next release carries it. Its report names a copy that differed from its template at the old pin as a local edit the sync overwrote, and a host script or workflow that no line of the manifest lists. The change goes to the next two jobs as a patch, with its SHA-256, and to the run as an artifact.
- **`lock`** is read-only too. It takes the patch `sync` wrote alone, by its SHA-256, and makes every check of the `apply` step below with the default branch's copy of the script. Then it runs `uv lock` from the default branch's lock and passes the patch's lock only when the two match, so the hashes are the index's. To read what a package needs, uv may build it, which runs that package's code. So that check is made in this job, whose token cannot write, and `publish` takes its word.
- **`publish`** runs the default branch's own copy of the script in both its steps: where the patch brings another copy, the `apply` step keeps the default branch's in the checkout and commits the patch's, so the step that holds the token runs no code from the patch. Its `apply` step takes a patch that edits or adds plain files: the sidecar's copies, the site's copies, LOKF core, the changelog the site shows and the pin's two files. The pin must be at the run's release, and the `pinned` rule's other lines may only rise. In `.lokf/README.md` it takes one list item alone, which links LOKF's schema at a commit and names the `lokf` floor, in place of another. That changelog is in the folder `site.toml` names as `source`, or else at the root. The step writes the run's entry itself and takes a changelog that equals its own: the default branch's, with that one entry in place of what earlier syncs wrote under the Unreleased heading. It takes the patch `sync` wrote alone, by its SHA-256, and the patch's lock on the `lock` job's word, so `publish` does not install uv or reach an index. It holds every workflow change for a person ([below](#workflow-changes-wait-for-a-person)).

  Then `publish` commits as `knowledge-sync[bot]`, pushes the branch `knowledge-sync`, leased to the commit `earlier` read, and opens the pull request, or refreshes the open one. It writes the body from the patch it applied, not from anything `sync` wrote. Then comes the default branch's `.github/PULL_REQUEST_TEMPLATE/knowledge-sync.md`, whose checklist is the reviewer's. Only that last step gets the sync token. The pull request's own checks run the synced scripts and site files with a read-only token, as they run on any change.

**One pull request at a time, refreshed until it is merged.** While this workflow's pull request is open, a later run that finds a newer release replaces the branch's commits with a sync to that release, and sets the title and body to say so. Releases made while it is open are combined in one pull request, and a reviewer reads the diff as it is when they merge. A pull request a person added a commit to is left alone: merge or close it first. So is the branch, when it holds a commit of a person's and no pull request.

### Workflow changes wait for a person

A workflow file runs on a push to the branch that carries it, can read the repository's secrets, and can raise its own token with a `permissions:` key. So the branch this workflow pushes keeps the default branch's workflows. The workflow changes a release brings are held. The pull request lists them and shows their diff, and the run carries them as the artifact `knowledge-sync-workflows`. Read them, then apply them on the branch:

```sh
gh run download <run id> --name knowledge-sync-workflows
git switch knowledge-sync && git pull
git apply workflows.patch && git add .github/workflows
git commit -m "chore(sidecar): sync workflows from <tag>" && git push
```

Your push starts them, after you have read them. Apply them on that branch and not on the default branch ahead of the pull request: a workflow may call a step that only the synced script has, and the two merge together there. Without gh, the artifact is on the run's page. Merging without them leaves the workflows at the earlier release until the next sync holds them again.

Jobs do not wait for an approval, so one run never holds up the next. When a release changes only workflows here, the run does not open a pull request: it attaches the held changes, and its summary says how to apply them on a branch of your own.

**What a person decided holds.** A tag whose pull request a person closed without merging is not proposed again by the schedule. A run you start from the Actions tab may name a tag, and goes ahead in every case but one. A pull request that proposes that tag and is still open stops it, whether this workflow opened it or you did from a `sync-<tag>` branch. A pull request opened by hand for an older release is not seen, so merge or close it yourself.

### Setting it up

The checks of a pull request opened with the job's own `GITHUB_TOKEN` wait for a person to approve them. So `publish` pushes and opens the pull request with one secret, kept in the `knowledge-sync` Environment ([above](#keep-each-secret-in-its-environment)):

| Secret, in the `knowledge-sync` Environment | Value |
| --- | --- |
| `KNOWLEDGE_SYNC_TOKEN` | a fine-grained personal access token (Settings, Developer settings, Personal access tokens, Fine-grained tokens) for this repository alone, with the repository permissions Contents, Pull requests and Workflows set to read and write, and an expiry you will renew. A GitHub App's installation token, made in a step of your own before `publish` pushes, serves the same |

Workflows is needed although the branch has no workflow change of its own: refreshing an open pull request moves the branch across any workflow change merged since, and GitHub refuses that push without it. Each pull request names the date a personal access token expires, in bold from two weeks before. A run whose token GitHub refuses stops before the push and names the cause. A token that can read this repository but not write to it passes that check; when GitHub then refuses the push, the run says the token most likely lacks write access.

Without the secret the workflow still runs: `sync` attaches the change to the run as `sync.patch` and writes the summary, and `publish` says so and opens nothing. A pull request opened with the token is opened under the token's owner and starts this repository's checks at once.

The skills repository never starts this workflow. Each host checks its own package index each day. To sync sooner, start the workflow by hand: `gh workflow run knowledge-sync.yaml -f tag=<tag>`, or with no tag for the newest release. A run waits up to ten minutes for a release the index does not show yet, since an index's cache lags an upload by a minute or so.

### Upgrading an older sidecar

A `.lokf/` that ktl-sidecar installed at an earlier release is brought to the newest one by the sync script, not by running the skill's steps again. A request to refresh or update the sidecar is this sync too. Run the skill's copy: an older host's own copy does not know these rules, and a host with a gitignored `.lokf/` has no copy, since Step 5 installs it with the workflows.

```sh
bash <skill>/templates/scripts/knowledge-sync.sh --host . --versions   # the release installed, the skill's own, and the newest
bash <skill>/templates/scripts/knowledge-sync.sh --host . latest       # sync to the newest release this host can take
```

Tell the person the three releases `--versions` names before the sync. The skill's own release is the one that was loaded with it, and a newer one may be out. Sync to the newest, and ask before a sync to an older release. Where the newest is unknown, the index did not answer: say that the sync is to the skill's own release, name it, and say that a newer one may exist.

The sync moves the `ktl` pin, or adds one to a `pyproject.toml` from before the pin, raises that file's `requires-python` floor and its `lokf` and `rust-just` lines to the release's, locks again, and copies every template the host carries. It points the README's link to LOKF's schema at the floor's commit. `--dry-run` first reports what it would do.

On a host with no git, or with a gitignored `.lokf/`, git shows no diff of the sync, so it works in place and writes the diff to `.lokf/.cache/knowledge-sync-vX.Y.Z.diff` for review. Beside a gitignored `.lokf/` it writes no changelog entry and adds no workflow, and it names any file outside `.lokf/` that it wrote, for you to commit.

Then run Step 3's placeholder check and Step 4's validation on the result. The check skips `.lokf/.venv/` and `.lokf/.cache/`: after Step 4 the venv holds the `ktl` package, and with it these templates and their placeholders.

### By hand

The script the workflow runs is yours too. From the host, once the tag exists:

```sh
.lokf/scripts/knowledge-sync.sh --pr v0.47.0       # branch, commit, push and open the pull request
.lokf/scripts/knowledge-sync.sh --branch v0.47.0   # the sync alone, on sync-v0.47.0, with the commit command printed
```

It reads the release from the index your uv settings name, or from `--source <dir>`, a folder of wheels which must hold every package the lock names. `latest` in place of the tag is the newest release the index has for the host's `requires-python`, and a sync to an older release names the newest. `--versions` syncs nothing and names the release the host is at, the one the script came with and the newest. It starts from a clean tree and a new branch name, and takes only a release the index has.

The manifest's `pinned` rule writes the release's `ktl` pin, `requires-python` floor, and `lokf` and `rust-just` lines into `.lokf/pyproject.toml`, adding the pin to a sidecar from before it, and the sync locks again. The host keeps its own name, description and index. A line only rises: a floor, a `lokf` version or extra, or a `rust-just` pin above the release's stays, and one written another way than the template writes it is left alone and reported. The `floored` rule then points the link to LOKF's schema in `.lokf/README.md` at the commit tagged with the `lokf` floor, where the link is a list item of its own, and keeps the rest of the file. It reports a link in any other shape, a link beside a `lokf` line it cannot read the floor from, and under a floor of the host's own, one that does not name that floor's commit.

The manifest's `chosen` rule covers `catalogue.yaml`, the vocabulary the sidecar ships for a domain host. A host that lacks the file gets it for its federation workflow only where the `schema :=` line of `.lokf/justfile` names no other vocabulary, since a bundle validates against one. A host that holds `domain.yaml`, the file's earlier name, has the vocabulary already and gets no second file, whatever its justfile names. It is told so and moves by hand, as ktl-librarian's `references/domain-vocabulary.md` says.

`--dry-run` reads the release and reports what a sync would copy, add and write; the pin is locked in a copy of its files. `--in-place` syncs the files where they are, beside other work in the tree; only the sync's own files, the README aside, must be as committed. Where the README holds uncommitted edits, the commit commands the sync prints stage the README's link alone, with `git add -p`. A host with no git, or with a gitignored `.lokf/`, is synced that way without the flag. In place, the diff goes to `.lokf/.cache/knowledge-sync-<tag>.diff`, or where `--diff <file>` says, as a patch `patch -R -p1` undoes. A diff cannot carry `uv.lock` or a binary file, so each is kept as it was under `<file>.before/`, to copy back.

Run by hand, it copies the workflows too, since you read the diff before you push. Then it runs the sidecar's checks on the synced copies, which are the release's code running on your machine; `--no-checks` skips them, and the pull request's checks run them again. The script reads the release's `knowledge-sync.manifest` and copies what it lists. A rule in it that your copy of the script does not know is reported and left for the next sync, once the copy the release brings is merged.

**Reviewing the pull request.** Read the diff as you would any change to a workflow or a script: the copies are what the host runs. The report at the top names the release, the files that moved and the pin, and says when the run refreshed an earlier diff. The release's own changelog, linked from the entry, says why each file changed. A sync that moves only the pin still deserves the read: it decides what the librarian runs next. The `sync` job's summary holds the script's own lines, among them a copy that differed only on its action pins, which Dependabot bumped in the host first; the template's pins are back until the skills repository bumps them.

A private host should turn harden-runner's egress policy from `audit` to `block` in the `sync` and `lock` jobs, with its package index and GitHub allowed: both reach the index with the host's checkout readable. The pull request's own checks run the release's scripts and site files with a read-only token, so the same holds for the jobs of `knowledge-registrar.yaml` and `knowledge-website.yaml`.

## `knowledge-ingest.yaml`: knowledge outside the repository

A bundle cites what the librarian can read, and the librarian reads the repository. A wiki page, a document on an intranet address, a file in another repository or the output of a command is outside it. The ingest brings a copy in. `.lokf/ingest.yaml` names each source, `knowledge-ingest.sh` fetches it and writes it as Markdown under `.lokf/mirror/<entry id>/`, and `.lokf/ingest.lock.yaml` records what was fetched. A mirror file is repository content: the librarian derives concepts from it as from any tracked file, and names it as the concept's `resource` with the origin as a `sources` entry. [ingest.md](https://w3id.org/ktl/docs/ingest/) in this skill's home repository is the guide to the manifest; this section is the workflow.

It runs weekly (Sundays 04:10 UTC) and on demand, in two jobs:

- **`ingest`** is read-only. It hands the script the secrets whose names start `KNOWLEDGE_INGEST_`, from the `knowledge-ingest` Environment, and not any others, reads the repository's visibility, and runs the host's own `.lokf/scripts/knowledge-ingest.sh`. The script lists each entry, fetches what moved, converts it, writes the mirror and the lock, and refuses what the manifest's caps and the repository's visibility do not allow. It does not start work after 25 minutes, inside the job's 30, and leaves what it did not reach to the next run. The change goes to `publish` as a patch, and the run's summary to the job's page.
- **`publish`** holds the write token and no secret. It refuses a patch that touches anything but `.lokf/mirror/` and the lock, applies it on a clean checkout, commits it as `knowledge-ingest[bot]`, pushes the branch `knowledge-ingest` and opens the pull request, or refreshes the open one. The body is the run's summary and then `.github/PULL_REQUEST_TEMPLATE/knowledge-ingest.md`, whose checklist is the reviewer's.

**One pull request at a time, refreshed until it is merged.** A later run replaces the branch's one commit with today's mirror and writes the body again. A scheduled run also prunes: a mirror file whose source is gone or has left the selection, that no concept cites, and that an earlier run recorded so, is removed, and the diff shows it. A pull request a person added a commit to is left alone. One a person closed without merging is a no: a scheduled run proposes the mirror again only once `.lokf/ingest.yaml` has changed, and a run started by hand proposes it now. The librarian's next run then finds each concept whose mirror file moved in its work list, as it finds any moved source, and reads only those.

### Setting it up

1. Copy `.lokf/ingest.yaml.sample` to `.lokf/ingest.yaml` and replace its examples with your sources. A sidecar installed before the sample existed gets it from ktl-sidecar's repair. Each `auth` block names environment variables, never a value.
2. Store each credential as a secret in the `knowledge-ingest` Environment ([above](#keep-each-secret-in-its-environment)), under the name the manifest gives, such as `KNOWLEDGE_INGEST_ATLASSIAN_TOKEN`. For Confluence Cloud that is an API token with read scopes and an expiry, used as HTTP Basic with the account's email in `KNOWLEDGE_INGEST_ATLASSIAN_USER`; for a repository, a fine-grained token with Contents read.
3. Set the repository variable `KNOWLEDGE_INGEST_ENABLED` to `true`, and turn on *Allow GitHub Actions to create and approve pull requests* under Settings, Actions, General, which the `publish` job needs to open the pull request with the job's own token.
4. Start one run from the Actions tab and read its summary. An entry that says *failed* with a credential's name is a secret not yet set; the run shows each such line as a warning too.

The job's own token opens the pull request, so its checks wait until a person with write access approves them under *Approve workflows to run*; the mirror is text, and the registrar's conventions run on the bundle alone. Merge it, and the librarian's next run reads the mirror.

### By hand

The script the workflow runs is yours too, with the credentials in the environment:

```sh
KNOWLEDGE_INGEST_ATLASSIAN_USER=me@example.com KNOWLEDGE_INGEST_ATLASSIAN_TOKEN=... \
  bash .lokf/scripts/knowledge-ingest.sh --visibility private     # every entry
bash .lokf/scripts/knowledge-ingest.sh --dry-run --only platform-runbooks   # one entry, nothing written
bash .lokf/scripts/knowledge-ingest.sh --prune                   # remove gone and unlisted files no concept cites
bash .lokf/scripts/knowledge-ingest.sh --patch                   # Reference concepts for the entries that ask, for the pen
```

`--visibility` says whether the repository is public or private, which decides whether an `internal` entry may be committed. By hand the script asks `gh` when it is signed in, and otherwise counts the repository as public and refuses internal entries until told. Commit the mirror and the lock with the bundle change, as the person who ran it. A private host should set harden-runner's egress policy to `block` in the `ingest` job, with the sources' hosts allowed, since the host's checkout and its secrets are readable there.

## `knowledge-feedback.sh`: how a reader's gap gets recorded without being read back

It has no placeholders, and it is the one script here that has nothing to do with CI. It adds a Miss or a Disagreement to `.lokf/feedback.md` in an ordinary session. ktl-docent runs a byte-identical copy from its own `scripts/` folder, never this one, so a question does not run code that the repository supplies. This copy serves a person, and an earlier ktl-docent that ran it:

```sh
bash .lokf/scripts/knowledge-feedback.sh [--root <dir>] [--for <login>] <Miss|Disagreement> <text>
```

It inserts the entry above every older one under today's UTC date, creating the file on the first entry anyone records, and prints one line: the kind, the date, and how many entries are now waiting. It does not print an entry's text, the new one included.

That is the point of it. `feedback.md` holds free text from readers who may have no access to the repository, and the script exists so the docent never opens the file and no earlier reader's report reaches its session. ktl-docent's [feedback.md](../../ktl-docent/references/feedback.md) says why in full. The librarian still reads the entries, under its own skill's guards and behind the scheduled workflow's `publish` job; ktl-curator only ever counts them.

Refusals are part of the contract:

- A kind other than `Miss` or `Disagreement` is rejected, since the librarian has no rule for a third.
- `--for` takes a forge login's characters and nothing else. That is the one field a later reader might take as evidence that a named person asked.
- The text is collapsed to a single line, so a caller that passes a paragraph cannot forge a second entry.

It takes a directory lock for the rewrite, so two runs in one checkout cannot drop each other's entry. Exit `2` means nothing was written. Exit `1` means it could not be written: a read-only `.lokf/`, where the docent says the gap out loud instead, or a lock another run holds.

## Customising

Every job runs on `ubuntu-latest` unless the repository variable `KNOWLEDGE_RUNNER` names another runner. Its value is a label, such as a self-hosted runner's, or JSON: `{"group": "acme-runners"}` for a runner group, or `["self-hosted", "linux"]` for a list of labels. A job that runs uv reads the package index the variable `KNOWLEDGE_UV_INDEX` names, as `UV_DEFAULT_INDEX`. With that variable unset, uv reads the index the runner's own environment names. A sync keeps both variables, where an edited workflow comes back as a held change on every sync. The sync's report names a runner or a package index that a workflow set for itself, and the variable that keeps it. Actions are pinned to commit SHAs with a version comment. Bump them with your usual update tooling; Dependabot and Renovate handle SHA pins.

### In a locked-down organisation

- **A self-hosted runner** needs bash, git 2.31 or later, `gh`, `jq`, `zip`, `unzip`, python3 3.11 or later, and GNU coreutils. Each job looks for uv first and keeps the runner's own, so a runner with uv on its image never runs `setup-uv`, which fetches uv from GitHub. `setup-node` downloads Node from GitHub unless the runner's tool cache holds it, and uv downloads a Python where the runner has none.
- **A proxy and its root certificate** go in the runner's environment, in the `.env` file of the runner's folder: `HTTPS_PROXY`, `NO_PROXY`, `NODE_EXTRA_CA_CERTS`, and `UV_SYSTEM_CERTS=true` with `UV_DEFAULT_INDEX` for a package mirror ([portability.md](portability.md#behind-a-package-mirror-or-proxy-or-with-an-old-python3)). The variable `KNOWLEDGE_UV_INDEX` names the mirror where the runner's environment is not yours to set. An npm registry goes in `website/.npmrc`, which a sync leaves alone.
- **An allow-list of actions** needs `step-security/harden-runner` and `astral-sh/setup-uv`, beside GitHub's own `actions/checkout`, `setup-node`, `upload-artifact`, `download-artifact`, `github-script`, `attest-build-provenance`, `upload-pages-artifact` and `deploy-pages`.
- **Private and internal repositories** answer 404 to every request without a credential, and the job's own token reads its own repository alone. A domain host stores `KNOWLEDGE_FEDERATE_TOKEN` for its members ([above](#knowledge-federationyaml-the-workspace-of-a-domain-host)). A host that installs `ktl` from a private index names it `knowledge` in `.lokf/pyproject.toml` (`[[tool.uv.index]]`), and stores its credential as `UV_INDEX_KNOWLEDGE_USERNAME` and `UV_INDEX_KNOWLEDGE_PASSWORD` in the `knowledge-sync` and `knowledge-librarian` Environments. A sync changes only the pin's line.
- **Attestations** of a private repository's release need GitHub Enterprise Cloud and `KNOWLEDGE_ATTEST_PRIVATE` set to `true`. A domain's build verifies each member's.
- **GitHub Pages** serves a private repository's site to anyone unless the site's visibility is set to private, which needs Enterprise Cloud. The deploy jobs warn when it is not.

Four more pins decide what a run installs, and update tools do not move them:

- **The skill.** `.lokf/pyproject.toml` pins `ktl==X.Y.Z`, and `.lokf/uv.lock` holds the package's hashes. The librarian's `uv sync --locked` installs it, checked against those hashes, and the install step copies `ktl-librarian` out of it with the package's own `ktl skills install`. The weekly sync moves the pin.
- **The toolkit.** All three workflows install it with `uv sync --locked`: what `.lokf/uv.lock` names, each file checked against the hash recorded there. A lock that is missing or behind `.lokf/pyproject.toml` fails the step, so commit `uv.lock`, and run `uv lock` in the change that moves the `lokf` floor.
- **The parser.** The Python halves of the conventions script and the pen run with `.lokf/.venv` when it holds PyYAML, so in the workflows they use what `uv.lock` pins. Without such a `.venv`, they install PyYAML through `uv run`, from the dependency block each file carries. That block names one release, and a copy from a newer release of the sidecar moves it. It has no `exclude-newer` date, since many company indexes do not serve upload times and uv drops every file it cannot date. The date goes back in each block once most indexes serve upload times. Where a person's own uv settings apply a date behind such an index, the shell halves lift it but keep the version.
- **The recipe runner.** Where `.lokf/pyproject.toml` names `rust-just`, the workflows run the `just` that `uv.lock` pins, checked by hash. A host that has not added it gets the same version fetched by name. Move the two together, in the pyproject's line and in the workflows' `uvx --from rust-just==` fallback.

## `knowledge-report.sh`: what a program can say about the bundle

It has no placeholders and writes nothing. A trust label, the health line and the librarian's work list are arithmetic over frontmatter and git history, and this script does that arithmetic so that no model has to:

```sh
bash .lokf/scripts/knowledge-report.sh [--root <dir>] [health | labels [<path>...] | worklist | quiet | changes | retrieval --prompt | retrieval <reply-file> | isolated | coverage [--strict] [<dir>...] | coverage --why <path>... | sample [--seed <text>] [--independent <n>] [--automation <n>] | evidence]
```

- With no command it prints the whole report ktl-curator's Step 1 starts from: the health line, every concept's label, the open questions, and the confirmed concepts whose source moved after the confirmation.
- `labels` prints one line per concept, in the shape of ktl-docent's footer.
- `worklist` is where ktl-librarian starts a refresh: the excerpts their files no longer hold, the sources that moved since each concept was derived or last checked, each body that changed since with no stamp, the notes a person left, and how much reader feedback waits. Where a concept quotes a moved source, the entry says whether the quoted passage holds. The lokf toolkit in `.lokf/.venv` finds the passages. Without it, or where git tracks that folder, the list says they were not checked. It also counts the footnoted sources that have no excerpt. It holds paths, dates and sizes, and nobody's words. It names two kinds of item apart, since the librarian acts on neither: a moved source its own question already covers, and what a person declined by closing the workflow's pull request.
- `worklist` names each concept with a current refutation: its path, whether a person or automation refuted it, and the day. It does not print the reason, which is text that a program did not write. A refutation that a declined pull request had before it is named with the declined items alone, until another refutation follows.
- `worklist` names apart each refutation by a person that an edit ended, where the edit was made from a commit that did not hold the event. An edit ends a refutation by its time alone, so a run that read the default branch before a send-back was merged ends it with no answer. The run record names the commit that a scheduled run read. With no record, the commit that recorded the edit decides. The entry goes when a stamp follows the event, or a person confirms the concept.
- `worklist` names each concept that the ledger of readers' questions names more than once, with the count. A question about a part counts for its whole too, by `isPartOf`, so a concept that was split keeps its count.
- `worklist` ends with each concept whose body is over 32768 bytes, the largest first, for the librarian to split. The body is every byte after the line that closes the frontmatter. The environment variable `KNOWLEDGE_CONCEPT_BYTES` sets another limit, for the list and for the line the pen prints when it writes such a body. The librarian workflow takes it from the repository variable of that name. The list leaves out a retired concept, and one that a person declined, until it changes. A long body does not fail a check or make `quiet` busy.
- `quiet` exits 0 when nothing waits for the librarian and 1 when work does, with one line of counts. The two kinds the work list names apart do not count, and the line says how many it set aside. A bundle that git has no full history of is never quiet. In a clone whose settings do not fetch the run records, the line says so. The wrapper asks it before a scheduled run.
- `quiet` counts a note while its commit comes after the one that recorded the concept's latest stamp, or after the one the librarian's run read to write that stamp. So a note the librarian has read waits for the curator alone. A concept with a current `refuted` event counts by the same rule, from the commit that first held the event's time, so an event with no `at` does not count. So does a concept with a person's refutation that an edit ended, where that commit comes after the one the edit was made from. A squash merge can put a stamp and the send-back that followed it in one commit. There, a refutation counts unless its time is earlier than the stamp's, and a note, which gives a day and no time, counts from the day of the stamp on.
- `changes` says what the working tree does to the record against `HEAD`. It names each confirmed concept the change touches, and says how that concept reads afterwards: still confirmed, edited since that confirmation, or removed. It also names each concept whose refutation the change ends, with who refuted it and the day, so that a reviewer can check that the change answers the reason. The librarian workflow's `publish` job fills its pull request from it.
- `retrieval` measures what the index promises, and the next section covers it.
- `isolated` reads the bundle as a graph, and names each concept that no relation joins to another and each small group joined only to itself. It leaves out retired concepts, an `Organization`, a `Person` and the sources map. The work list shows ten, which take turns by month, and leaves out a concept a person declined until it changes. The whole report shows the counts. A concept that stands apart does not fail a check, take a stamp or make `quiet` busy, since its source might not state a relation.
- `coverage` counts, per top-level folder, the tracked files that no path in a concept's `resource` or `sources` covers. It lists them under a folder you name, or under `.` for the whole tree. A file git would add but does not track yet is counted apart, since a concept names only a path git tracks. `coverage --why <path>` names each concept that names the path or a folder above it, and each that leaves it out. A file only a concept's `exclusions` account for is counted apart, as left out on purpose, and never fails `--strict`. `--strict` exits 1 when a tracked file in scope is named by nobody, when a folder you name has no tracked file, and when it cannot count, so a check built on it never passes by default. It is ktl-librarian's sweep for orphans, and it does not make a scheduled run busy.
- `sample` draws the lists the curation policy asks for: concepts confirmed by a person, for a second person to re-check, and concepts checked by automation only, for a person to check. It orders each list's concepts by the SHA-256 of a seed, one space and the path, lowest first, and takes the first n. The seed is `--seed`, or today's date in UTC, and the first line states it. The sizes are `--independent` and `--automation`, or the policy's `Independent re-check:` and `Automation re-check:` lines. It also counts the confirmed concepts a second person has re-checked. The whole report prints the same lists when the policy asks for one. It needs `sha256sum` or `shasum`, and exits 2 on a host with neither.
- `evidence` prints a tab-separated table for an auditor's spreadsheet: one row for each concept's `generated` record and one for each `verified` or `refuted` event. Its `check` column marks a person's `verified` event as `first`, `same-person` or `second-person`. It reads frontmatter only, so the same bundle always gives the same bytes.

A source has moved when the newest commit holds other content for it than the commit that recorded the event it is compared with, or when it carries an edit not yet committed and the concept does not. History names the two commits, and a clock does not. The script compares what they hold, and does not compare their order: a source changed in that same commit has not moved, and one that a merge commit changed afterwards has. That is the file's history and not its meaning: only reading the source says whether a fact changed. A source that is not a file of the repository, such as a web address, is not compared, and the work list names each one. Without git, or with a shallow clone or a gitignored `.lokf/`, the script says the sources were not compared.

For an event that a run of the scheduled librarian wrote, the script starts from the commit the run read, which [the run record](#the-run-record) names, and not from the merge of its pull request. A source that changed while the pull request waited has moved, and so has the concept's own body when somebody else edited it meanwhile. What the run itself wrote, in the bundle and its two ledgers, has not; a change the merge brought to any other file was somebody's correction on the pull request, so it has. With no record, the script starts from the merge. An event is the run's when a process wrote it at the time the record names as `stamped_at`. A record of an older run has no such time, and an event between that run's start and end is then the run's, so a stamp from a session of your own in those minutes counts as the run's.

It needs bash and awk, and uses git where there is one. It runs wherever the other scripts here run, and in a workflow job that installs nothing, which is why `publish` can run it.

### The retrieval score

ktl-docent chooses what to open from `index.md` alone, and a concept's `description` is written so that it can. The score measures that. Set the `KNOWLEDGE_RETRIEVAL` repository variable to `true`, and each scheduled run that changes the bundle makes one more agent call:

1. `retrieval --prompt` builds one prompt: the root index's entries, and the questions readers asked, from the ledger in `.lokf/questions.md`.
2. The wrapper has the agent answer it from an empty directory, so the index is all it has. A call that changes anything in the checkout refuses the run.
3. `retrieval <reply-file>` scores the reply by program. A question counts when a concept the ledger names for it is among the first three paths the reply gives, or a part of one by `isPartOf`: a split moves an answer to a part, and the ledger is never edited. A question whose every concept has left the bundle is not asked, and the score says how many were left out. What a reply is scored against comes from the ledger alone, never from a line of the reply.

The pull request carries the one line, as `n of m`. With no question on file there is no call and no line. The score reports and gates nothing: a person merges.
