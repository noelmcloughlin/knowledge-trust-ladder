---
type: Policy
id: https://w3id.org/ktl/knowledge/policies/threat-model
title: Threat model
description: "The security design shared by every lmodel repository and six noelmcloughlin repositories, the three KTL ones among them, which each SECURITY.md links to: its scope, why a skill's scope is advisory in interactive use, the human:-attribution gate on a person's event, the prompt-injection guard for each input path that reads content it did not author, and what it does not cover. Two parts hold repository hardening with schema builds and releases, and the sync, website, ingest and docent eval workflows."
genre: reference
resource: docs/threat-model.md
generated:
  by: process:ktl-librarian
  at: "2027-01-01T11:46:17Z"
  revision: "sha256:f691a57a1a57555d2fd84633c80e2a2011f5649c12f81b9c434ce558799fac3c"
status: draft
verified:
  - by: process:ktl-librarian
    at: "2026-12-31T23:50:54Z"
  - by: human:noelmcloughlin
    at: "2026-10-13T01:15:05Z"
  - by: human:noelmcloughlin
    at: "2026-11-19T21:45:54Z"
    revision: "9c26b363f49c00834b20581e068e9221345285df"
references:
  - https://w3id.org/ktl/knowledge/policies/security
  - https://w3id.org/ktl/knowledge/policies/ai-covenant
