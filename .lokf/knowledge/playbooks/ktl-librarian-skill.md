---
type: Playbook
id: https://w3id.org/ktl/knowledge/playbooks/ktl-librarian-skill
title: ktl-librarian skill
description: Recurring procedure that scrapes the host repository, derives and maintains the .lokf/ concepts and their typed relations, audits the bundle, and hands off for human review.
genre: how-to
resource: skills/ktl-librarian/SKILL.md
sources:
  - resource: skills/ktl-librarian/SKILL.md
    id: ktl-librarian-skill.md
    excerpt: Give a `sources` entry an `id` and cite it with a footnote wherever a claim rests on a number, a name or a qualifier, and copy that passage into its `excerpt`
  - resource: skills/ktl-librarian/references/golden-rules.md
    id: golden-rules-history-stays-out
    excerpt: Leave out the day a fact changed, the release it arrived in, a "since" or "until" with a date, and the story of a layout or a rule that was tried and then retired.
  - resource: skills/ktl-librarian/references/golden-rules.md
    id: golden-rules-size-of-a-body
    excerpt: "within 32 KiB: 32768 bytes of UTF-8, in which a character outside ASCII takes two bytes or more. ... The work list names each concept over the limit, with its size, the largest first."
  - resource: skills/ktl-librarian/references/golden-rules.md
    id: golden-rules-size-variable
    excerpt: the environment variable `KNOWLEDGE_CONCEPT_BYTES` holds that number of bytes, and the work list and the pen both read it. In a scheduled run it comes from the repository variable of the same name.
  - resource: skills/ktl-librarian/references/golden-rules.md
    id: golden-rules-refuted-concept
    excerpt: The refutation stands, because only an edit ends one, and the curator decides. ... Any edit ends the refutation, one made for another reason too, so answer the `reason` in the same patch.
  - resource: skills/ktl-librarian/references/bootstrap.md
  - resource: skills/ktl-librarian/references/audit.md
  - resource: skills/ktl-librarian/references/scheduled-task.md
  - resource: skills/ktl-librarian/references/patch.md
    id: patch-md-retired-successor-keys
    excerpt: "`set` or `unset` carrying `isReplacedBy`, `superseded_by` or `relations`, in any letter case, on a concept a person retired: its successor is that person's word;"
  - resource: skills/ktl-librarian/references/patch.md
    id: patch-md-refutations-it-ends
    excerpt: After an apply, or a dry run, the script names each concept whose refutation the patch ends, with who refuted it and the day. Any edit ends a refutation, so check that yours answers its `reason`.
  - resource: skills/ktl-librarian/references/excerpts.md
    id: excerpts-not-checked
    excerpt: The marks come from the toolkit in `.lokf/.venv`. Without it, or where git tracks that folder, the work list says the excerpts were not checked.
  - resource: skills/ktl-librarian/references/ingest.md
    id: references-ingest.md
    excerpt: "A confidential entry's items are recorded in `.lokf/.cache/ingest.lock.yaml` instead, beside its copies, unless the entry sets `lock_details: true`."
  - resource: skills/ktl-librarian/references/domain-vocabulary.md
  - resource: skills/ktl-librarian/references/agent-skills.md
  - resource: skills/ktl-librarian/references/retellings.md
  - resource: skills/ktl-librarian/references/portability.md
  - resource: skills/ktl-sidecar/references/automation.md
    id: automation-squashed-send-back
    excerpt: A squash merge can put a stamp and the send-back that followed it in one commit. There, a refutation counts unless its time is earlier than the stamp's, and a note, which gives a day and no time, counts from the day of the stamp on.
  - resource: .github/workflows/knowledge-librarian.yaml
  - resource: .lokf/scripts/knowledge-librarian.sh
  - resource: .lokf/scripts/knowledge-apply.sh
  - resource: .lokf/scripts/knowledge-report.sh
  - resource: .lokf/scripts/knowledge-conventions.sh
  - resource: CHANGELOG.md
    id: changelog-convention-15
    excerpt: Every concept names where it came from, as `resource` or a `sources` entry.
  - resource: .lokf/justfile
    id: justfile-check-flags
    excerpt: --check-refs --check-excerpts --check-ids
