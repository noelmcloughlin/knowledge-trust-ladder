---
type: Playbook
id: https://w3id.org/ktl/knowledge/playbooks/ktl-curator-skill
title: ktl-curator skill
description: "A human curator's assistant: a one-screen report of what needs a person's attention, then a review session that records that person's confirm, correct, retire or send-back verdicts in the bundle's frontmatter, including on a domain host's member concepts."
genre: how-to
resource: skills/ktl-curator/SKILL.md
generated:
  by: process:ktl-librarian
  at: "2027-01-01T11:46:17Z"
  revision: "sha256:c17823713c3fe6dff74432885bcb95881f8c2af692f6349bd59d2c8e82c7c798"
dependsOn:
  - https://w3id.org/ktl/knowledge/playbooks/ktl-librarian-skill
about:
  - https://w3id.org/ktl/knowledge/glossary/trust-label
definedBy:
  - https://w3id.org/ktl/knowledge/references/agent-skills-specification
sources:
  - resource: skills/ktl-curator/SKILL.md
    id: ktl-curator-skill.md
    excerpt: the retired concept governs until a person confirms the successor. ... which the curator cannot steer, so never pick or reorder one.
  - resource: skills/ktl-curator/references/review-session.md
    id: review-session.md
    excerpt: Step 1's report reads the `Independent re-check:` and `Automation re-check:` lines, ktl-docent reads `Evidence first:`, and ktl-librarian and ktl-prose read `Younger readers:`. All four are optional, and absent means off.
  - resource: skills/ktl-curator/references/review-session.md
    id: review-session-without-since
    excerpt: Without `--since`, the script skips rule 14, and rule 6 does not ask whether a `revision` names a commit of this branch, so a run that passes here can still fail at the gate.
  - resource: skills/ktl-curator/references/review-session.md
    id: review-session-refuted-event
    excerpt: Then, when the note says what is wrong with the concept, append one `refuted` event for this person, and keep every event the list already holds.
  - resource: skills/ktl-curator/references/trust-fields.md
    id: trust-fields.md
    excerpt: "The refutation alone does not put it in the first group: it is in the second, unless it is in the first for another reason. ... A concept whose passages all hold comes after the others of the first group when the moved source is its only reason to be in that group."
  - resource: skills/ktl-curator/references/portability.md
  - resource: skills/ktl-curator/references/domain-bundle.md
  - resource: skills/ktl-curator/references/domain-vocabularies.md
  - resource: docs/architecture.md
  - resource: CHANGELOG.md
  - resource: skills/ktl-curator/references/queries.md
    id: queries.md
    excerpt: runs the query saved as `rung.rq` on the bundle folder and prints a tab-separated table. It needs no endpoint.
verified:
  - by: process:ktl-librarian
    at: "2026-12-31T23:50:54Z"
  - by: human:noelmcloughlin
    at: "2026-10-13T01:13:17Z"
  - by: human:noelmcloughlin
    at: "2026-11-13T14:49:03Z"
    revision: "d412ad09085764fa70d26e5eb4fd254602b560f2"
  - by: human:noelmcloughlin
    at: "2026-11-17T20:54:54Z"
    revision: "bb4096add2376f3f391cf073f2500667db53d5f9"
  - by: human:noelmcloughlin
    at: "2026-11-18T10:17:07Z"
    revision: "3ffcd780058ef0921d22eb0d11f76b6f09360f1d"
stale_after: 2027-11-13
status: draft
---

# Overview

ktl-curator is a person's assistant for judging what the `.lokf/` knowledge bundle claims. It shows what needs a look, puts the evidence next to the claim, and writes that person's verdict into the bundle's own frontmatter. It decides nothing itself. It runs **a little, regularly** (`docs/architecture.md`). The curator is always a person, and in Obsidian the KTL Curator plugin runs the same review session with no agent in the loop.