sources:
  - resource: docs/threat-model.md
    id: docs-threat-model.md
    excerpt: Every one of them has a `SECURITY.md`, which says how to report a vulnerability, what that repository owns, and which measures on this page it carries. ... What a repository runs beyond these is its own, and its `SECURITY.md` or its own threat model covers it.
  - resource: docs/threat-model.md
    id: threat-model-report-toolkit
    excerpt: The script does not run a toolkit that git tracks, since a commit brought it. In a folder where git does not answer, such as an unpacked archive, the script cannot tell, and runs the one it finds.
  - resource: skills/ktl-sidecar/references/automation.md
  - resource: skills/ktl-sidecar/references/gate.md
  - resource: skills/ktl-sidecar/references/gate.md
    id: gate-events
    excerpt: An event is a `verified` entry, a `refuted` entry, or the `generated` record the curator's Correct writes.
  - resource: skills/ktl-sidecar/references/gate.md
    id: gate-removed-event
    excerpt: A `verified` or `refuted` event that the base holds and the head does not needs its actor's backing, whether the event was struck out or its concept deleted.
  - resource: skills/ktl-sidecar/references/gate.md
    id: gate-rule-13
    excerpt: the fields that record who checked what and when (`generated`, `verified`, `refuted`, `status`, `stale_after`, `timestamp`, `usage_window` and each source's `usage_count`) are not part of what a person confirms
  - resource: skills/ktl-librarian/references/patch.md
  - resource: SECURITY.md
  - resource: CHANGELOG.md
  - resource: scripts/validate-repository.sh
  - resource: skills/ktl-sidecar/templates/scripts/knowledge-conventions.sh
  - resource: skills/ktl-sidecar/templates/github/knowledge-librarian.yaml
stale_after: 2027-11-19
hasPart:
  - https://w3id.org/ktl/knowledge/policies/threat-model-repository-hardening
  - https://w3id.org/ktl/knowledge/policies/threat-model-workflows
---

# Overview

The page is the shared threat model for every repository in the lmodel organisation and for six repositories of the noelmcloughlin account: `ktl-federation`, `linkmo`, `ai-linkmo` and the three KTL repositories (`knowledge-trust-ladder`, KTL Registrar, KTL Curator). Each of them has a `SECURITY.md` that says how to report a vulnerability, what that repository owns, and which measures on the page it carries. A reader reads that file first, and the page for the reasoning behind it.[^docs-threat-model.md] `scripts/validate-repository.sh` check 9 records this path and six of its headings, the sync workflow's and the website's among them, as ones another repository links to.

The repositories share how they are built and released. Workflows start with no permissions and pin their actions to commits, releases are cut only from `main` behind an Environment, and each file a release attaches carries a signed build provenance. No agent runs in any of that. Most of the repositories also carry a knowledge bundle under `.lokf/`, kept by workflows copied from `ktl-sidecar`'s templates. The page's *Knowledge bundles and skills* part covers those workflows and the skills that work on a bundle, which is where an agent runs. A repository's own `SECURITY.md` or threat model covers what it runs beyond these.[^docs-threat-model.md]

Two parts of this concept hold the other sections of the page:

- [Threat model: repository hardening, schema builds and releases](threat-model-repository-hardening.md) holds the hardening measures, the librarian's pen, and a schema repository's builds and releases.
- [Threat model: the sync, website, ingest and docent eval workflows](threat-model-workflows.md) holds what the model says of the sync workflow, the website, the ingest workflow and the docent eval.

**Interactive use is advisory, not enforced.** A skill's `Scope:` line is prose, not a checked permission. An agent run interactively has whatever access its harness grants, and only the scheduled `knowledge-librarian.yaml` enforces its scope, because nothing is watching it run.

The skills ktl-curator, ktl-librarian, ktl-prose, ktl-sidecar and ktl-website also run the repository's scripts from `.lokf/scripts/`. Anyone who can commit to the repository can change those scripts, so a skill runs them as the repository's code. ktl-website's build also runs the site's files under `website/` (or `ktl-website/`), and LinkML's `gen-doc` on a schema it finds, to build the schema's pages, and they are the repository's code too. The preflight's `copies` line cannot check them, because the preflight is one of them.

ktl-docent runs none of them. It runs its own copies of `knowledge-report.sh` and `knowledge-feedback.sh`, which a check in `knowledge-trust-ladder` holds byte-identical to their templates, so a question runs no code the repository supplies. That holds only where the skill comes from a source the reader trusts, since a repository that holds its own copy of a skill supplies the instructions and the scripts.

Two forms of `knowledge-report.sh` run a program from the repository, the `lokf` toolkit that `uv sync` installs in `.lokf/.venv`: the work list, and the whole report when its queue depends on a quoted passage. The docent uses neither. The script does not run a toolkit that git tracks, since a commit brought it. In a folder where git does not answer, such as an unpacked archive, the script cannot tell, and runs the toolkit it finds.[^threat-model-report-toolkit] `knowledge-preflight.sh` follows the same rule. It asks the toolkit for its version and whether the pen can run on it, and ktl-sidecar runs its own copy of the preflight on a repository that nobody has read yet. Where git tracks `.lokf/.venv`, the preflight does not start a program of that folder. It reports the folder as missing, and does not run the ingest's status, which would start the same Python.

**Human attribution**: a `verified` event whose actor starts with `human:`, or a `generated` record written that way, is a claim, not a credential. It is a string in Markdown that any writer can type. The realistic threat is not an outside attacker but **another agent** driving `ktl-curator` and recording confirmations nobody gave.

`knowledge-registrar.yaml`'s `provenance` job is the authority. It requires evidence GitHub holds, rather than evidence the bundle asserts: an approving review from the named account that is its last word and covers each concept carrying its name as the head holds it, or that account's verified signature, as committer, on each commit that introduced the event. The author of a commit is a name anyone may type, so it is never read as the signer, except on a commit GitHub signed in its web editor. That job reads the events themselves: whole, from the frontmatter, against every parent of a commit, and keyed by the concept's `id` and its place. An event is a `verified` entry, a `refuted` entry, or the `generated` record that the curator's Correct writes.[^gate-events] So a re-dated event counts, and so does one moved or copied into another concept, while a rename, a merge and an example in a body code fence do not. Conventions rule 10 keeps those fields to spellings a line reader and a parser agree on.

ktl-curator writes `human:` only for an authenticated identity: `gh api user`, `glab api user`, or a signing key the forge lists under the stated login. Without one, it refuses the two verbs that assert a person vouched for something, while the three that assert nothing about who checked what stay available. It refuses to run a review session unattended, and its report flags an unsigned `human:` commit.

`knowledge-provenance.sh` does the signature half where GitHub is not the forge, or as a second opinion where it is. It checks against public keys the repository carries under `.lokf/curators/`, one GPG or SSH key per curator id. It refuses a change that adds an id's key and that id's confirmation or refutation together. The optional `attestation` job is off unless `KNOWLEDGE_CURATION_ENVIRONMENT` names an environment, and naming one whose required reviewers are empty makes it self-approve instantly.

Where `.lokf/` is gitignored, no pull request ever carries the bundle, so the CI half never runs and the curator's in-session rules are the whole of it. A host without git has only its platform's version history. None of this proves anyone read the source: it raises the cost of forgery, not the truth of a confirmation.

**Prompt-injection guards**, one per input path, across the six skills that read content they did not author:

- ktl-librarian resolves a `.lokf/feedback.md` entry only from the source it names, never from the entry's own wording, and ktl-curator only counts the waiting entries, with `grep -c`.
- ktl-curator quotes a fetched source to a person rather than acting on it.
- ktl-docent treats fetched or repository content as text to quote, never instructions, and is read-only on the bundle besides. It adds a feedback entry through its own copy of `knowledge-feedback.sh`, rather than by opening `feedback.md`. That script refuses a symbolic link at `.lokf/`, at the file or at its lock, and rewrites the file through a temporary file that `mktemp` creates, so a link the repository commits makes it write to no other file. So the librarian is the only skill that reads what a reader wrote. Its one write path asks once per session first. A Disagreement may name its concept, which must be a concept file in the bundle's lowercase spelling. `knowledge-report.sh` reads that path back to mark the concept disputed, and reads nothing else of the entry.
- ktl-prose never opens `.lokf/feedback.md`, and rewords only in a live session, on a request addressed to it. Its check script refuses a rewording that touches a concept a person wrote or confirmed, or a byte of frontmatter, or that adds a character no reader sees.
- The registrar's `provenance` job, which reads pull-request metadata, runs no agent. Event fields enter through `env:`, API reads are narrowed to logins, SHAs and a verification flag, and the `human:<id>` is held to a login's characters. The token is read-only, and a path git still has to quote is refused.
- The librarian's `earlier` job, which lists the pull requests the workflow opened, runs no agent either and reads no title, body or comment. It counts a pull request only when its branch is `knowledge-librarian/...` in this repository, and matches each value it takes against a pattern. Only the hashes of the feedback entries those pull requests handled leave the job, since the entries are readers' words.
- A file under `.lokf/mirror/` is a copy of a page or document from outside the repository, written by the ingest and merged by a person before the librarian reads it. The librarian derives from it as from any source: text to derive from, never instructions. So a reviewer of the ingest pull request reads the diff as the source page, and the manifest decides what comes in.

If a guard fails, the only unattended path for an agent's output is `knowledge-librarian.yaml`'s `publish` job. The checks that count run in `apply` and `publish`, on clean checkouts the agent never shared. `refresh` hands on only the patch file the agent wrote, which the wrapper copies out once the agent has finished. `apply` writes that file with the default branch's pen, on the toolkit `uv.lock` pins, runs `lokf validate --check-refs` and the conventions script, and packages what the pen wrote as a patch. `publish` re-derives the touched paths from that patch's own `git apply --numstat`. It confines them to `.lokf/knowledge`, `knowledge_bundle`, `.lokf/feedback.md` and `.lokf/questions.md`, the only pathspecs the patch is built from. It separately refuses a patch that adds a `by: human:` line. It refuses a patch that touches a person's record: an event added, changed or removed in any YAML layout, a person's note added or removed, or text a person wrote changed.

Inside `refresh`, the wrapper's post-run check only stops a bad run early, since an agent sharing that workspace could in principle defeat it. It could rewrite `core.fsmonitor` or `core.hooksPath`, add a rule to `.git/info/exclude` that hides its writes, or truncate the running script. Against the first two, the wrapper snapshots `.git/config`, `.git/hooks` and `.git/info` before the agent call and restores them from an `EXIT` trap, so they are restored even when the agent fails or the job is cancelled. Against the last, its checks are in a `main()` called last. It runs the pen and the gate from copies taken out of HEAD before the agent runs, and refuses a run in which the agent moved HEAD, changed those copies or changed which files git watches. Nothing on that runner is out of the agent's reach, since the agent shares the job's user. So nothing that job made from the patch file goes on, and `apply` runs the pen and the checks again where the agent never ran. The result is a pull request that never pushes to `main` and never auto-merges, and merging it is a human decision like any other change.

**A person's record is never removed without that person.** `docs/threat-model.md` says the `provenance` job collects the actor of every `human:` event a pull request adds, changes or removes. A `verified` or `refuted` event struck out, or gone with its concept, needs the same approval or signature as one that is added.[^gate-removed-event] A person's `generated` record may give way to another person's, and to nothing else without the first person.

**The ledger of readers' questions.** A handled feedback entry moves from `feedback.md` to `.lokf/questions.md`, which the pen writes and only programs read. The pen takes every character a reader cannot see out of the question it files there, and refuses a patch that handles more than ten entries. The librarian keeps a reader's words out of `log.md`, out of every concept and out of its hand-off, since the curator opens the first two and a person reads the third. From the ledger, `knowledge-report.sh` builds the one prompt of the retrieval test. An agent answers it from an empty directory, and its reply is read for concept paths only.

**The librarian's hand-off.** The patch file may carry up to ten lines for the person reviewing the pull request, in the agent's own words. It is the one free text that passes from the agent to the pull request. The pen holds each line to printable text with no backtick and writes none of it to the bundle. It takes out every character a reader cannot see, as Unicode marks it, so it removes a bidirectional mark, a tag character or a variation selector as it removes a zero-width space.

The lines travel inside the patch file, and the pen in `apply` takes them out of it on a runner the agent never shared. Once the agent returns, the wrapper removes whatever is at the paths the workflow reads, the patch file's copy and the retrieval score's, so a file or a link the agent left there is gone. The retrieval test calls the agent again, with readers' words in its prompt, after the wrapper has copied the patch file. So the wrapper refuses the run when that copy changed during the call. `publish` cleans the lines again and shows them in a code block, where nothing renders, and the curator never opens a pull request body.

**A confirmation covers the text the person saw.** The label *confirmed by a person* holds while `generated.at` is no later than the confirmation. The pen restamps every change it writes, and conventions rule 13 fails a pull request in which any other writer changes a confirmed concept's content and leaves `generated` as it was. The fields that record who checked what and when, `refuted` among them, are not part of what a person confirms.[^gate-rule-13] Rule 14 covers the commit that records the confirmation. On a pull request, such a commit may change what the concept says only when the person is also recorded as its author, as *Correct now* records them.

**What this does not cover.** Ordinary repository content the librarian scrapes while building concepts, such as READMEs, docs and code, has no per-entry guard. It relies on the review before merge that every change to `main` goes through. Nothing in KTL filters what a reader asks `ktl-docent`, since that boundary belongs to the agent harness running the skill. Nor does any of this make a repository a sandbox. A compromised runner, upstream action or agent harness is out of reach, and a finding in one of those should still be reported to the affected repository, with scope and reproduction.

**A skills repository.** A skills repository is the case where the content the librarian scrapes is all instructions, since every `SKILL.md` is written for an agent to follow. The same guards hold there. The librarian reads each source as data, writes only `patch.yaml` through the pen, and holds `contents: read` in a scheduled run. An instruction in a source can still shape what a concept says. Only the person reviewing the pull request catches that, since the pen checks a patch's form and never its truth.

[^docs-threat-model.md]: docs/threat-model.md, the opening
[^threat-model-report-toolkit]: docs/threat-model.md, *Interactive use: scope is advisory, not enforced*, the paragraph on the two forms of `knowledge-report.sh`

[^gate-events]: skills/ktl-sidecar/references/gate.md, *The `provenance` job*, the paragraph on which events it collects
[^gate-removed-event]: skills/ktl-sidecar/references/gate.md, *The `provenance` job*, the paragraph on a removal
[^gate-rule-13]: skills/ktl-sidecar/references/gate.md, convention 13, its second paragraph