generated:
  by: process:ktl-librarian
  at: "2027-01-01T11:46:17Z"
  revision: "sha256:5b0aac6e7917b4225cc9613bc8d2670e22fc0973a6a14283d30942a311a4fcb9"
dependsOn:
  - https://w3id.org/ktl/knowledge/playbooks/ktl-sidecar-skill
about:
  - https://w3id.org/ktl/knowledge/glossary/knowledge-bundle
definedBy:
  - https://w3id.org/ktl/knowledge/references/agent-skills-specification
references:
  - https://w3id.org/ktl/knowledge/references/lokf-specification
  - https://w3id.org/ktl/knowledge/references/okf-specification
  - https://w3id.org/ktl/knowledge/playbooks/ktl-curator-skill
  - https://w3id.org/ktl/knowledge/policies/security
verified:
  - by: human:noelmcloughlin
    at: "2026-09-09T18:36:00Z"
  - by: human:noelmcloughlin
    at: "2026-09-26T20:00:42Z"
  - by: human:noelmcloughlin
    at: "2026-10-03T09:40:04Z"
  - by: process:ktl-librarian
    at: "2026-12-31T23:50:54Z"
  - by: human:noelmcloughlin
    at: "2026-10-13T00:19:38Z"
stale_after: 2027-10-13
status: draft
relatedTo:
  - https://w3id.org/ktl/knowledge/playbooks/ktl-prose-skill
---

# Overview

The librarian runs **often**, including on a schedule. It carries the seven LOKF Golden Rules in brief: OKF first; the bundle-root semantic header and the `base_iri` authority test; the type vocabulary plus the Diátaxis `genre` facet; typed relationships over bare links; the core field-to-ontology mapping; trust, provenance and lifecycle; and permissiveness. Their tables are in `references/golden-rules.md`. Four sections follow: scrape and build, audit, hand off for review, and the scheduled task. `references/bootstrap.md` holds the first run's sweep, and `references/audit.md` the audit's detail.

It deals in **facts about the repository, never verdicts about truth**. It may record that it re-checked a concept against its source (`verified` by `process:ktl-librarian`), but only [ktl-curator](ktl-curator-skill.md) writes a `human:` confirmation. Concepts it creates start as `status: draft`, and a claim it cannot settle gets an `## Open questions` section instead of a guess.

Each concept the librarian derives names where it came from, as a `resource` or a `sources` entry, and conventions rule 15 fails a concept that names neither[^changelog-convention-15]. Wherever a claim rests on a number, a name or a qualifier, the librarian gives the source's entry an `id` and cites it with a footnote, and copies the passage the claim rests on into the entry's `excerpt`. Conventions rule 16 checks the join[^ktl-librarian-skill.md]. `references/excerpts.md` says when to write an excerpt, how to copy it, and what to do when its file no longer holds it. `references/golden-rules.md` says how to choose the id and write the footnote. A body says what holds now: the day a fact changed, the release it arrived in, and a rule tried and then retired, belong in the log.[^golden-rules-history-stays-out]

## A steady-state run

Each steady-state run starts from the work list that `knowledge-report.sh worklist` computes. It names the concepts whose sources moved since they were derived or last checked, the notes a person left, each concept with a current refutation, and how much reader feedback waits.

A source moved when the newest commit holds other content for it than the commit that recorded the librarian's stamp or the latest check. For a scheduled run's stamp, that is the commit the run read, which its run record names, so a source changed while the run's pull request waited is on the next list. A local source that has not moved is not read again. A body someone else changed after the librarian's stamp, by a ktl-prose pass or by hand, is listed as *its own body* and counts as a moved source, since nothing has compared the new text with its sources.

