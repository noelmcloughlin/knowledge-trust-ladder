# Trust fields - what each plain label means in frontmatter

This page is for the **curator** and for anyone reading its report: it defines each trust label by the frontmatter fields behind it.

The human-facing labels in SKILL.md map onto OKF §5 / LOKF Golden Rule 6 fields. `.lokf/scripts/knowledge-report.sh` computes each one from frontmatter and git history with bash and awk, and it does not build a graph. It runs the `lokf` toolkit for one thing only: whether a moved source still holds a passage that a concept of the queue quotes. The rules below are what it applies, and what to apply by hand on a sidecar that predates it. For the curious, the last column is the RDF predicate the LOKF toolkit projects each field to. It is never needed here.

| Label | Rule | Field(s) | RDF (optional) |
| --- | --- | --- | --- |
| Confirmed by a person | a current `verified` event by a `human:` actor | `verified`, `generated`, `revised` | `lokf:verified` -> `prov:wasAssociatedWith` |
| Checked by automation only | a current `verified` event, and no event by a `human:` actor | `verified`, `generated`, `revised` | same |
| Nobody has checked this yet | no current `verified` event, and no event by a `human:` actor. Where automation checked an earlier text, the label reads *edited since automation last checked it* and gives both days | `verified`, `generated`, `revised` | - |
| Refuted | a current `refuted` event. The label reads *a person refuted this* when a `human:` actor recorded one, and otherwise *automation refuted this*, with the day of the latest such event when it has a time. The rung stays. A later confirmation does not end a refutation, and an edit does. Never on a retired concept | `refuted`, `generated`, `revised` | `lokf:refuted` -> `prov:wasAssociatedWith` |
| Still a draft | `status: draft`, and no `human:` `verified` event | `status`, `verified` | `schema:creativeWorkStatus` |
| Reopened | `status: draft` on a concept with a `human:` `verified` event: the pen's `question` and the curator's *send back* set it. The label gives the earliest open question asked on or after the confirmation's day, or else the earliest of all, with its asker and how many wait in all. The confirmation still counts as one, so the rung stays | `status`, `verified`, `## Open questions` | same |
| Retired | `status: deprecated`; names its successor when its `superseded_by`, or else its `isReplacedBy`, names one | `status`, `superseded_by`, `isReplacedBy` | same, and `dcterms:isReplacedBy` |
| Status *value* | a `status` other than `draft`, `stable` and `deprecated`. A value of one word, of at most 40 letters, digits, `.`, `_` and `-`, is shown, and another reads *status that does not read*. OKF 0.3 reads the concept as not stable. The rung stays | `status` | `schema:creativeWorkStatus` |
| Edited since a person last confirmed it | `generated.at`, or a later `revised.at`, later than the latest `human:` `verified[].at` | `generated`, `revised`, `verified` | `prov:wasGeneratedBy` -> `prov:endedAtTime` |
| A source moved since the confirmation | git holds other content for the source at `HEAD` than at the commit that recorded the latest `human:` event. The comparison is of what the two commits hold and not of their order, so a change that a merge commit brings in after the event counts. The concept's `resource`, or else the first entry of its `sources`, is compared with the commit that event's `revision` names instead, when this history holds it, or with the `sha256:` digest that `revision` gives. A source that is gone has moved, and so has one with an uncommitted edit the concept does not share. The concept's own body counts too, as *its own body*, when it says something other than the commit of that event held. A concept edited since its confirmation is not listed. A source that is not a file of the repository is not compared: a web address, an absolute path, or an identifier such as a DOI. The report lists apart each confirmed concept that names one. The line of the concept says *a source moved since*, with the first such source and a count of the others | `resource`, `sources[].resource` + git history | - |
| Past its review date | `stale_after` <= now, as an instant in UTC, or a `stale_after` that does not read as a date, which is shown as written | `stale_after` | `schema:expires` |
| A reader disputed this | a waiting `**Disagreement**` in `.lokf/feedback.md` names the concept right after the kind; the newest day is shown. Never on a retired concept | `.lokf/feedback.md` | - |
| Due soon | now < `stale_after`, and its day <= today + 30 days | `stale_after` | same |
| *N* other concepts rely on this | count of other concepts whose typed relations target this concept's `id`, each counted once; a retired concept counts for none and is counted for none | the fifteen relation fields + `relations[].target` + a domain vocabulary's own slots | various |
| Derived from a concept edited since its confirmation | a `derivedFrom` target, in the field or in `relations[]`, was last edited later than this concept's latest `human:` event. Only a concept confirmed by a person and not edited since is listed, and never for a retired target | `derivedFrom`, `relations`, `generated`, `verified` | `prov:wasDerivedFrom` |
| Doesn't fit the known vocabulary | a `type` that is neither one of LOKF's core classes nor a class of the host's domain vocabulary; or a `status` other than `draft`, `stable` and `deprecated` | `type`, `status` | `@type` |
| Not tied to a signed commit | a `human:` `verified` event whose introducing commit has no signature, or that no commit git holds added. The signature's presence is read, not its validity | `verified` + git history | - |