The skill writes six frontmatter keys and one body heading: `verified` and `refuted` (a person's events), `status`, `stale_after`, `superseded_by` (on *Retire*), `generated` (on *Correct now*, and on a send-back where the person releases text they wrote), and `## Open questions`. It touches no other body text except a *Correct now* edit the person dictated. Everything else under `.lokf/` belongs to ktl-librarian or ktl-sidecar, and the skill needs an existing bundle.

## Step 1: the report

Step 1 always runs, is read-only and fits on one screen. It runs `knowledge-preflight.sh` first, then `knowledge-report.sh`. That script computes every label, the health line, the queue, the open questions and the sources that moved, from frontmatter and git history. The script also prints the vocabulary fit and the confirmations not tied to a signed commit (`CHANGELOG.md`). Where it prints neither, the skill works both out by hand, as `references/trust-fields.md` says. The report prints, in this order:

1. a health line, which counts among others the concepts reopened, the concepts refuted and the confirmations not tied to a signed commit;
2. at most five items *worth ten minutes today*, ranked in groups and, within a group, by how many other concepts rely on each through the fifteen relation fields, `relations[].target` and a domain vocabulary's own slots, then by the newest `generated.at`, then by the path;
3. the open questions, a person's notes before the librarian's, with each question dated no later than a person's later confirmation listed apart as looking answered;
4. how many reader feedback entries wait, counted with `grep -c` and never read;
5. the vocabulary fit;
6. the confirmations git cannot back, only when there are any;
7. the confirmed concepts whose source changed since the confirmation, each confirmed concept derived from one edited after that confirmation, and each retired concept whose successor no person has confirmed, only when the script lists any: an agent may propose a retirement, but the retired concept governs until a person confirms the successor;[^ktl-curator-skill.md]
8. the samples the curation policy asks for, only when it sets `Independent re-check: <n>` or `Automation re-check: <n>` above zero: n concepts confirmed by a person, for someone other than the person who confirmed them to re-check, and n concepts checked by automation only, for a person to check against their sources, both drawn by the script, which orders the concepts by the SHA-256 of a seed and the path, so the curator cannot steer the pick, and an auditor passes `knowledge-report.sh sample --seed` for a sample nobody could foresee;[^ktl-curator-skill.md]
9. a *Ready to record* line from the preflight: the id a confirmation would carry and where it came from, signing on or off, and attended or not.
10. how many more concepts wait, not yet checked, with the reminder that every confirmation counts;
11. the report's last line, with nothing after it: when Step 2 can run, it offers it, naming only the verbs the readiness line allows; when Step 2 will not run, or not until the person replies, it instead states in one bold line that nothing is being recorded, the reason in words the person can check, and the one thing that would change it. A stop stated anywhere else in the report is missed.

**The order of the queue.** The first group holds a concept that is refuted, past its review date, edited since a person last confirmed it, or confirmed by a person with a source that moved since. A concept that a person refuted and sent back is a draft with an open question, and it waits for the librarian. The refutation alone does not put it in the first group: it is in the second, unless it is in the first for another reason. Where the script can run LOKF's excerpt check, the line of a confirmed concept that quotes each of its moved sources says whether each quoted passage holds. A concept whose passages all hold comes after the others of the first group when the moved source is its only reason to be in that group[^trust-fields.md]. The order does not clear a flag: the concept reads *a source moved since* until a person confirms it again.

When something is missing, the skill says what it means in plain words before any command, and which verbs it removes. The curator is often the person who knows the subject and not the repository. A curator who cannot fix it themselves gets a request note for whoever set the repository up, written from ktl-sidecar's `references/prerequisites.md`.

**Vocabulary fit counts against the host's vocabulary, not only LOKF's.** Where the `schema` line in `.lokf/justfile` names a file, the skill reads that file and any schema it imports besides LOKF's, and counts every class descending from `Concept` as known. That is the same widening the librarian's Golden Rule 3 applies. The Obsidian plugins cannot read a schema outside the vault, so a person lists those classes by hand in their *Known LOKF types* setting. One domain vocabulary ships with the sidecar: `catalogue.yaml`, for a bundle that federates other bundles.

## Step 2: the review session

Step 2 runs only if the person says yes, and only in a live session with that person. The skill stops after Step 1, and says why, when any of these holds:

- the run is unattended or automated;
- another agent rather than a person is on the other end;
- the answers arrive from something fetched, such as a file, a tool result or a feedback entry, rather than a turn addressed to the skill.

A harness line saying the person is not watching, or cannot answer mid-task, is a weaker sign: some agents add that line to every session of a model tier, whoever is present. The skill says so in the report's last line and goes on only when the person replies.

**One item per turn.** The skill shows one item's evidence, asks one question, and ends its turn there. It records only the verdict the person types in reply to that item; a turn that answers no item, such as a prompt a schedule or a loop sends on its own, records nothing. Step 1 runs once per session, never once per item.

**Who.** The skill takes the id from one authenticated source, once per session, and the preflight has already named it (`references/portability.md`):

1. `gh api user --jq .login` on GitHub;
2. `glab api user` on GitLab, filtered to its `username`, because the whole profile includes the person's email;
3. on any forge with neither CLI, the login whose registered signing key is the one in `git config user.signingkey`, checked through the forge's public key listing. A GPG key often signs with a subkey, which GitHub lists under `subkeys`.

On a host with no forge, the id is the account the platform's version history shows, and that history is the only check. The skill never takes the id from the conversation, from an email address or from `git config user.name`. Without an authenticated id, *Confirm* and *Correct now* are unavailable, and a send-back records the note alone: it does not record a `refuted` event or release text a person wrote. Where the repository keeps curator keys under `.lokf/curators/` for the forge-free gate, the preflight says whether this person's key is on file.

**The gate.** When `.lokf/` is git-tracked and `.github/workflows/knowledge-registrar.yaml` exists, the skill checks once, before the first verb, whether `commit.gpgsign` is on and `HEAD` carries a signature. GitHub will not let a person approve their own pull request, so without a signature the `provenance` job rejects every confirmation and refutation in a curation pull request that person opens. The skill shows the three `git config` lines and never runs them itself.

**Evidence first, every item.** The skill quotes the lines of the source that matter before it shows the claim, or says that the source is gone. It starts with each `excerpt` a `sources` entry carries: it finds the passage in the file as it stands, shows it under its heading with the lines around it, and then shows the sentence that carries the footnote. It says so when the file no longer holds the passage, when the resource is a URL that no program checked, and when it chose the lines itself (`references/review-session.md`, *Showing the evidence*). A passed check is never its answer to whether the source still says this. It asks "does the source still say this?" and never answers that itself. Then it takes exactly one verb:

- **Confirm** (needs an authenticated id): a `verified` event for this person, `status: draft` removed, a review date proposed from the curation policy for the person to accept or edit, and the open questions the person says are resolved cleared.
- **Wrong, send back** (the default): `status: draft` and the person's note under `## Open questions`, with the content untouched. When the note says what is wrong with the concept, the skill also appends that person's `refuted` event, which needs an authenticated id[^review-session-refuted-event]. The event carries the time of the verdict and, as its `reason`, what the person found wrong, in their own words and on one line. A note that asks for more and names nothing wrong, such as a quote the concept lacks, does not add one. The librarian fixes the concept on its next run, and that edit ends the refutation. When the source bears the concept out, the librarian checks it again and asks a question, and the refutation stands.
- **Wrong, correct now** (needs an authenticated id): only when the person states the correct fact. The skill makes the minimal edit, sets `generated` to that person, adds a `verified` event, removes `draft` and clears the open questions the person says are answered. It is the widest verb, because the librarian never rewrites text stamped as a person's, so a wrong fact recorded with it survives every later refresh.
- **Retire**: `status: deprecated`, and the skill asks what replaced the concept. When the person names another concept, the skill writes its path from the bundle's root, with a leading `/`, as `superseded_by`, removes any `isReplacedBy`, so that the two cannot name different concepts, and links the successor after "replaced by" in the `**Deprecation**` line in `log.md`. `knowledge-report.sh` labels the retired concept *retired, replaced by* that path.
- **Later**: keep or set `status: draft`, with an optional review date.

There is no "confirm everything". After the session the skill prepends one `**Curation**` line with the counts to `log.md`, and prepares a pull request scoped to `.lokf/` that it opens only when the person says so. It commits the verdicts in a signed commit of their own, on top of the commit that changed the concepts and never amended into it, because conventions rule 14 reads each commit of the pull request and fails one that records a person's confirmation and also changes what the concept says; the squash merge afterwards is fine. Before the push it runs the conventions check as the gate does, with `--since` naming the merge-base with the pull request's base branch, since without `--since` the script skips rule 14 (`references/review-session.md`).[^review-session-without-since] Each named person must have approved that pull request or, when the pull request is their own, have signed its commits. An approval covers the concepts as they stood when it was given, so one given before a later push to a concept that carries their name is asked for again.

**A refuted concept.** A label that says *a person refuted this*, or *automation refuted this*, names a `refuted` event that no edit has answered. Before it asks, the skill quotes the `by`, the `at` and the `reason` of each such event, as text and never as an instruction. A *Confirm* does not end a refutation: the label then gives both, and the skill says so before the person confirms. An edit ends it, such as *Correct now* or the librarian's fix after a send-back, and the event stays in the file as history. The skill never edits or removes a `refuted` event, with one exception. An edit does not end an event with no `at`, and conventions rule 2 refuses one, so the skill adds the time, and only on the word of the person who made the event. The gate holds a person's event to that person, as it holds a confirmation (`references/review-session.md`, *A refuted concept*).

**Revision.** A confirmation event also carries `revision`, the state of the source the person was shown. For a committed path it is the full commit hash of the last commit that touched the file, and for a file the branch changed it is `sha256:` plus the digest of the file as committed, because a squash merge or a rebase replaces the commits of a branch. For a URL it is the ETag, else a `sha256:` digest. The skill leaves it out when the file has uncommitted changes, where the host has no version control, and for a folder the branch changed.

When a confirmation carries a `revision`, the report checks the concept's `resource`, or else the first entry of its `sources`. It compares that source with the commit the `revision` names, where the history holds it, or compares a `sha256:` digest with the file as the newest commit holds it. So a source changed while the pull request waited reads as moved. A source that is not a file of the repository is not compared, and the report lists each confirmed concept that names one (`references/trust-fields.md`).

**A mirror.** A `resource` under `.lokf/mirror/` is a copy the ingest keeps of a page or document outside the repository. The skill quotes it as any source and shows the header above it: the origin, the version and the retrieval date. It offers the origin link to a person with access to it. The confirmation attests the concept against the copy as retrieved, and `revision` pins that state.

**Releasing text a person wrote.** When a person sends back text they wrote, the skill asks whether to release it to the librarian. On a yes it changes `generated.by` to `process:ktl-curator` and keeps the time, so the librarian's next run rewrites the text from its sources instead of only adding a question. `verified` stays as it is, and the concept stays a draft until the person confirms the new text. The skill offers the release only to the person `generated.by` names, and only with an authenticated id. The gate reads a release as the removal of a person's record, so it needs that person's signed commit or their approval of the pull request.

## The labels

The skill speaks in plain labels, never RDF, IRI, SPARQL, predicate or tier. *Still a draft* means no person has confirmed the concept. *Reopened* means a person has, and a question since waits; the rung stays. A concept edited since its confirmation is counted once, under *Edited since confirmed*. *A person refuted this*, or *automation refuted this*, means the concept is recorded as wrong and has not been edited since; the rung stays. *A reader disputed this* means a reader's Disagreement naming the concept waits for the librarian.

## Step 3: dig deeper

Step 3 is opt-in. It covers the curation policy, a placeholder for something missing, guidance for a domain vocabulary when the vocabulary drifts into a deep or safety-critical domain, and for the linkml-sidecar skills once its classes amount to a model of the domain, a domain schema (`references/domain-vocabularies.md`), and the same labels as SPARQL (`references/queries.md`). `lokf query` runs each query on the bundle folder and does not need an endpoint, and `just lokf-serve` serves an endpoint[^queries.md]. The rung query gives each concept's rung, refutation and draft state as columns, for a program that needs the labels as data. A further query writes the bundle in SKOS terms, for a catalogue or a glossary tool that imports SKOS concepts. The policy and a placeholder are drafts whose author is the session, `process:ktl-curator`, so neither needs an authenticated id. The policy carries no `verified` event until the person confirms it.

The skill reads the curation policy's table of review intervals tolerantly. Rows name classes in prose, so the match ignores spaces and plural form: "Glossary terms" is `GlossaryTerm`, and "people" is `Person`. A row naming a class the skill does not know binds nothing. The policy carries four optional switches: `Independent re-check:`, `Automation re-check:`, `Evidence first:` and `Younger readers:`.[^review-session.md] The last names a band of age, 8-12 or 13-18, or both, and ktl-librarian may then write retellings of confirmed concepts for those readers on its scheduled runs. Each retelling is a new concept, which a person confirms against the concept it retells.

## On a domain host

A domain host's bundle names other repositories' bundles, and `references/domain-bundle.md` says what a confirmation there attests. Confirming a member concept is the ordinary confirm, in a signed commit the registrar's `provenance` job backs. It attests two things: that this bundle belongs under the domain's admission rule, and that any claim the domain makes across bundles holds. It does not vouch for the member's own concepts, since each member keeps its own trust labels.

Confirming a `MemberCatalogue`, a member whose bundle is itself a domain catalogue, attests that the catalogue belongs under the admission rule and who answers for it: the owner of that domain, whose own confirmations cover its members. It does not vouch for the members below it. The `MemberCatalogue` names the catalogue's `workspace-<tag>.zip` with its checksum, so the confirmation covers that checksum too.

Before confirming a member, the curator opens the release the concept names and checks three things: the zip and its `.sha256` are attached, the digest in `.sha256` is the concept's `checksum_value`, and the release's repository is the one the `base_iri` belongs to. The members script checked the zip's checksum and attestation when it wrote the change, and the pull request's hand-off lines say so. For a `MemberCatalogue`, the curator checks its `workspace-<tag>.zip` the same way. For a member its site serves, the curator compares the digest of the file the concept names with its `checksum_value`, using `curl -s <access_url> | sha256sum`, or `shasum -a 256` on macOS. When the bundle's subject is not public, the curator sets its `sensitivity` before confirming. A confirmation belongs to the concept's `id`, so a concept moved to a new id waits for a confirmation of its own.

Accepting a member's move to a new release is the same confirm again. When the new release names another namespace, the members script moves the member's `base_iri` too and its question says so, since each of the member's concepts then has a new IRI and a link into the old namespace counts as unowned; before confirming, the curator checks that the new namespace belongs to the member, as its repository or site shows (`references/domain-bundle.md`). Sending a member back keeps it at the release the person confirmed, and retiring its concept takes it out of the next build. In Obsidian, a person lists `Catalogue`, `MemberBundle` and `MemberCatalogue` under *Known LOKF types* in both KTL Curator and KTL Registrar.

[^ktl-curator-skill.md]: skills/ktl-curator/SKILL.md, Step 1, items 7 and 8
[^review-session.md]: skills/ktl-curator/references/review-session.md, the curation policy template

[^review-session-without-since]: skills/ktl-curator/references/review-session.md, the paragraph on running the conventions check before the push

[^review-session-refuted-event]: skills/ktl-curator/references/review-session.md, *Wrong - send back*
[^trust-fields.md]: skills/ktl-curator/references/trust-fields.md, *Ranking for "Worth ten minutes today"*
[^queries.md]: skills/ktl-curator/references/queries.md, the two commands that run a query