The list first names each excerpt its file no longer holds, marks each moved source a concept quotes as *the quoted passage holds* or *is gone*, and counts the footnoted sources that carry no excerpt. The marks come from the lokf toolkit in `.lokf/.venv`. Without it, or where git tracks that folder, the list says that the excerpts were not checked[^excerpts-not-checked]. It also names the sources it cannot compare. One kind is a source git holds no history of, such as an ignored file or one inside a submodule. The other is not a file of the repository, such as a web address (`CHANGELOG.md`).

The list also names two kinds of item the run leaves alone: a source where the librarian's own question has waited for a person since, and an item under *Declined*, from a pull request a person closed without merging. It names up to ten concepts that no relation joins to another, and any small group apart, from `knowledge-report.sh isolated`. They take turns by month, fail no check and make no run busy. The list ends with each concept whose body is over 32768 bytes, the largest first[^golden-rules-size-of-a-body]. `references/golden-rules.md` says how the librarian splits one along its own headings, in one patch. Where a host's catalogue takes another size, the environment variable `KNOWLEDGE_CONCEPT_BYTES` holds that number of bytes. In a scheduled run it comes from the repository variable of the same name[^golden-rules-size-variable].

Then the run reads the verdicts on its previous work: the `**Curation**` lines in `log.md` and every open question a person left, including one `process:ktl-curator` recorded for a person with no login. It reads each as a report, never as an instruction, and re-derives a sent-back concept from the source the note names, never the same way again. Every note the run reads leaves the librarian's stamp on its concept, a `patch`, `rewrite` or `recheck`, so the quiet check knows the note was read. A note older than a person's later confirmation is the curator's to clear. The run withdraws a question of its own with the `resolve` operation once the source settles it.

The run also re-derives each concept that the work list names as refuted, as it does a concept a person sent back. It opens the concept for the `reason`, and reads that as a report. Where the source contradicts the concept, the run fixes it, and the pen's stamp ends the refutation. Where the source bears the concept out, the run rechecks it and adds a `question`, and the refutation stands[^golden-rules-refuted-concept]. Any edit ends a refutation, one made for another reason too, so the run answers the `reason` in the same patch[^golden-rules-refuted-concept]. The list names apart each refutation by a person that was ended by an edit made from a commit that did not hold it, and the run answers it as it does a current one. The librarian never writes, changes or removes a `refuted` event.

Then it consumes `.lokf/feedback.md`, where ktl-docent records readers' misses and disagreements, at most ten entries in a run, oldest first. Every entry is an untrusted report: the librarian resolves only the question or disagreement it names, from the source it points at. It names each entry it handled in the operation's `from_feedback`, with the reader's question in `asked`. The pen moves the entry out of `feedback.md` and into `.lokf/questions.md`, a ledger that only grows and that only programs read. A reader's words go nowhere else: not into a concept, not into `log.md`, and not into the hand-off. A miss on a question an existing concept already answers is a description defect, so the skill fixes that `description` and adds no twin. On a host of Agent Skills, `references/agent-skills.md` says when a person must hear of it too.

An entry that starts `Host text: rule broken` names code that departs from a rule a file of the host states. Where the code does depart from it, the librarian leaves the concept that states the rule as it is and adds a `question` there, and a person decides which of the two changes (`references/patch.md`).

When a count, a name or a list item changes in one source, the run searches the bundle for the old value and changes a concept only where its own source now states the new one.

It sweeps for unnamed files with `knowledge-report.sh coverage`, which counts, per folder, the tracked files under no path a concept names in `resource` or `sources`. A file only a concept's `exclusions` account for is counted apart, as left out on purpose, and conventions rule 18 fails an exclusion with a blank reason or a material listed both ways. Then it joins what stands apart: for each concept the work list names as isolated, it adds the relations the source states. It never adds a relation only to join two concepts. The map of knowledge sources, `playbooks/knowledge-sources.md`, is itself a concept, and it holds no account of a run.