## Parsing notes

- **Bare `verified` mapping.** A `verified: { by, at }` mapping MUST be read as a one-element list (spec §5.2).
- **An actor is `<scheme>:<id>` or `<producer>/<version>`, the whole value** (OKF §7). An event whose `by` is neither, such as a bare name, a number or `human:` with no id, is not an event, as lokf reads it. Only `human:` and an id is a person: `team:data`, or any other scheme, counts as automation.
- **`revision` on an event** is the state of the source that event checked: a full commit hash, an ETag or a `sha256:` digest. Show it beside the date where present, a commit hash cut to its first seven characters and a digest to `sha256:` and the seven after it. The script leaves a revision that holds a space or a round bracket off the label, since none of the three forms holds one. Absent means unrecorded, never unchanged, so it does not change a label.
- **Absent `status`** means stable, and a null or empty one is absent. Only `draft`, `stable`, `deprecated` are valid. Anything else counts as "doesn't fit" for the vocabulary line, which shows the value as written. The concept's label carries *status <value>* after its rung when the value is one word, and *status that does not read* otherwise. OKF 0.3 reads it as not stable, so a reader that keeps to current knowledge leaves the concept out.
- **Datetimes** are ISO 8601 with a UTC offset (`2026-09-08T14:00:00Z`), `stale_after` included (OKF §5.5). A bare `YYYY-MM-DD` there is read as that day at 00:00:00Z, and is the form this skill writes. A `stale_after` that does not read as a date, such as `next spring` or `2026-13-01`, is never fresh, as OKF 0.3 says: the concept is *past its review date*, and the label shows the value as written. A null or empty one is not a review date. A review date is past from its instant. Compare a bare date with today's date in UTC, as strings. Compare a value that carries a time with the time now, both in UTC. Two event times are compared whole (next note).
- **"Edited since" compares the two times whole, to the second, never by day.** An edit at 14:00 is later than a confirmation at 10:00 the same day, and cutting both to the day hides it. Both are UTC strings that end in `Z`, so compare them as strings, as the Obsidian plugins and the query in [queries.md](queries.md) do. Read a bare date as that day at `00:00:00Z`, and convert a time that carries another offset to UTC first. A fraction of a second, which convention 2 keeps out of a gated bundle, counts too.
- **A time with no `Z` and no offset is not read.** Convention 2 keeps one out of a gated bundle. A `status` is matched as written, so `Deprecated` retires nothing.
- **`revised` counts as an edit.** LOKF lets a producer record a later edit as `revised.at` and leave `generated.at` alone, so the last edit is the later of the two. The pen writes neither `revised` nor `refuted`.
- **A `refuted` event shows beside the rung, and never moves it.** LOKF records there that an actor found the content wrong, with a `reason`, and says that a consumer shows it beside the tier. A single mapping under `refuted`, with no list, is read as a one-element list, as `verified` is. An event counts whatever its `by` holds, as lokf reads it, and is a person's only when that is `human:` and an id. LOKF does not require an `at`, and conventions rule 2 does. It is current unless its `at` reads as a time earlier than the last edit. So an event with no time is current, and every event is current when the time of a recorded edit does not read.
- **Only an edit ends a refutation.** A confirmation does not, whichever is later, and the label then gives both. The label names a person's refutation before automation's, with the day of the latest current event of that kind, and directly after the rung: *confirmed by a person, 2026-01-06, a person refuted this on 2026-01-20*. The `reason` stays in the concept. *Refuted* in the health line counts each concept with a current event, retired ones left out, and overlaps the rungs.
- **A concept a person sent back reads refuted and a draft.** *Wrong - send back* sets `status: draft`, and adds the person's `refuted` event when the note says what is wrong ([review-session.md](review-session.md#wrong---send-back-default)). The label gives the refutation after the rung and the draft after that. A concept a person confirmed reads *confirmed by a person, 2026-01-06, a person refuted this on 2026-01-20, reopened 2026-01-20 by ada: 1 question waits*. One that no person confirmed reads *nobody has checked this yet, a person refuted this on 2026-01-20, still a draft*. The librarian's fix stamps `generated`, which ends the refutation. The draft status and the note stay until the curator clears them.
- **Only a current event sets the rung.** An event counts when it gives both `by` and an `at` that reads as a time, as OKF §5.2 requires. It is current when that `at` is not earlier than the last edit, or when no edit is recorded (OKF 0.3 §5.3). If the `at` of a `generated` or `revised` is missing or does not read, an event is never current, and one by a person does not count either: the concept reads *nobody has checked this yet*. An earlier event stays in the file as history, and the label gives its day: *edited since a person last confirmed it (confirmed …, edited …)*, or *edited since automation last checked it (checked …, edited …)*.
- **Missing `generated`**: fall back to the v0.1 `timestamp` for the time of the edit. One that does not read counts as absent, and one beside a `generated` is not read. If neither exists and `revised` is absent too, the concept does not record an edit, and every event is current.
- **Relation targets** may be full IRIs or bundle-relative ids. Normalise by resolving relative values against `base_iri` in `knowledge/index.md` before counting. The script resolves a target as the KTL Curator plugin does: an IRI under `base_iri` by the path after it, any other IRI as written, and a relative path from the bundle's root and then from the citing concept's folder, each `..` going back a folder and never out of the bundle. A concept with no `id` has `base_iri` and its path without `.md`. The script reads each of the fifteen fields as a block list, a one-line flow list or a bare value, and `relations` as block or one-line flow mappings. It does not count a relation spelt any other way, but for one case: a whole concept IRI under a key of the host's domain vocabulary, which is any key outside the script's list of LOKF's own. The fifteen relation fields, every slot the schema ranges over `Concept`: `isPartOf`, `hasPart`, `references`, `dependsOn`, `derivedFrom`, `about`, `sameAs`, `relatedTo`, `definedBy`, `source`, `measures`, `memberOf`, `holder`, `isReplacedBy`, `superseded_by`; plus each `relations[].target`. Contract check 7d holds the script's list to the schema.
- **The core classes**: `Dataset`, `Table`, `Metric`, `Service`, `Playbook`, `Tutorial`, `Explanation`, `Policy`, `GlossaryTerm`, `Reference`, `Document`, `Role`, `Person`, `Organization`, `AttestedComputation`. Compare after removing spaces (`Attested Computation` normalises to `AttestedComputation`).
- **A host may have extended that list**, and the vocabulary line must respect it or it reports every domain class as a misfit for good. Read `.lokf/justfile`: where its `schema` line names a file (a path relative to `.lokf/`), open that file and every schema it imports besides LOKF's, following each import in turn. Add every class descending from `Concept`, directly or through a built-in (`is_a: Concept`, `is_a: Reference`, ...). Reading the file is enough, with no toolkit, and the script reads it this way. This is the same widening the **librarian**'s Golden Rule 3 applies when it chooses a class. The Obsidian plugins cannot read a schema outside the vault, so they are told the list by hand in their *Known LOKF types* setting.
- Skip `index.md` and `log.md` at every level; they are reserved files, not concepts. Skip too every file and folder whose name starts with a dot, such as `.obsidian/` and the `.trash/` of an Obsidian vault: OKF 0.3 leaves them out of the bundle, and lokf does not read them.
- **A Markdown file with no frontmatter, or with no `type`, is not a concept** (OKF 0.3 §3.2), a `README.md` for one. The report does not count or label it. The whole report lists each such file under *Markdown files with no type, which are not concepts*, after its vocabulary line, so a concept that lost its `type` shows there. The gate does not pass a `README.md` (convention 8) or a file with no frontmatter (convention 9).
- **`## Open questions` is a heading, not a substring.** Match a line that *is* the heading (start of line, nothing else on it), never a mention of it anywhere in the text. Concept bodies legitimately quote the string in prose. A bundle describing these very skills does it repeatedly. A substring match then invents open questions that don't exist and pushes those concepts up the queue. The same applies when extracting the first bullet: read the lines *after* that heading, not around the match.
- **Retired concepts** carry `status: deprecated`. They are counted once, under *Retired*, and excluded from every other label and from the queue: nobody needs to re-check something that is no longer current. `N` in "*a* of *N*" counts every concept, retired ones included. A retired concept's successor is its `superseded_by`, the path OKF 0.3 gives, or else the first `isReplacedBy` target, in the field or under `relations`, that resolves to a concept as a relation target does. The path is read from the concept's folder and then from the bundle's root, or from the root alone when it starts with `/`, and one that leaves the bundle names none. A path keeps its letter case, loses its query and its fragment, and has a percent-encoded printable character decoded, as OKF 0.3 reads a link. The label does not name a successor whose path holds a round bracket. A `**Deprecation**` line in `log.md` names none.
- **A reopened concept is counted as confirmed.** *Drafts* counts the concepts that no person has confirmed, and *Reopened* those a person confirmed and a question since put back to `status: draft`. A question flags a concept and never drops it a rung; only an edit after the confirmation does that.
- **The rungs partition the bundle, and the other labels overlap them.** Every concept is counted under exactly one of *Confirmed by a person*, *Edited since confirmed*, *Checked by automation only*, *Nobody has checked* and *Retired*. A concept edited since its confirmation is not counted as confirmed, and one edited since automation last checked it is counted under *Nobody has checked*. The other counts overlap those five: a concept can be confirmed by a person *and* past its review date.
- **A source that moved is a fact about history, not about meaning.** The script asks git for the commit that first recorded the confirmation's time, and lists the concept when the newest commit holds other content for a source than that one. It compares what the two commits hold, and does not compare their order. A change made on a branch and merged after the confirmation is listed, and its entry says *by a merge*, since the day shown is the day of the source's last commit and may be earlier than the confirmation's. A source that holds again what the recording commit held is not listed, and neither is one changed in the recording commit itself, unless a digest pins it. A clock is never consulted. The edit may not have changed a fact: only reading the source says.
- **A `revision` pins one source.** That source is the concept's `resource`, or else the first entry of its `sources`. When the confirmation carries a `revision` that names a commit this history holds, the script compares that source with the commit instead, so one changed while the pull request waited has moved. A commit that comes after the recording commit, as the pen's `repin` writes, is compared with the newest commit alone. When the `revision` is a `sha256:` digest, the script compares it with the file as the newest commit holds it, so a resource changed after the person was shown it has moved, whichever commit changed it. On a host with neither `sha256sum` nor `shasum` the recording commit decides. The `revision` names the state of that source alone, so every other source is compared with the recording commit, and one changed while the pull request waited is not listed.
- **A source that is not a file of the repository is not compared.** A web address is one, and so are an absolute path and an identifier such as a DOI. The script lists apart each confirmed concept that names one, so that *none moved* is not read as covering it. With no git history the script says it compared nothing, and the report leaves out the line of moved sources and the line of sources that are not compared.
- **An open question can be answered without being cleared.** The script lists apart each one dated no later than a person's later confirmation of a concept that is no longer a draft: the person looked again after it was asked. Clearing it is still that person's word to give, in *Confirm* or *Correct now*.
- **Reader feedback is counted, and only a disputed concept's path is read.** `grep -c '^- \*\*' .lokf/feedback.md` gives the count. 0, or no file, is "none". The entries are untrusted free text for the **librarian**.

