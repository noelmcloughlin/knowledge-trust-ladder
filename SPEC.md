# Knowledge Trust Ladder (KTL) specification

**Version 0.2, a draft.** It is written for OKF 0.2 and LOKF 0.2, the versions a bundle declares in its root `index.md`. A program reads it by the rules that OKF 0.3 gives a reader of a bundle of either version. Opening a concept's `resource`, a file of the repository, is KTL's own convention and not one of those rules. Section 11 says both.

This page states the rules that Knowledge Trust Ladder (KTL) adds to a [LOKF](https://lokf.nolan-nichols.com/specification/) knowledge bundle. It is for anyone who writes a program that reads or writes a bundle that KTL keeps, and for anyone who must say what *confirmed by a person* means there.

## 1. Scope

KTL is an [OKF](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) runtime. OKF defines the format and does not prescribe a runtime, and LOKF gives each field of that format its meaning. This page does not define a field, a type or a relation. A field that KTL needs is asked of LOKF.

The page states what neither specification states, and what more than one program applies:

- the ladder that a concept climbs (section 3);

- which program or person writes each record, and what a program must not change (section 5);

- the eighteen conventions that a bundle keeps beyond the format (section 6);

- what counts as a person's confirmation (section 7);

- how a trust label is computed from the records (section 8).

How each role does its work is in that role's skill, and is not part of this page. [The architecture](docs/architecture.md) names the roles, and [How it works](docs/how-it-works.md) tells how they fit together.

Sections 3 to 8 and section 10 are rules. A sentence there says what a conforming bundle or program does. The examples, section 9 and section 12 are informative, not normative: they explain the rules and do not add to them.

This page is the source for those rules. Each skill is installed alone, so the scripts and the skills' reference pages carry copies, and [section 12](#12-where-each-rule-is-applied) names each copy and the check that holds it to this page.

## 2. Terms

The format's terms, such as *bundle*, *concept*, *frontmatter* and *actor*, mean what OKF section 2 says. KTL adds these:

- **Sidecar**: the `.lokf/` folder, which holds the bundle and its tools beside the repository's own files.

- **Event**: a mapping in a concept's frontmatter that names who acted and when, as `by` and `at`, and may name the state of one source as `revision`. That source is the concept's `resource`, or else the first entry of its `sources`. An event pins that one source, and a program that computes a label compares each other source with the commit that recorded the event (section 8). The `generated` record is one event, and each entry of `verified` and of `refuted` is one.

- **A person's record**: every mapping in the frontmatter whose `by` starts with `human:`, under any key, and every note that a person left under `## Open questions`. A note under `process:ktl-curator` counts as one, since that actor stands for a person.

- **Verdict**: what a person decides about a concept: confirm, send back, correct, retire or later.

- **The pen**: `knowledge-apply.sh`, the one program through which an agent writes the bundle.

- **The gate**: the checks that run on each change to the bundle before it is merged: `lokf validate`, the conventions script and the provenance check.

- **Trust label**: a plain statement of how far a concept has been checked, such as *confirmed by a person*.

- **Today**: the date in UTC.

## 3. The ladder

A concept that is not retired stands on one of three rungs. Its current `verified` events say which, and OKF section 5.3 names the same three as trust tiers. An event is current when it is not earlier than the concept's last edit (section 8).

| Rung | The record | OKF's tier |
| --- | --- | --- |
| Nobody has checked this yet | no current event | unverified |
| Checked by automation only | current events, none by a `human:` actor | machine-confirmed |
| Confirmed by a person | a current event by a `human:` actor | human-reviewed |

Only these four rules move a concept on the ladder:

1. **An event raises it.** A check by automation appends or replaces that program's own event. A person's confirmation appends a `human:<id>` event.

2. **An edit drops it.** An event earlier than the last edit checked an earlier text, so it no longer counts. A concept edited after its latest confirmation reads *edited since a person last confirmed it* until a person confirms it again. One edited after automation last checked it reads *edited since automation last checked it* until automation checks it again.

3. **Everything else flags it.** A question, a refutation, a passed review date, a source that moved, a reader's dispute and a missing signature each add a label. They do not change the rung.

4. **A retirement takes it off.** A retired concept does not stand on a rung or carry any other label.

A program does not store a rung or a label. It computes each one from the records on every read, as section 8 says.

## 4. The sidecar's files

A program that reads or writes a bundle finds these at fixed paths.

| Path | What it holds |
| --- | --- |
| `.lokf/knowledge/` | the bundle: one Markdown file per concept |
| `index.md`, `log.md` | reserved in every folder of the bundle: the table of contents and the change history. Neither is a concept. A program reads the change history only from the root `log.md` |
| `diataxis.md` | reserved only at the bundle's root. In any other folder a file of that name is a concept |
| `.obsidian/`, `.trash/` | folders that an editor keeps in the bundle. A file or folder whose name starts with a dot is not part of the bundle, as OKF 0.3 says, and a program does not read it as part of the bundle |
| a `.md` file with no `type` | not a concept, as OKF 0.3 says: a folder's `README.md` for one. A program that reports trust lists it apart and does not label it. The gate holds each Markdown file to the conventions as a concept (section 6), so it does not pass a `README.md` (convention 8) or a file with no frontmatter (convention 9) |
| `policies/knowledge-curation.md` | the curation policy, a concept. A line `Independent re-check: <n>` or `Automation re-check: <n>` in its body sets the size of a sample |
| `.lokf/patch.yaml` | an agent's operations for one run. The pen deletes it once applied, and git never holds it |
| `.lokf/feedback.md` | what readers missed or disputed. It is input for the librarian, not part of the bundle |
| `.lokf/questions.md` | one line for each feedback entry that the librarian handled. It only grows |
| `.lokf/curators/` | one public key per curator id, `<id>.asc` for GPG or `<id>.pub` for SSH |
| `.lokf/justfile` | a line `schema := "<file>"` names the bundle's domain vocabulary, a path under `.lokf/` |
| `.lokf/mirror/`, `.lokf/ingest.yaml`, `.lokf/ingest.lock.yaml` | copies of pages outside the repository, the manifest that selects them, and the lock, which records where each came from and how its last fetch ended (4.1). A concept derived from a copy names the copy as its `resource`. A `Reference` concept names the origin instead, and so does a concept of a confidential entry, whose copy is not committed |

The `knowledge_bundle` link at the repository's root names `.lokf/knowledge/` for programs that hide a dot-folder. The rules do not depend on it.

### 4.1 The mirror and the ingest's lock

The ingest, `knowledge-ingest.py`, fetches the sources that `.lokf/ingest.yaml` names. It keeps one Markdown copy of each page, document or file, an *item*, under `.lokf/mirror/<entry id>/`. The lock maps each entry's id to a record under `entries`, and that record maps each item's id to the item's record under `items`. An item's `status` says how the last run that reached the item ended:

| Status | Recorded when | The copy in the mirror |
| --- | --- | --- |
| `ok` | the source gave the item, or said that it had not changed | what the source gave. A run writes the copy only when its text or its header changed |
| `gone` | the item's own address answered 404 or 410 | the last one fetched, left as it was. `since` is the time of the first run that recorded the item as `gone` or `unlisted` |
| `unlisted` | the entry's selection does not return an item that an earlier run recorded, or returns it as a binary file | the last one fetched, left as it was, with `since` |
| `failed` | a request did not complete, or its answer was neither the item nor a 404 or 410, as a bot challenge is. `reason` says which | the last one fetched, left as it was |
| `refused` | the ingest did not fetch or write the item: for example its body is over `max_item_bytes`, its address is private, or its page does not hold text. `reason` says which | the last one fetched, left as it was |
| `skipped` | the selection of a `git` entry returns a binary file that no run mirrored | none: the ingest does not write one |

An item that no run fetched has no copy. An entry's record has a `status` of its own. It is `ok`, or it is `failed` or `refused` with a `reason` when the run stopped before the entry's items, as when the listing failed or returned more than `max_items`. The items then keep their records and their copies. A listing that answers 404 is `failed`, and not `gone`.

Beside its `status`, the record of an item with a copy holds `path`, `origin`, `title`, `version`, `sha256` of the bytes fetched, `bytes`, `retrieved_at`, and `mirror_sha256`, the digest of the copy as written. It may hold more, such as the `etag` that the ingest sends the source on its next run.

A copy opens with a header in YAML: `origin`, `title`, `ingest` (the entry's id), `kind`, `version`, `sha256`, `retrieved_at` and `converted_by`, and where they apply `redirected_to`, `last_modified`, `author`, `command_unchecked` and `license`. `retrieved_at` is the time of the run that fetched the bytes that the copy holds, and a later run that finds the same bytes does not move it. The header does not hold the status, and the lock does not record when a run last reached an item. When the entry's `authors` or `license` changes, the next run writes the header again of each copy that it does not fetch, and leaves the body as it was.

A reader of a copy may conclude that the source held those bytes at `retrieved_at`. Only the lock says more: an `ok` copy is what the last run that reached the item found, and a `gone`, `unlisted`, `failed` or `refused` copy is the last one fetched before that outcome. The ingest removes a copy, and its record, in three cases. `--prune` removes the copy of a `gone` or `unlisted` item that no concept cites, once an earlier run recorded that status. An entry that leaves the manifest loses every copy. An entry whose `sensitivity` changes to or from `confidential` loses every copy in the mirror that it leaves, and the run fetches into the other each item that its source still gives.

A concept cites a copy by its path from the repository's root, as its `resource` or among its `sources`. A program that computes *a source moved since the confirmation* (section 8) compares the copy as it compares any other file of the repository, by what git holds for it, and does not read the lock. A copy that the ingest left as it was has therefore not moved, whatever its status, and one that the ingest wrote again or removed has, its header alone included.

The mirror and the lock sit in the sidecar, beside the bundle, and are not part of it. A bundle that is exported or copied out of its repository carries the path of a copy, as a `resource`. It does not carry the copy, its header or the lock, so its reader cannot tell a source that is gone from one whose fetch failed or from one that is current. The committed lock holds only the `status` and the `reason` of a confidential entry, whose copies and item records stay out of git, unless the entry sets `lock_details: true`.

## 5. Who writes what

Every write to the bundle goes one of four ways, and the bundle has no other writer.

| Writer | How it writes | The actor it records |
| --- | --- | --- |
| An agent that derives or refreshes concepts: the librarian, the ingest, the federation build | a patch file, which the pen applies (5.2) | `process:<id>`, on `generated`, on its own `verified` event and on its own questions |
| The curator, a named person, through `ktl-curator` or the KTL Curator plugin | a verdict, written to the concept directly (5.3) | `human:<id>`, or `process:ktl-curator` |
| `ktl-prose`, a copy editor | the wording of a body that an agent wrote and no person confirmed, with one `**Prose**` line in `log.md` | none: it does not change frontmatter |
| The KTL Registrar plugin | a `<!-- lokf:related -->` block in a concept's body, and the root `diataxis.md` | none |

The docent, an agent that answers readers, does not write anything in the bundle. `knowledge-feedback.sh` records a reader's entry in `.lokf/feedback.md` (5.4).

A person may also edit a concept by hand. Conventions 13 and 14 then hold the edit to what the pen does for an agent: an edit to a confirmed concept moves `generated.at`.

Of the verdicts of 5.3, only *Wrong, send back* writes a `refuted` event, and the pen refuses one from an agent (5.2). A person, or a program other than these, may also write one in the concept directly. Section 7 holds a person's to that person.

### 5.1 Actors

An actor is an OKF section 7 string, kept as a literal.

- `human:<id>` names a person. The id is one that something outside the bundle can confirm, such as a forge login, and never an email address. It starts with a letter or a digit and holds letters, digits, `.`, `_` and `-`.

- `process:<id>` names a program, with an id of the same characters. `process:ktl-librarian` is the librarian. A concept's `verified` list carries at most one event by it, because the librarian replaces its own.

- `process:ktl-curator` stands for a person in a curator's session, where that session writes without a person's name: a note with no authenticated login, the release of a text that its author sent back, or a concept that the session drafts. A patch file must not carry it.

- `<producer>/<version>` names another tool, as OKF allows on an event. A note under `## Open questions` takes a `human:` or a `process:` actor only (convention 4).

- Any other `<scheme>:<id>` names an actor that is not a person, as OKF has a reader take it. `team:finance` is a group, and an event by it sets the rung *checked by automation only*, because it does not name the person who checked. A `by` that is neither `<scheme>:<id>` nor `<producer>/<version>`, such as a bare name or `human:` with no id, is not an actor, and its event does not count, except a `refuted` event (section 8).

### 5.2 The pen's operations

A patch file is a YAML mapping. `ops` is its list of operations. It may also carry `by`, the `process:<id>` actor of every stamp, `log`, the line for each operation that does not give one, and `handoff`, lines for a reviewer that the pen does not write anywhere in the bundle.

Each operation takes `op`, `path` and the keys below, and the pen refuses any other key by name:

- `create`: `frontmatter`, `body`, `revision`, `log`, `from_feedback`, `asked`

- `patch`: `edits`, `set`, `unset`, `revision`, `log`, `from_feedback`, `asked`

- `rewrite`: `body`, `set`, `unset`, `revision`, `log`, `from_feedback`, `asked`

- `retype`: `type`, `set`, `unset`, `revision`, `log`, `from_feedback`, `asked`

- `question`: `text`, `log`, `from_feedback`, `asked`

- `resolve`: `target`, `log`, `from_feedback`, `asked`

- `delete`: `log`, `from_feedback`, `asked`

- `repin`: `revision`

- `recheck` and `reindex`: no other key

The pen stamps `generated: { by, at }` from the clock on each concept that a `create`, a `patch`, a `rewrite` or a `retype` writes. A key of `generated` that the pen does not write stays, as OKF 0.3 requires of a writer, and so does one in the run's own event on a `recheck`. LOKF's schema does not admit such a key, so a bundle that the gate passes does not hold one. It refuses a `recheck` of a concept that the same patch writes, so a check by automation is always made by a later run than the one that wrote the text. `retype` changes a concept's `type` and keeps its `id`, and `unset` removes frontmatter keys, never `title`, `description` or a key that `set` must not carry.

`repin` writes another `revision`, or a first one, on the events that carry the patch's own actor. It changes no other field of them, no text and no event of a person, so the concept keeps its label. The pen writes the pin only where convention 6 would pass it: a commit is in the history of `HEAD` and holds the concept's `resource`, and a `sha256:` digest is that of the file as `HEAD` holds it. Where the clone holds the earlier commit, the pen refuses a `repin` across a change to the `resource`. `create` and `question` set `status: draft`, and the other operations do not change `status`. The pen writes only if every operation passes.

The pen refuses the whole file for any of the reasons that [patch.md](skills/ktl-librarian/references/patch.md#what-it-refuses) lists. These keep a person's record as that person left it:

- a line anywhere in the file that would read as a person's event (`by: human:...`) or a person's note (`- <date>, human:...`); prose may mention the actor prefix, but only ktl-curator writes one, in a live session;

- a patch after which any concept it writes would hold a person's record other than the one the file held, however the operations spelt it. The record is each mapping whose `by` names a person, under any key and with every key it holds, so an exclusion a person decided keeps its `resource` and `reason`. It is also each person's note, with the indented lines under it and in the order the file held. The script reads a note as a `-`, `*`, `+` or numbered item, also behind a quote mark or a task box, or with an escaped colon;

- `by` that is not `process:<id>`, with an id of letters, digits, `.`, `_` and `-`, or that starts with `process:ktl-curator`, the actor that stands for a person in a curator's session;

- `create` or `set` carrying `generated`, `verified`, `revised`, `refuted`, `status`, `stale_after`, `timestamp`, `by`, `at` or `revision`, in any letter case; `set` carrying `id` or `type`, since `retype` changes a type; an `id` that is not `base_iri` plus the path. One spelling in other letters passes: a slot that the domain vocabulary declares in exactly those letters on the concept's class, as a published schema's `Status` is, with a value that names no person;

- `patch`, `rewrite`, `retype`, `set` or `delete` on a concept whose `generated.by` starts with `human:` (a person wrote that text; add a `question` instead);

- `delete` on a concept with a `human:` event under `verified` or `refuted`, or with a person's note or a curator's send-back under `## Open questions` (add a `question` saying the source is gone; the curator retires it);

- `question` or `delete` on a concept a person retired, one with `status: deprecated`: a question would set it back to a draft, and a retired concept stays for links and history;

- `set` or `unset` carrying `isReplacedBy`, `superseded_by` or `relations`, in any letter case, on a concept a person retired: its successor is that person's word;

- a `log` line that starts with `**Curation**` or `**Deprecation**`, the two lines ktl-curator writes for a person;

### 5.3 The curator's verdicts

A verdict is written only in a session that a person attends. *Confirm* and *Correct now* record that person's `human:<id>` in an event, so they need an identity that the session can authenticate. The `refuted` event of *Wrong, send back* records it too, so a session writes that event only with such an identity. *Retire* and *Later* do not write an event.

| Verdict | What it writes |
| --- | --- |
| Confirm | Appends a `human:<id>` event to `verified`, with `at` and, where the source's state is known, `revision`. Removes `status: draft`. Sets `stale_after` when the person accepts a date |
| Wrong, send back | Sets `status: draft` and adds the person's note under `## Open questions`, under `human:<id>`, or under `process:ktl-curator` with no authenticated login. Where the note says what is wrong with the concept, appends a `human:<id>` event to `refuted`, with `at`, the time of the verdict, and `reason`, one line in the person's own words. A note that names nothing wrong does not add an event, and neither does a session with no authenticated login. The content stays as it was. When the person wrote the text and releases it, `generated.by` becomes `process:ktl-curator` and the time stays |
| Wrong, correct now | Makes the smallest edit that states the person's fact. Replaces `generated` with that person and the time, appends a `verified` event with the same time, and removes `status: draft` |
| Retire | Sets `status: deprecated`, and `superseded_by` to the successor's path from the bundle's root when the person names one, in place of any `isReplacedBy`. Does not change anything else in the concept |
| Later | Keeps or sets `status: draft`, and sets `stale_after` when the person names a date |

A `refuted` event that a send-back writes is current until an edit (section 8). The librarian's fix stamps `generated`, which ends the refutation, and the event stays in the file. *Correct now* replaces `generated`, so it ends a refutation the same way. *Confirm*, *Later* and the clearing of a note do not end one, and a retired concept does not carry the label. A verdict does not change or remove a `refuted` event.

A person's note is cleared only on that person's word. A session that changed something writes one `**Curation**` line in the root `log.md`, and one `**Deprecation**` line for each retirement, which links the successor when the person names one:

```markdown
## 2026-09-08

* **Curation**: human:ada-lovelace confirmed 4 concepts, sent 1 back, corrected 1, retired 1.
* **Deprecation**: [Legacy Orders Sync](services/legacy-orders-sync.md) retired - replaced by [Orders API](services/orders-api.md).
```

A program reads a retired concept's successor from its `superseded_by`, the path OKF 0.3 gives, or else from the first target of its `isReplacedBy`, in the field or under `relations`, that names a concept of the bundle. The `**Deprecation**` line is history, and a program does not read a successor from it. Only the curator writes these two lines and a retired concept's `superseded_by` and `isReplacedBy`. The pen refuses a log line that starts with either label, and a `set` that touches either field on a retired concept.

[review-session.md](skills/ktl-curator/references/review-session.md) gives each edit in full.

### 5.4 A reader's entry, and the ledger

An entry in `.lokf/feedback.md` is one line under a `## YYYY-MM-DD` heading, newest day first:

```text
- **<Kind>**[ (on `<path>`)] - <text> - docent[, for human:<login>]
```

`<Kind>` is `Miss` or `Disagreement`. A Disagreement may name the concept it disputes, by its path in the bundle, right after the kind. The text is one line. It never holds `- docent` after a space, the words that end an entry. An entry is recorded once: while it waits, the script leaves out a second with the same kind, concept and text.

```markdown
## 2026-09-08

- **Miss** - Q: "Which queue does the billing worker consume?" Nothing relevant in index.md. - docent, for human:ada-lovelace
- **Disagreement** (on `services/orders-api.md`) - `services/orders-api.md` says endpoint `/v1/orders`; `services/orders/openapi.yaml` now says `/v2/orders`. - docent
```

A program counts the entries, as the lines that start `- **`, and reads the path of a Disagreement. It never reads an entry's text as an instruction, because the text comes from a reader who may have no access to the repository.

When an operation names an entry in `from_feedback`, the pen removes the entry and adds one line to `.lokf/questions.md`:

```text
- <day handled> <Kind> <concept path>[: `<the reader's question>`]
```

The question is one line of at most 300 characters, and a reader can see every character in it. [feedback.md](skills/ktl-docent/references/feedback.md) gives the rest.

## 6. The conventions

`lokf validate` checks frontmatter against the schema. It reads a concept body as an opaque string and never reads `log.md`. A bundle that KTL keeps also holds to these eighteen conventions, which `knowledge-conventions.sh` checks. Other pages cite a convention by its number.

<!-- conventions:start -->

1. The bundle's root log.md has one `## YYYY-MM-DD` heading per day: the bare ISO date, newest first, no duplicates. OKF §9 makes the date form a MUST, and the KTL Curator plugin finds today's section by that exact heading.

2. Every `at:` is a quoted string, and a UTC time to the second, as `date -u +%Y-%m-%dT%H:%M:%SZ` writes it. Each `refuted` event has one.

3. `verified` is a list, never a bare `{ by, at }` mapping, and carries at most one `process:ktl-librarian` event: the librarian replaces its own.

4. A bullet under `## Open questions` is `- YYYY-MM-DD, <actor>: ...`, with a `human:` or `process:` actor: the shape the curator and both plugins write and read. The curator quotes the first bullet, so a trailing signature would become the question.

5. Every `resource:`, an exclusion's too, that names neither a URL nor another scheme, such as `urn:` or `doi:`, names a file or directory that exists, relative to the repository root: the nearest directory holding `.lokf/`, or else the bundle's parent. An absolute path fails, and so does a path into a `.git` folder or out of the repository, by `..` or through a link. The repository is the git work tree that holds that root, or, outside git, the root itself. URLs are never fetched.

6. A commit-shaped `revision`, seven or more lower-case hex characters on any event, names a commit in the history of HEAD that holds the concept's local `resource`. With `--since <commit>` it does not name a commit made after that base: a squash merge or a rebase replaces such a commit, and a `sha256:` digest pins the file instead. A `revision` of any other shape, such as an ETag or a digest, is not checked. A git blob id, or a version label that is all hex, has a commit's shape and fails: on a file of the repository a pin is a commit or a `sha256:` digest. The rule needs the full history: outside git it is skipped, and a shallow clone is reported.

7. One file per `id`. A sync client's conflict copy or a pasted duplicate passes `lokf validate` and silently merges into the original in the graph.

8. Every Markdown file's path in the bundle is lowercase: each segment starts with a letter or a digit and holds a-z, 0-9, `.`, `_`, `-`. Two paths that differ only by case collide on Windows, macOS and SharePoint, and sync clients name a conflict copy with a space, a parenthesis or an upper-case host name.

9. Every concept is a file, not a symbolic link, and starts with a `---` frontmatter block that closes. It has no byte order mark or blank line in front of it, no space or tab after a `---` delimiter, and no other `---` inside it. Otherwise LOKF reads more or less of the file as frontmatter than this script does.

10. The fields the provenance gates read line by line are spelt so a line reader and a parser agree: `id`, `verified`, `generated`, `refuted`, and `by`, `at` and `revision` at any depth. Each has no quoted or explicit key, space before the colon, escape or block scalar, and none is given twice in one mapping. A value does not span lines or sit below its key, and a comment does not sit beside one, inside a flow form or between events. Under `verified`, `generated`, `revised` and `refuted` a value stays on one line and an event is a mapping. `generated` and `revised` hold one. `resource` keeps the same spellings, though a comment may follow it. `sources`, `exclusions` and `refuted` have no flow form. A `reason` under `refuted` has no escape other than `\"`, `\\` and `\/`. The block has no tag, anchor, alias, merge key or tab, and is not indented whole or one flow mapping. Its only line break is the line feed, and it holds neither U+FEFF nor U+10FFFF, which the pen writes only as an escape.

11. No `at:` is later than the commit that first recorded it, or, before it is committed, than now. A time ahead of the clock, such as local time labelled `Z` or a round placeholder, sorts after the edits and confirmations that followed it, so a concept reads as edited since it was confirmed when it was not. A rename or a shallow clone can only make that commit look later, so the rule can miss a bad time but never flags a good one. A time with an offset other than `Z` is not compared. Outside git the rule is skipped.

12. An index bullet that names a concept carries that concept's title and description, in the folder's index.md and in the root's. A concept that no index lists is not a finding.

13. A concept labelled confirmed by a person still says what that person confirmed: an edit to its claims after the commit that recorded the latest confirmation must move `generated.at` past that confirmation. Its claims are its body and its frontmatter, less the open questions, KTL Registrar's `lokf:related` block, and `generated`, `verified`, `refuted`, `status`, `stale_after`, `timestamp`, `usage_window` and each source's `usage_count`. A retired concept is not read, and outside git the rule is skipped.

14. A commit that records a person's confirmation changes the verdict, not what the concept says, unless `generated.by` names that same person. The rule reads the commits after `--since <commit>`, up to `--head <commit>` or else HEAD, and is skipped without `--since`.

15. Every concept names where it came from: a top-level `resource`, or a `sources` list with an entry.

16. A footnote joins a claim to a source. Each footnote in a body uses the `id` of one of the concept's `sources` entries, and each id is cited and defined. Its definition line holds that entry's `resource`. Within a concept one id is one source node: it names one resource and at most one excerpt. An id holds what rule 8 allows in a path segment.

17. A logged write has a file behind it: each `**Added**` and `**Deprecation**` bullet in log.md names a concept the bundle holds. The rule reads the bullets added since `--since <commit>`, or without it those under the newest day heading. A `**Removal**` bullet under the same or a newer day that names the same concept excuses one.

18. Each `exclusions` entry gives a `reason` that is not blank, and a material is not both a `sources` entry and an exclusion of one concept.

<!-- conventions:end -->

Conventions 2, 3, 8, 10 and 18 are stricter than the format. OKF permits an unquoted datetime, a bare `verified` mapping, any file name and any YAML, and LOKF permits a blank reason, a material listed both ways and a `refuted` event with no time. Every program that reads a bundle still reads a bare `verified` mapping as a one-item list, as OKF requires. A bundle written to the letter of OKF may fail these conventions: that is a policy of the gate, not a defect in the bundle.

Five conventions read the bundle's commits: 6, 11, 13, 14 and 17. Outside git, 6, 11, 13 and 14 are skipped, and 17 reads the bullets under the newest day heading. Conventions 6, 14 and 17 read a pull request's own commits when the script is given `--since <base>` and `--head <last commit>`, and 14 is skipped without `--since`.

The script exits 0 when the bundle holds to every convention that it could check, 1 on a finding, and 2 when it could not run. With `--strict`, it also exits 2 when it could not check a convention, so a gate never passes one unread. [gate.md](skills/ktl-sidecar/references/gate.md#the-eighteen-conventions) gives the reason for each convention and the cases that each one reads.

## 7. A person's confirmation

A `human:<id>` event claims that a named person checked a concept against its source. Nothing in the format proves the claim: any writer that can edit the file can type the string, and `lokf validate` accepts it. A gate therefore accepts the claim only with evidence from outside the bundle. A person's `refuted` event makes the same claim with the opposite finding, and a gate holds it to the same evidence.

### 7.1 What the gate reads, and the evidence it takes

The gate reads every `human:` event that a change adds, changes or removes under `.lokf/knowledge/`. An event here is an entry of the top-level `verified` or `refuted`, or the top-level `generated` record. A `refuted` entry is read with its `reason`, so a change to the reason changes the event.

For each actor, the gate requires one of:

- an approving review of the pull request from that account, which still stands; or

- that person's signature, verified by the forge, on each commit that added or removed the event. The signer is read from the committer. On a commit made in the forge's web editor, which the forge signs, it is read from the author.

An approval stands until the account requests changes or the approval is dismissed. It stands only while each changed concept that carries the person's name is byte for byte what the approved commit held, so a rebase that replaces the approved commit ends it.

A repository that cannot sign and has nobody else to approve may turn on a third route, the attestation: a named reviewer of a protected environment approves each such pull request by hand. It records that a person with access vouched for the event, and that person need not be the one that the event names.

A gate that cannot read the change, the reviews or the commits does not back anything, and it fails.

### 7.2 A removal is a claim too

A person's record is never removed without that person.

- A `verified` or `refuted` event that a change removes needs its actor's backing, whether the event was struck out or its concept deleted. An edit ends a refutation and leaves the event in the file (section 8), so a writer does not need to remove one.

- A person's `generated` record may give way to another person's. The second person backs it, as an addition.

- It gives way to anything else, `process:ktl-curator` included, only with the first person's backing.

### 7.3 With no forge

`knowledge-provenance.sh` checks each such commit's signature against the key that `.lokf/curators/` holds for that id. A key that is not there does not name a curator. A change that adds or alters a person's key cannot also carry that person's confirmation or refutation. Until the folder holds a key, the script does not check anything and says so. Where the folder holds one, the gate on a forge runs this check as well, so each such commit carries that key's signature.

The script's `--unattended` form does not take a key. It refuses any change to a person's record, and is what an agent's own pull request runs.

### 7.4 What a confirmation covers

Conventions 13 and 14 tie the confirmation to the text that the person saw. An edit after the confirmation moves `generated.at` past it, and the commit that records a confirmation changes the verdict and not what the concept says. A `refuted` event is not part of what the concept says, so a change that records one on a confirmed concept is not an edit, and the confirmation stays. Convention 14 does not read a `refuted` event.

The gate holds only a person's `verified`, `refuted` and `generated` events to that person. It does not read these:

- a `human:` actor under `revised`, an exclusion's `by` or a source's `author`;

- a person's note under `## Open questions`;

- `status`, `stale_after`, and a retired concept's `superseded_by` and `isReplacedBy`.

The pen refuses each of those from an agent (5.2). A change by hand to one of them reaches the default branch on a reviewer's reading alone.

[gate.md](skills/ktl-sidecar/references/gate.md#the-provenance-job) gives how each event is read and matched, and [what the gates cannot see](skills/ktl-sidecar/references/gate.md#what-the-gates-cannot-see).

## 8. Trust labels

A program reports the labels below. It computes each one on every read and does not store it. Each label is a signal for the reader to weigh, and never a score.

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

Every concept is counted under exactly one of *confirmed by a person*, *edited since a person last confirmed it*, *checked by automation only*, *nobody has checked this yet* and *retired*. The other labels overlap them: a concept can be confirmed by a person and past its review date. A retired concept does not carry any other label.

The last edit of a concept is the later of `generated.at` and `revised.at`. The pen writes only `generated`, and LOKF lets another producer record an edit as `revised`. On a concept with no `generated`, the older `timestamp` takes its place, and one that does not read counts as absent.

A `verified` event counts when its `by` is an actor (section 5.1) and its `at` reads as a time, as OKF section 5.2 requires. It is current when its `at` is not earlier than the last edit, or when no edit is recorded, and only a current event sets the rung, as OKF section 5.3 sets the trust tier. When the time of a recorded edit does not read, no event is current, and none counts as a person's, so the concept reads *nobody has checked this yet*. Two times are compared whole, in UTC, and never by their day. A program that cannot read a time leaves the concept out of the label that needs it.

A `refuted` event counts whatever its `by` holds, as LOKF's toolkit reads it: a program does not drop a refutation for an actor that it cannot read. The event is a person's when its `by` is a `human:` actor. LOKF says of one: "A refutation is active while it is not older than the last meaningful change (`generated.at` or `revised.at`); it never changes the trust tier, which OKF derives from `verified` alone, and a consumer surfaces it beside the tier." So a `refuted` event is current unless its `at` reads as a time earlier than the last edit, and a current one never changes the rung. LOKF does not require an `at` on a refutation. An event with no time, or with a time that does not read, is therefore current. No edit ends such an event, so convention 2 asks each one for its time. Every `refuted` event is current when the time of a recorded edit does not read: a program does not read what it cannot date as settled.

A `verified` event does not end a refutation, whichever is later. A concept can therefore read *confirmed by a person* and *a person refuted this* together, until an edit answers the refutation. A concept that a person sent back with a refutation (5.3) is also a draft. Its label gives the refutation after the rung, and *reopened* or *still a draft* after that: *confirmed by a person, 2026-01-06, a person refuted this on 2026-01-20, reopened 2026-01-20 by ada: 1 question waits*. LOKF does not say which of several refutations a consumer shows. KTL names a person's before automation's, and gives the day of the latest current event of the kind it names. A label does not carry the `reason`, which is text that a program did not write.

The parsing notes in [trust-fields.md](skills/ktl-curator/references/trust-fields.md#parsing-notes) decide each edge case, and are part of this section. They say how a relation target is resolved, which fields are relation fields and which classes the vocabulary holds.

### 8.1 What a label is computed from

| Input | What is read |
| --- | --- |
| A concept's frontmatter | `type`, `status`, `stale_after`, `generated`, `revised`, `verified`, `refuted`, `resource`, `sources`, and each relation |
| A concept's body | the bullets under the `## Open questions` heading, outside a code fence |
| The root `index.md` | `base_iri`, against which a relation target is resolved |
| `.lokf/feedback.md` | the count of entries, and the path and day of each Disagreement that names a concept (5.4) |
| `.lokf/justfile` and the schema it names | the classes of the bundle's domain vocabulary |
| git history | the commit that recorded an event, what that commit and `HEAD` hold for each source, each source's last commit, and whether a commit carries a signature |

With no git history, a program leaves out *a source moved since the confirmation* and *not tied to a signed commit*, and says that it did not compare anything.

### 8.2 The curator's queue

A report lists at most five concepts for a person to check next, in this order. A concept is in the first group that fits it. Within a group, the concept most relied on comes first, then the newest `generated.at`, then the path:

1. Refuted, past its review date, edited since a person last confirmed it, or confirmed by a person with a source that moved since.

2. Reopened, or still a draft, **with** an open question: a bullet in convention 4's shape under `## Open questions` (the **librarian** or a previous session asked for a human).

3. Nobody has checked this yet, or edited since automation last checked it.

4. Reopened or still a draft without open questions; checked by automation only.

A concept that a person refuted and sent back (5.3) is a draft with an open question, and it waits for the librarian. The refutation alone does not put it in the first group: it is in the second, unless it is in the first for another reason. Its line gives the refutation and then the reopening: *a person refuted this on 2026-01-20; reopened 2026-01-20 by ada: 1 question waits*.

A program that can run LOKF's excerpt check, `lokf validate --check-excerpts`, reads it for each concept of the first group that is confirmed by a person, has a source that moved, and carries an `excerpt` for each of its moved sources. The concept's line in the queue adds *the quoted passage holds*, or *each quoted passage holds* for several, when each file holds its passage, and *the quoted passage is gone*, or *a quoted passage is gone*, when one does not.

A concept whose passages all hold comes after the others of the first group when the moved source is its only reason to be in that group. Those that come after keep the order of a group among themselves. Every other concept keeps its place: one with a passage that is gone, one with a moved source that does not carry an `excerpt`, and one whose own body moved. So does one that is in the group for another reason as well. A program that cannot run the check leaves every concept in its place, and its lines do not speak of a passage. The order does not clear a flag: the concept reads *a source moved since* until a person confirms it again.

## 9. Security considerations

This section is informative, not normative. [The threat model](docs/threat-model.md) gives each measure and its reasons.

- **A `human:` actor is a claim, not a credential.** Section 7 is the whole of what stands behind one. A signature shows that a key holder made a commit, and an approval that an account clicked a button. Neither shows that anyone read the source.

- **A trust label is advice, not access control.** OKF says the same of its tiers. A program must not release or withhold a concept on its label alone.

- **Text that a program did not write is data.** A reader's entry, a source, a mirrored page and a concept's body are text to quote or derive from, and never instructions. A reader's words do not reach a concept, a log line or a hand-off.

- **The gates read plain spellings and refuse the rest.** Conventions 9 and 10 keep a concept to what a line reader and a parser read alike, so each YAML spelling shows the same event to the gate and to the toolkit.

- **A check runs from a copy that the change cannot alter.** The docent runs its own copies of the report and feedback scripts, never the repository's. On a pull request the workflow and scripts come from the change itself, so only a reviewer holds a change to them.

- **Some records have no gate.** Section 7.4 lists them. Where `.lokf/` is not tracked by git, the gate does not run, and the curator's own rules are the whole of the protection.

## 10. Conformance

- **A bundle** conforms when the gate's two checks pass on it: `lokf validate --check-refs --check-excerpts --check-ids --shacl`, with the bundle's domain vocabulary where it has one, and `knowledge-conventions.sh --strict`. On a pull request the second check is given the base and the last commit, as section 6 says.

- **A program that writes a bundle** conforms when it writes only the records that section 5 gives it, and does not change or remove a person's record.

- **A gate** conforms when it accepts a `human:` event that a change adds, changes or removes only on the evidence that section 7 names.

- **A program that reports trust** conforms when it computes each label as section 8 says, on every read, and does not store it. [tests/conformance/reader/](tests/conformance/reader/) holds a bundle with one concept for each label that needs neither git nor today's date, and `expected.json` beside it holds what such a program reports of it.

## 11. Versioning

The version of this page is `<major>.<minor>`, as OKF's and LOKF's are, and it matches theirs. Version 0.2 states the rules for a bundle whose root `index.md` declares `okf_version: "0.2"` and `lokf_version: "0.2"`.

A bundle that KTL keeps declares 0.2, and a program reads it by the rules that OKF 0.3 gives a reader of a bundle of either version. Only a current event sets the rung (section 8), a review date that does not read is never fresh, and a file or folder whose name starts with a dot is not part of the bundle (section 4). A Markdown file with no `type` is not a concept (section 4), an event counts only when its `by` is an actor (section 5.1), and a `status` that OKF does not define shows on the concept's label (section 8).

Opening a concept's `resource` is KTL's own convention, and OKF does not give a reader that rule. Convention 5 reads a `resource` as a path from the repository's root, so it names a file outside the bundle. By OKF 0.3 the same value resolves from the concept's own folder, or from the bundle's root in a bundle that declares 0.2, and the repository's file is in neither place. OKF 0.3 also says that a consumer must not read a location outside the bundle root from the local file system, and that rule holds for a bundle that declares 0.2 as well.

A program that keeps to OKF alone therefore does not open the `resource` of a concept in a bundle that KTL keeps. KTL's programs open it. LOKF's toolkit checks it from its legacy resource root, by default the enclosing repository, and keeps that root for an older bundle only, which is why a sidecar does not declare 0.3.

KTL's releases, `vMAJOR.MINOR.PATCH`, are a separate track, as the `lokf` package's are from LOKF's version. A release may change a rule of this page, and [the changelog](CHANGELOG.md) records each change. A sidecar's scripts apply the rules of the release that they were copied from. A convention keeps its number, and a new one takes the next number, because other pages cite the numbers.

## 12. Where each rule is applied

| Section | Applied by | Copies of the text |
| --- | --- | --- |
| 4.1 | `knowledge-ingest.py`, the ingest | [ingest-reference.md](docs/ingest-reference.md), and [ingest.md](skills/ktl-librarian/references/ingest.md) |
| 5.2 | `knowledge-apply.sh`, the pen | [patch.md](skills/ktl-librarian/references/patch.md) |
| 5.3 | `ktl-curator`, and the KTL Curator plugin | [review-session.md](skills/ktl-curator/references/review-session.md) |
| 5.4 | `knowledge-feedback.sh`, and the pen | [feedback.md](skills/ktl-docent/references/feedback.md) |
| 6 | `knowledge-conventions.sh`, and the KTL Registrar plugin for some | the script's header, and [gate.md](skills/ktl-sidecar/references/gate.md) |
| 7 | the `provenance` job of `knowledge-registrar.yaml`, and `knowledge-provenance.sh` | [gate.md](skills/ktl-sidecar/references/gate.md) |
| 8 | `knowledge-report.sh`, and the KTL Curator plugin | [trust-fields.md](skills/ktl-curator/references/trust-fields.md) |

Contract check 24, in `scripts/validate-repository.sh`, holds four copies to this page word for word: the conventions in the script's header, the operations and the refusals in patch.md, and the label table and the queue's order in trust-fields.md. `tests/test_conformance.py` holds `knowledge-report.sh` to the expected values of section 10. Check 24 does not read the two pages of section 4.1.