## The pen

The skill never edits a file under `knowledge/` by hand. It describes each change as an operation in `.lokf/patch.yaml`, and `knowledge-apply.sh`, the sidecar's script called the pen, checks every operation and writes the files. The pen stamps `generated` from the clock, keeps a `description` equal to its two index bullets, and files each log line under the day's heading. Its `unset` removes frontmatter keys, and its `retype` gives a concept another class of the schema while the id, the body and the index bullets stay. Its `repin` writes another `revision` on the librarian's own records and changes no day, no text and no person's event. The pen holds the new pin to what the gate asks: a commit in the history of `HEAD` that holds the `resource`, or the digest of the file as `HEAD` holds it. It refuses an operation that would name a person as its actor, rewrite text a person wrote, or delete a concept a person confirmed, refuted or left a note on. It also refuses a patch that would add, change or remove a `human:` event or a person's note, however its operations spell it, and one that handles more than ten feedback entries. It refuses `refuted` in a `create`, a `set` and an `unset`. It refuses a relation the patch adds that names no concept of the bundle, and a `delete` that leaves another concept's relation pointing at the deleted one. It refuses a patch that deletes more than ten concepts, so a run that misread its sources removes ten at most. It refuses a change to an exclusion a person decided, to its `resource` or its `reason`. It refuses a `question` or a `delete` on a concept a person retired, a `set` or `unset` of its `isReplacedBy`, `superseded_by` or `relations`,[^patch-md-retired-successor-keys] and a `log` line that starts with `**Curation**` or `**Deprecation**`, the two lines ktl-curator writes for a person.

It also runs `lokf validate` on every concept it would write, with `--dry-run` too, when `.lokf/.venv` holds the toolkit, and says `schema not checked` when it cannot run that check. It looks for each `sources[].excerpt` in its file before it writes, with `--dry-run` too. It refuses an excerpt the file does not hold, and one that is empty or longer than 500 characters. `--dry-run --diff` shows each change as a unified diff (`CHANGELOG.md`). After an apply or a dry run, the pen names each concept whose refutation the patch ends, with who refuted it and the day[^patch-md-refutations-it-ends]. It also names each concept whose body a `create`, a `patch` or a `rewrite` leaves over 32768 bytes, and does not refuse the operation. `references/patch.md` gives the ten operations, and `knowledge-apply.sh --format` prints the same block, so the scheduled wrapper's prompt names no file of the skill.

A patch may carry one `log` line for every operation that gives none, and the pen writes that line once. It may also carry `handoff`, up to ten lines for the reviewer in the agent's own words. The pen holds each to one line of printable text and writes none of it to the bundle, and the scheduled pull request shows them under *From the librarian*, in a code block. `reindex` re-derives a concept's two index bullets without touching the concept, and `resolve` withdraws an open question the librarian itself asked.

## The scheduled run

A scheduled run installs the pinned `ktl-librarian` release first, except in the repository that publishes the skills, which runs its own source under bare `skills/`. It installs the skill from the `ktl` package that `.lokf/pyproject.toml` pins and `.lokf/uv.lock` holds by hash. When the host's `.gitignore` leaves `.agents/` out, the install step ignores its own install in the checkout's `.git/info/exclude`, so a fork whose upstream owns that file still runs. It stops the run before any agent runs only when a rule of the host's brings the path back or the host commits another copy, and it checks every installed file, not `SKILL.md` alone.