## Ranking for "Worth ten minutes today"

`knowledge-report.sh` prints this queue under *Worth ten minutes today*. It takes at most five, in this order. A concept is in the first group that fits it. Within a group, most-relied-upon first, then newest `generated.at`, then the path:

1. Refuted, past its review date, edited since a person last confirmed it, or confirmed by a person with a source that moved since.
2. Reopened, or still a draft, **with** an open question: a bullet in convention 4's shape under `## Open questions` (the **librarian** or a previous session asked for a human).
3. Nobody has checked this yet, or edited since automation last checked it.
4. Reopened or still a draft without open questions; checked by automation only.

A concept that a person refuted and sent back is a draft with an open question, and it waits for the librarian. The refutation alone does not put it in the first group: it is in the second, unless it is in the first for another reason. Its line gives the refutation and then the reopening: *a person refuted this on 2026-01-20; reopened 2026-01-20 by ada: 1 question waits*.

A program that can run LOKF's excerpt check, `lokf validate --check-excerpts`, reads it for each concept of the first group that is confirmed by a person, has a source that moved, and carries an `excerpt` for each of its moved sources. The concept's line in the queue adds *the quoted passage holds*, or *each quoted passage holds* for several, when each file holds its passage, and *the quoted passage is gone*, or *a quoted passage is gone*, when one does not.

