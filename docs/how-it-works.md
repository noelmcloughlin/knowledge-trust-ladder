# How it works

This page is for anyone who wants the mechanics behind [the architecture](architecture.md).

## Who writes the bundle, and what checks it

Four writers change the bundle, each in one way only, and programs check every write: the agents that derive concepts, the curator, the copy editor `ktl-prose` and the KTL Registrar plugin. [Section 5 of the specification](../SPEC.md#5-who-writes-what) names them. The docent writes nothing there.

- **The librarian**, an agent, writes one file: `.lokf/patch.yaml`, a list of operations. `knowledge-apply.sh` applies it, and is called *the pen* because the librarian writes the bundle only through it. The pen writes each concept, stamps `generated` from the clock, keeps the two index bullets equal to the concept's `description`, and files the line in `log.md`. It refuses an operation that would fake or change a person's record ([threat model](threat-model.md#repository-hardening)). On the scheduled run, the wrapper refuses a run in which the agent wrote any other file. The ingest and the federation build, the other agents that derive concepts, write through the pen in the same way.
- **The curator**, a named person, writes the verdicts through `ktl-curator` or the KTL Curator plugin. A verdict is a `verified` or `refuted` event in that person's name, or a change of `status` or review date, with one line in `log.md`.
- **`ktl-prose`**, a copy editor, rewords the body of a concept that an agent wrote and no person confirmed, and adds one `**Prose**` line to `log.md`. It does not change frontmatter.
- **The KTL Registrar plugin** writes a `<!-- lokf:related -->` block into a concept's body, and the root `diataxis.md`. It records no actor.
- **The docent**, an agent, writes nothing in the bundle. `knowledge-feedback.sh` records what a reader missed in `.lokf/feedback.md`, and the pen moves each entry the librarian handles into `.lokf/questions.md`.

On GitHub, every change is merged into the default branch through a pull request. On that pull request the registrar's gate, `knowledge-registrar.yaml`, runs `lokf validate`, the conventions script and the `provenance` job. That job accepts a `human:` event that a change adds or removes only with that person's approval of the pull request or their signature on the commit. On another forge, or with none, `knowledge-provenance.sh` checks the signature on each person's confirmation or refutation against the keys under `.lokf/curators/` instead.

No trust label is stored: `knowledge-report.sh` computes each one from the frontmatter on every read, for the docent's answers, the curator's report and the librarian's work list. [The architecture](architecture.md#the-fifth-role-which-is-not-a-skill) draws the same writers and checks in one figure.

## Four levels of checking

Each proves less than its name suggests. Only the third yields a claim someone has agreed to vouch for.

| Check | Who, when | What it proves | What it can't |
| --- | --- | --- | --- |
| Schema-valid | the `lokf` toolkit on every change (`just lokf-validate`, and `just lokf-check-refs` for relation targets, excerpts and LOKF's SHACL shapes); `lokf validate` again as the CI gate on every pull request that touches the bundle | the frontmatter is well-formed, the types and relations are ones the schema knows, every typed relation points at a concept that exists, every quoted excerpt is in its file, and the projected graph keeps LOKF's shapes | that anything in it is true, or that a quoted passage supports the claim beside it |
| Source-consistent | `ktl-librarian` on every scheduled refresh, starting from the excerpts their files no longer hold and the sources `knowledge-report.sh` finds have moved; shown as *checked by automation only* | the concept still matches what its source says today | that the source is right, or that the concept says what the team means |
| Human-confirmed | a named person, through `ktl-curator` or the KTL Curator plugin, shown as *confirmed by a person* | someone accountable read the source and agreed | that it stays true, which is what review dates are for |
| Proven in use | readers, through `ktl-docent`, which records misses and disagreements in `.lokf/feedback.md`; and, where the retrieval score is switched on, `knowledge-report.sh` on each scheduled refresh | the bundle answered a real question, or didn't, and the gap became the librarian's next task; the score says whether the index still leads to the concept behind each question readers asked | nothing further: this is the feedback loop that feeds the other three |

The checks in the first and third rows also run live, outside these skills and the CLI, for anyone maintaining a bundle in Obsidian rather than through an agent. The KTL Registrar plugin runs the first, and the KTL Curator plugin the third: see [the fifth role](architecture.md#the-fifth-role-which-is-not-a-skill).

## How readers and verdicts steer the next run

Programs decide what each role looks at next, and each verdict changes what the next run does.

- **The curator's queue is computed.** `knowledge-report.sh` reads every typed relation in the bundle and counts how many concepts rely on each one. *Worth ten minutes today* puts first what waits on a person, such as a passed review date or an edit since a confirmation, and within that the concepts most relied on. A confirmed concept whose source moved comes after those when each passage it quotes is still in its file. `ktl-curator` quotes the queue.
- **A retired concept names its successor.** When a person retires a concept, `ktl-curator` asks what replaced it, writes the successor in the concept's `superseded_by`, the key OKF gives a retired concept, and links it in the `**Deprecation**` line in `log.md`. The label then reads *retired, replaced by* that path, and the docent opens the successor before it falls back to the repository. The log line is history: the report reads the successor from `superseded_by`, or else from `isReplacedBy`, and never from the log.
- **A refutation shows beside the rung.** LOKF's `refuted` event records that a person or a program found a concept wrong, with the reason. The concept's label adds *a person refuted this*, or *automation refuted this*, and the day, and the concept goes to the front of the curator's queue, unless a person sent it back and it waits for the librarian. The rung stays, and a confirmation does not end the refutation: an edit does. The gate holds a person's `refuted` event to that person, as it holds a confirmation. The curator's *Wrong - send back* records one for the person who says what is wrong, and the librarian's fix ends it.
- **A reader's dispute shows at once.** A docent's Disagreement can name the concept it disputes. Until the librarian handles the entry, that concept's label adds *a reader disputed this* and the day.
- **A moved source shows on the concept.** When a source of a concept changes after a person confirmed it, that concept's label adds *a source moved since* and names the source, so a reader knows to open it. The curator's report lists the same concepts.
- **The librarian reads the verdicts first.** Before it derives anything, it reads the `**Curation**` lines in `log.md` and every open question a person left. It re-derives a concept a person sent back from the source the note names, never the same way again, and each concept its work list names as refuted. In its hand-off to the reviewer, it names a send-back that comes twice, as a sign that its own instructions need fixing.
- **A closed pull request is a person's no.** The scheduled workflow records each of its pull requests that a person closed without merging. The librarian proposes none of those changes again until the source moves, a person leaves a new note or refutes the concept again, or a reader asks again. While one of its pull requests is still open, a scheduled run does not open a second one.
- **The index is how a reader finds a concept.** The docent picks one to three concepts from the `index.md` bullets before it opens anything, and each bullet copies its concept's `description`. A miss on a question that an existing concept answers is a defect in that description, so the librarian fixes it and does not add a second concept.
- **A run is bounded.** The librarian starts from the work list `knowledge-report.sh` computes: the concepts whose sources or bodies moved since their last stamp, ordered by history and never by a clock. It handles at most ten feedback entries a run, oldest first, and its patch deletes at most ten concepts, so a run that read its sources wrongly removes few. In a scheduled week in which nothing waits, no agent runs, except in a month's first seven days, when the run goes ahead for the sources that no program compares.
- **The score reports and gates nothing.** Where the retrieval score is switched on, the pull request shows `n of m`, and a person merges as before, whatever the score.
- **What a person confirmed is retired, not deleted.** The pen refuses to delete a concept a person confirmed, refuted or left a note on, so the curator retires it, and it stays for links and history. `knowledge-report.sh coverage` counts the tracked files that no concept names, which is how the librarian finds what the bundle missed. `knowledge-report.sh isolated` names the concepts that no relation joins to the rest, which is how it finds the links the bundle missed. The librarian's work list names each concept whose body is over 32 KiB, which is how it finds a concept to split.

## When the vocabulary stops fitting

LOKF's vocabulary is a short list of classes and typed relations, kept small so that bundles stay portable. When concepts stop fitting those classes, typically in a deep or safety-critical domain such as medicine, law, finance or safety engineering, the answer is a *domain vocabulary*. It is a file written in [LinkML](https://linkml.io) that extends LOKF's with the classes and keys the bundle needs. The **curator** flags concepts that no longer fit, the team decides, and the **librarian** applies it.

A *domain schema* is a different file. It is a LinkML schema that models the domain, and a LinkML project owns it. A bundle borrows its classes through a copy that `lokf adapt` writes into `.lokf/schema/`, and the schema itself never imports LOKF.

[`ktl-curator/references/domain-vocabularies.md`](../skills/ktl-curator/references/domain-vocabularies.md) says what it costs (no new tooling) and how to write one. It also says what to do when the domain already has a schema of its own, and how to validate values it binds to an external domain ontology. [`ktl-librarian/references/domain-vocabulary.md`](../skills/ktl-librarian/references/domain-vocabulary.md) gives the recipe that writes one and validates against it.

When bundles are federated into one context layer, each domain vocabulary is released with its bundle and a domain catalogue admits a bundle when its vocabulary fits ([A federation of domain catalogues](federation.md)).