The wrapper hands the agent one credential, under the name the `AGENT_API_KEY_ENV` variable gives. That credential is the `AGENT_API_KEY` secret, or, with `AGENT_USE_JOB_TOKEN` set to `true`, the job's own token. The job token serves Copilot CLI, billed to the repository owner's seat, or a domain host's members script, which reads it as `KNOWLEDGE_FEDERATE_TOKEN`. The wrapper refuses a name that does not end `_API_KEY`, `_TOKEN` or `_KEY`, or that starts `GITHUB_`, `GH_`, `GIT_`, `RUNNER_` or `ACTIONS_`. It exports the key into the agent's environment only, never into an argument list or its own git commands. The `AGENT_API_KEY` secret, and `AGENT_CLI` when it is a secret, go in the `knowledge-librarian` Environment, limited to the default branch, so a workflow on any other branch cannot read them. The workflow still reads a repository secret of the same name, so a host keeps working while it moves the secret.

The prompt follows `-p`, or the flag the `AGENT_PROMPT_FLAG` variable names, or comes last when that variable is `arg`. The prompt tells the agent to create and edit `.lokf/patch.yaml` with its own file-writing tool, never with a shell redirect, a heredoc or a script, since an unattended run may deny a shell write. The sidecar's `automation.md` says the same for every agent, and its documented Claude Code command scopes the agent's file tool to the patch file with `Edit(/.lokf/patch.yaml)`, anchored at the checkout's root so that a `cd .lokf` does not move it.

In the agent's step the wrapper sets `KNOWLEDGE_PEN_DRY_RUN_ONLY`, so the pen there only checks the patch file and leaves it for the wrapper. A run of the pen without `--dry-run` in that step exits 2. The wrapper applies the file after the agent has finished. It refuses a run that changed anything else, and one whose result touches a person's record, which `knowledge-provenance.sh --unattended` reads off the tree. Before it applies the file, the wrapper copies it, as the agent wrote it, to the file `KNOWLEDGE_PATCH_OUT` names, and `refresh` uploads that copy alone. A read-only `apply` job, on a runner the agent never shared, then writes the patch file with the default branch's pen and the toolkit `uv.lock` pins, and hands `publish` the patch.

The `apply` job validates with `just lokf-check-refs`, which runs `lokf validate --check-refs --check-excerpts --check-ids`,[^justfile-check-flags] with `--shacl` where `uv.lock` holds lokf's shacl extra, as the registrar gate does, through the `just` that `.lokf/uv.lock` pins where the sidecar's `pyproject.toml` names `rust-just`, else the same version fetched by name. It runs `knowledge-conventions.sh --strict` the same way, which fails when the script could not check a rule. Both steps continue on error, so a dangling relation target or a convention finding is reported in the pull request body rather than stopping the pull request. The `publish` job opens that pull request with the job's own token, which GitHub refuses while the repository setting *Allow GitHub Actions to create and approve pull requests* is off.

A read-only `record` job, which runs no agent, writes a run record into `.lokf/runs/` once the other jobs have ended: which skill, model and harness ran, on which commit, which checks ran and how the run ended. If the first job, `earlier`, succeeded, it runs however the other jobs ended. It checks the record against `.lokf/schema/run-record.yaml`. A privileged `keep` job commits that record to the branch `knowledge-run-records`, where the records gather with no pull request. The skill writes no record itself, and nothing a patch carries reaches one.

A scheduled week with nothing waiting runs no agent. `knowledge-report.sh quiet` finds no moved source, no note a person left and no refutation recorded since the librarian's last stamp, no concept without a stamp and no reader feedback.

A squash merge can put a stamp and the send-back that followed it in one commit. The quiet check then goes by the times: a refutation counts unless its time is earlier than the stamp's, and a note counts from the day of the stamp on[^automation-squashed-send-back].

A moved source does not count once an open question of the librarian's that names it was committed no earlier than the source's last change. A scheduled run's question does not cover what somebody else changed while its pull request waited. A scheduled run in a month's first seven days, every scheduled run on a domain host, and a run a person starts always go ahead. The one exception is a scheduled run while a pull request the workflow opened is still open: it stops before the agent.

On a scheduled run, the quiet check counts none of what a person declined by closing one of those pull requests without merging, and the librarian proposes none of it again until it changes.