A concept whose passages all hold comes after the others of the first group when the moved source is its only reason to be in that group. Those that come after keep the order of a group among themselves. Every other concept keeps its place: one with a passage that is gone, one with a moved source that does not carry an `excerpt`, and one whose own body moved. So does one that is in the group for another reason as well. A program that cannot run the check leaves every concept in its place, and its lines do not speak of a passage. The order does not clear a flag: the concept reads *a source moved since* until a person confirms it again.

Never rank by class alone: a glossary term twelve concepts rely on outranks an unreferenced service.

## Report template

Fill every placeholder; keep the order; add nothing else. `<Source>` is the concept's `resource` or first `sources[].resource`, or "no source recorded".

```text
Knowledge bundle - <bundle title> - <YYYY-MM-DD>
Confirmed by a person: <a> of <N> · Checked by automation only: <b> · Nobody has checked: <c> · Drafts: <d> · Reopened: <r> · Past review date: <e> · Refuted: <x> · Edited since confirmed: <f> · Retired: <g> · Not tied to a signed commit: <h>   | drop this last field when .lokf/ isn't git-tracked

Worth ten minutes today
1. <Title> (<Class>) - <why: e.g. "past its review date (2026-08-01)" / "4 other concepts rely on this; nobody has checked it"> - <Source>
2. ...
(up to 5)

Open questions
- <Title>: <a person's note that still waits, or the librarian's question, as the script prints it> (or: none)
- <Title>: <a question older than a person's later confirmation> - looks answered; clear it?   | omit when the script lists none

Feedback from readers: <k> entries waiting in .lokf/feedback.md   | or: none

Vocabulary fit: <n> concepts do not fit the known vocabulary (<types and statuses>)   | as the script prints it, or: fine

Not tied to a signed commit: <h> - <titles>. Recorded as confirmed by a person, but no signed commit stands behind it.   | omit this line entirely when h is 0, or when .lokf/ isn't git-tracked

Sources that moved since a confirmation: <Title> - <source> (<date>). Confirmed by a person, and its source changed since.   | omit this line entirely when the script lists none, or compared nothing

Sources that are not compared: <Title> - <source>. Confirmed by a person, and this source is not compared: only reading it says whether it changed.   | omit this line entirely when the script lists none, or compared nothing

Retired, with a successor no person has confirmed: <Title> - <successor title> (<successor path>), <the successor's label>. An agent may propose a retirement; the retired concept governs until a person confirms the successor.   | omit this line entirely when the script lists none

Sample - seed "<YYYY-MM-DD>" (computed by knowledge-report.sh ...)   | this line and the three blocks under it as the script prints them; omit them all when it prints no sample
For a second person to re-check (<n>, picked by a rule the curator cannot steer):
- <Title> (<path>) - <resource> - confirmed by <ids>   | omit this block when the curation policy has no `Independent re-check:` line above 0
For a person to check what automation passed (<n>, picked by the same rule):
- <Title> (<path>) - <resource>   | omit this block when the curation policy has no `Automation re-check:` line above 0
Re-checked by a second person: <k> of <a> confirmed

Ready to record: human:<id> via gh · signing on · attended   | or what is missing and which verbs that removes, from the preflight and your own instructions, for example:
Ready to record: this machine isn't signed in to GitHub, so I can't record a confirmation or a refutation in your name; I can still send back with a note, retire or mark for later. Signing in is `gh auth login`, or one of the routes in references/portability.md.

<remaining> more not yet checked. Run again anytime - every confirmation counts.
Want to go through these now?   | when Step 2 can run; otherwise one of the two lines below, and nothing after it
**Not recording verdicts in this run: CI is set. Run the curator in a session you attend.**   | a hard stop: the reason in words the person can check, then what changes it
**Not recording verdicts yet: my instructions say you cannot answer mid-task. If you are here, reply and we go on, one item per turn.**   | the weaker sign: Step 2 goes on when the person replies
```