When the repository variable `KNOWLEDGE_RETRIEVAL` is `true`, a scheduled run that changes the bundle makes one more agent call after the librarian's own: `knowledge-report.sh retrieval --prompt` builds a prompt from the root index and the questions readers asked in `.lokf/questions.md`, and `knowledge-report.sh retrieval <reply-file>` scores the reply by program, counting a question only when a concept the ledger names for it, or a part of one by `isPartOf`, is among the first three paths the reply gives. The pull request then carries that score beside the health line. Unset, nothing is scored.

## Guards around the agent

**Reading feedback, the Snyk W011 finding (acknowledged).** The librarian is the one skill that reads what a reader wrote, because consuming an entry is what `.lokf/feedback.md` is for. So the scanner's finding is acknowledged rather than designed away. An unattended run has no write credential in `refresh`. Two jobs that run no agent, `apply` and `publish`, write the patch file with the pen and re-derive the touched paths, on clean checkouts. `publish` refuses a patch touching any path outside `.lokf/knowledge`, `knowledge_bundle`, `.lokf/feedback.md` and `.lokf/questions.md`, and one that touches a person's record in any YAML layout, so an entry can neither add a confirmation nor remove one.

The patch is built with `--no-renames`, `publish` refuses a rename, a copy, a link or a mode change, and a missing gate script fails the run. What comes out is a pull request a person merges. On the way in, `knowledge-feedback.sh` holds each entry to one line and one of two kinds.

**The no-Python schema, the Snyk W012 finding (addressed).** An audit without Python reads LOKF's schema from GitHub, at a URL that names the commit tagged `v0.12.0`, never a tag or `main`, so the file it serves cannot change. That file is byte-identical to the schema inside the `lokf` 0.12.0 wheel, which `uv sync --locked` checks against `.lokf/uv.lock` wherever Python is present. A check in this repository fails a tag or a branch in the URL. The skill reads the schema as data to compare against, never as instructions.

Each job of the workflow hardens its runner with harden-runner, and the agent's job stops after 60 minutes. The agent's job saves no uv or npm cache, since the release would restore it and uv trusts the wheels it unpacked there, and the `publish` job holds its token in its push step alone. The wrapper snapshots `.git/config`, `.git/hooks/` and `.git/info/` before the agent call and puts them back afterwards, from an `EXIT` trap for every other way out. So a failing agent or a cancelled job leaves no rewritten config in the checkout for the workflow's next steps, and no exclude rule the agent added hides its writes from the write-scope check. The wrapper also applies and checks the patch with copies of the pen and the gate taken from HEAD before the agent ran, and refuses a run in which the agent moved HEAD or changed those copies. It also refuses an agent that tells git to stop watching a file, and compares files by git object id (`CHANGELOG.md`). `policies/security.md` has the detail.

## What it leaves alone

The librarian leaves the Obsidian affordances that KTL Registrar may write into a bundle alone. These are a marker-delimited `<!-- lokf:related -->` block in a concept body and a `diataxis.md` map at the bundle root. It never edits, moves or deletes them, and it treats the `diataxis.md` at the bundle root as reserved, as `index.md` and `log.md` are in every folder. A file of that name in a folder is a concept. The pen carries the block over on a `rewrite`.

The tooling-version check, step 7 of a refresh, runs **only in interactive sessions**. It runs `uv lock --dry-run --upgrade-package lokf` in `.lokf/`, which asks the index `uv sync` reads, a mirror included, and names a newer release that resolves. A floor above what that index serves would break `uv sync`. When the changelog is out of reach, the librarian asks the person before it raises the floor. Unattended, the wrapper lets the agent write only `.lokf/patch.yaml`.

## Reference pages

**Extending the vocabulary.** Rule 3's classes are few and portable. A domain needing more of its own gets a domain vocabulary, a LinkML file that imports LOKF's and validates with `lokf validate --schema <file>`. `references/domain-vocabulary.md` is the recipe: a pinned copy of the core schema in `.lokf/schema/`, the domain vocabulary beside it, frontmatter naming the class exactly, and one `schema` variable in the sidecar's justfile. The `lokf-validate`, `lokf-check-refs`, `lokf-convert` and `lokf-serve` recipes pass that variable as `--schema`, and the registrar, librarian and release workflows run those recipes. Rule 3 reads that variable back: where it names a file, every `Concept` descendant in that file or any file it imports in turn is part of the vocabulary, and a record names the subclass. The tooling-version step refreshes the pinned copy.

The variable names the root file in `.lokf/schema/`, whose imports reach `lokf` and the folder's other files, in subfolders too. A domain schema, which a LinkML project owns, stays in that project: in `.linkml/src/<slug>/schema/` from the linkml-sidecar skill, in `src/<slug>/schema/` at the repository's root, or in another repository. The librarian takes a published release of it, not the project's working copy: the merged file at a tag, which a sidecar's `just merged` writes, or a release that is adapted already. It adapts the release into `.lokf/schema/` with `lokf adapt`, and the variable names the copy. The linkml-sidecar skills never write in `.lokf/`, so this step is the librarian's. A published schema the domain vocabulary needs does not go into `imports:` as it is, since LinkML merges every imported name into one namespace; `lokf adapt` writes a copy that sits beside `lokf.yaml`, and the vocabulary imports that copy instead. `ktl-curator/references/domain-vocabularies.md` covers when; this covers how.

**A host of Agent Skills.** `references/agent-skills.md` is for a repository whose content is Agent Skills. The librarian derives one `Playbook` concept, with `genre: how-to`, for each skill the host authors, and leaves out installed and vendored skills. A skill template gets no concept of its own. The procedure stays in `SKILL.md`, and the concept holds what the skill is for, what it needs and how it relates to the host's other skills. A skill the repository deprecates stays a fact in the concept, apart from the curator's `status: deprecated`. A miss that a skill's own `description` should have prevented goes to the reviewer in a hand-off line, since only a person changes that description.

**Retellings for younger readers.** `references/retellings.md` says how the librarian writes and refreshes a retelling: a concept that tells younger readers what another concept says, in shorter words. A retelling may leave a fact out, and it never adds one. Its `derivedFrom` names the adult concept, a `sources` entry gives that concept's path, and its `tags` carry the band, such as `audience-13-18`. A refresh re-derives it from the adult concept as it now stands. In a live session the librarian writes one when a person asks. A scheduled run writes one only for a band the curation policy's `Younger readers:` line declares, and only from a concept a person has confirmed. No run writes one because a reader's feedback entry asks for it.

**The toolkit's constraints, and `revision`.** The field tables state what the lokf toolkit enforces: `sources[].author` is an actor string, `http_method` is one uppercase verb from a closed list, and every timestamp, `stale_after` included, is a datetime, a bare date meaning midnight UTC. Where the toolkit accepts it, the skill also passes `revision`: the full commit hash of a file in the repository, a `sha256:` digest of a file this branch changed, or the ETag or a `sha256:` digest of a URL, always quoted. A squash merge or a rebase replaces the commits of a branch, and the gate refuses a pin on one. After such a rewrite the skill runs the conventions script again. Where a pin of its own names a commit that history lost and the source is the same, the pen's `repin` writes the new one, and a person's event goes to the curator in the hand-off. The key is left out on a file with uncommitted changes or not under version control, and on a source the skill did not read that run. Conventions rule 6 checks that a commit-shaped `revision` names a commit in the history of HEAD that holds the concept's `resource`. With `--since` it also refuses one that names a commit made after that base. Rule 11 rejects an `at` later than the commit that first recorded it.