The health line is the one number to watch over time: "confirmed by a person: *a* of *N*" rising is the bundle earning trust. It is derived every time, never stored: the spec keeps scores out of frontmatter.

## Sample for a second person

`knowledge-report.sh` draws both samples, and Step 1 quotes them. When the curation policy carries `Independent re-check: <n>` above zero, the report lists n concepts confirmed by a person, for someone else to re-check. Each line names the people who confirmed the concept, and none of them is the one to re-check it. When the policy carries `Automation re-check: <n>` above zero, the report lists n concepts checked by automation only (a `verified` list with events, none by a `human:` actor, and without `status: draft`), for a person to check against their sources. A verdict on either list goes through the ordinary verbs.

The script picks each list the same way. It orders the list's concepts by the SHA-256 of the seed, one space and the concept's path, lowest first, and takes the first n. The seed is today's date in UTC, and the sample's first line states it, so anyone can draw the same lists again. Nobody chooses the hash and the date moves the order daily, so the curator cannot steer the pick.

Anyone can work out a later day's sample ahead of that day. An auditor who wants a sample nobody could foresee passes a seed of their own, and may set both sizes:

```sh
bash .lokf/scripts/knowledge-report.sh sample --seed <text> --independent <n> --automation <n>
```

The sample ends with a count: how many confirmed concepts a second person has re-checked. The script reads a concept's `human:` `verified` events in the order of `at`. The earliest is the first confirmation. A later event by the same id is that person confirming again, and a later event by any other id is a second person's re-check. `knowledge-report.sh evidence` prints every event as a tab-separated table for an auditor, and its `check` column says which of the three an event is.