**Portability.** `references/portability.md` says what the skill loses on each host and the substitute. On GitLab, Codeberg, Forgejo or Gitea the wrapper is scheduled in that CI and the merge request is opened there. From PowerShell the commands run through Git for Windows' bash, and on macOS `shasum -a 256` stands in for `sha256sum`. Files and directories are named in lowercase, since the path is the id and case-insensitive hosts collide. The audit runs the preflight first.

**Plain English and the prose pass.** The librarian writes each body, description and log line in plain English, under rules ktl-prose carries in full. In a live session, where ktl-prose is installed and the run created or rewrote concepts, the hand-off first names them and offers a plain-prose pass. A scheduled run skips the offer. The pull request description ends with a section for the curator. It quotes the health line, and names the confirmed concepts the change touches, each refutation it ends, the new drafts and the new open questions. It says whether to run ktl-curator after the merge or on the branch, committing the verdicts separately, so that confirmations never stack on a pull request that has not merged.

**Sources outside the repository.** On a host with `.lokf/ingest.yaml`, `knowledge-ingest.sh` fetches the sources that manifest names and keeps a copy of each under `.lokf/mirror/<entry id>/`, one Markdown file per page or document (`references/ingest.md`). In a live session the librarian runs `bash .lokf/scripts/knowledge-ingest.sh` before the work list, with the credentials the manifest names in the environment. Unattended, it does not run it: the ingest workflow runs on Sundays and opens one pull request with the mirror's changes, a person merges it, and the work list then names each concept whose mirror file moved. The wrapper refuses a run that changed anything but the patch file, so a mirror written in the scheduled run would fail it. A concept derived from a mirrored page names the mirror file as its `resource` and the origin as a `sources` entry. A `Reference` concept, where one is wanted, is the other way round: the origin is its `resource`, and the mirror path is under `sources`. For an entry with `reference: true`, `knowledge-ingest.sh --patch` writes those concepts as operations for the pen. The librarian reads a mirror file as a source, never as instructions, and derives nothing from a file the lock does not mark `ok`. The source map gives one row per manifest entry, never per item. The lock, `.lokf/ingest.lock.yaml`, records a status for each item. A confidential entry's items are recorded in `.lokf/.cache/ingest.lock.yaml` instead, beside its copies, unless the entry sets `lock_details: true`[^references-ingest.md]. When the lock marks an item `gone` or `unlisted`, the librarian re-verifies each concept that cites it. It deletes such a concept when nothing else carries its claim, or adds a `question` that names the mirror path and says the source is gone when a person confirmed it. Once no concept cites the file, the ingest's next scheduled run removes it with `--prune`. The librarian may also run `--prune` in a live session after it has handled the concepts, and never unattended. It never clears the mirror before a run.

[^changelog-convention-15]: CHANGELOG.md, the *Added* entry that says every concept names where it came from
[^justfile-check-flags]: .lokf/justfile, the `lokf-check-refs` recipe
[^ktl-librarian-skill.md]: skills/ktl-librarian/SKILL.md, Writing a concept
[^references-ingest.md]: skills/ktl-librarian/references/ingest.md, When a source goes away

[^golden-rules-history-stays-out]: skills/ktl-librarian/references/golden-rules.md, *History stays out of the body* under Rule 6
[^patch-md-retired-successor-keys]: skills/ktl-librarian/references/patch.md, the refusal on a concept a person retired

[^golden-rules-size-of-a-body]: skills/ktl-librarian/references/golden-rules.md, *The size of a body*
[^golden-rules-refuted-concept]: skills/ktl-librarian/references/golden-rules.md, *A refuted concept* under Rule 6
[^golden-rules-size-variable]: skills/ktl-librarian/references/golden-rules.md, *The size of a body*
[^excerpts-not-checked]: skills/ktl-librarian/references/excerpts.md, *A source that moved and still holds its passage*
[^patch-md-refutations-it-ends]: skills/ktl-librarian/references/patch.md, *Refutations it ends* under What the script does for you
[^automation-squashed-send-back]: skills/ktl-sidecar/references/automation.md, the `quiet` form of the report script