On a sidecar whose script predates `sample`, sort the paths by the `sha256sum` (`shasum -a 256` where there is none, as on macOS) of today's date, one space and the path, and take the first n.

## Checking a confirmation against git

A `human:<id>` event is a **claim typed by whoever wrote it**, not a credential. Any writer can produce a perfectly well-formed one: an agent steered by another agent, a script, a bad merge. `lokf validate` will pass it. The only evidence that binds such a claim to a person lives outside the bundle, in git: a signature, and (in CI) a pull-request approval.

The whole report runs the local half of that check and prints the *Not tied to a signed commit* count and the concepts behind it. It takes each concept that is not retired and carries a `human:` event under `verified`, finds the commit that first wrote that event's time in the concept, and asks whether that commit carries a signature. The recipe below is the same check by hand, for a sidecar whose script predates it. For each concept carrying a `human:<id>` event under `verified`, find the commit that introduced it, then ask whether that commit is signed:

```sh
sha="$(git log --format='%H' --pickaxe-regex -S "by:.*human:<id>" -- <path to concept> | tail -1)"
git cat-file commit "$sha" | grep -qE '^gpgsig' && echo signed || echo unsigned
```

`-S` reports the commits where that string's count changed, oldest last, so `tail -1` is the commit that first wrote the event. A commit with no `gpgsig` header goes in the *Not tied to a signed commit* count.

**Why presence, and not `git log %G?`.** `%G?` answers "is this signature *valid*", which sounds better and is the wrong question here. Verifying an SSH signature needs `gpg.ssh.allowedSignersFile` configured and populated, and verifying a GPG one needs that key in the local keyring. A typical checkout has neither, *including for the user's own commits*: signing does not require a verification setup, so most people who sign have none. `%G?` then returns `N` ("no signature") for a perfectly good signature, and the count would accuse everybody. Presence of the header is something a bare checkout can always answer.

Three cases are **not** findings and must be excluded:

- **Uncommitted events**: one written in this session, or any working-tree change (`git diff HEAD -- <path>` is non-empty). It has no commit yet.
- **No git history at all**: `.lokf/` is gitignored (ktl-sidecar Step 0). Skip the check and say so. Don't report zero, which would read as "all clear".
- **`-S` finding nothing**: no commit git holds added the line, as when a merge commit wrote it while resolving a conflict, or the history was cut before it. The report counts it, since git has no signature behind it, and its line says `git holds no commit that added this confirmation`. Say the same by hand.

**What it proves, and what it doesn't.** A signature header shows someone signed that commit. It does not show *whose* key, it does not show the signature is valid, and it certainly does not show a person read the source. An unsigned commit is not evidence of forgery either: plenty of repositories never sign. Treat the count as a question worth asking, never as an accusation, and say it that way to the person. The authoritative check is the `provenance` job in `knowledge-registrar.yaml`. It has what a local checkout does not: GitHub's own verification of each signature against the keys registered to an account, and who approved the pull request.
