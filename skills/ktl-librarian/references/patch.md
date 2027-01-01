# The patch file: how the librarian writes the bundle

The librarian never edits a file under `.lokf/knowledge/` by hand. It describes each change as an operation in `.lokf/patch.yaml`, checks the file with `bash .lokf/scripts/knowledge-apply.sh --dry-run`, and applies it with the same script. Add `--diff` to the dry run to see each change as a unified diff before it is written. The script, not the agent, writes the files. It stamps `generated` from the clock, keeps a concept's `description` equal to its bullet in the folder's `index.md` and in the root `index.md`, and files each log line under the day's heading in `log.md`. It moves a feedback entry an operation says it handled into the ledger of questions readers asked, and it writes nothing unless every operation passes.

It also runs `lokf validate` on every concept it would write, with `--dry-run` too, when `.lokf/.venv` holds the toolkit. In the same run the toolkit looks for each `sources[].excerpt` in its local file, so a quote the file does not hold is refused before it is written ([excerpts.md](excerpts.md)). When it cannot run that check, it says `schema not checked`. That happens when `.lokf/.venv` has no toolkit, when the toolkit fails before it validates anything, or when the justfile's `schema :=` line is not in the form `schema := "<file>"`.

In the scheduled run the wrapper applies the file after the agent has finished and refuses a run that changed anything else. The file is deleted once applied, and `.lokf/.gitignore` keeps it out of git. When `.lokf/scripts/knowledge-apply.sh` is missing, run ktl-sidecar's repair, which installs it, before you write anything.

## The file

`bash .lokf/scripts/knowledge-apply.sh --format` prints this block. A host learns the format from the script it has, whatever release of this skill it runs.

```yaml
by: process:ktl-librarian        # optional; the actor every stamp carries, always process:<id>
log: "**Changed**: each service concept now cites its source by repository path."   # optional; the line for every operation that gives none, written once
ops:
  - op: create                   # a concept that does not exist yet
    path: services/orders-api.md # lowercase, under a folder, .md; the id is base_iri plus this path
    frontmatter:                 # type, title and description are required; never generated, verified, status, stale_after
      type: Service
      title: Orders API
      description: REST API serving order data to the CLI and web UI.
      resource: services/orders/openapi.yaml
      sources:
        - resource: services/orders/openapi.yaml
          id: openapi.yaml       # the label of the footnote that cites this entry
          excerpt: "x-rate-limit: 600 requests per minute"   # the passage the footnoted claim rests on, copied from the file; refused when the file does not hold it
      dependsOn:
        - https://acme.example/knowledge/datasets/orders-db
    body: |
      # Overview

      The **Orders API** generates its endpoints from `services/orders/openapi.yaml`...
      It serves at most 600 requests a minute.[^openapi.yaml]

      [^openapi.yaml]: services/orders/openapi.yaml, the `x-rate-limit` line
    log: "**Added**: Orders API, from `services/orders/openapi.yaml`."   # optional on create
    from_feedback: "- **Miss** - Q: \"Which API serves orders?\" Answered from `services/orders/openapi.yaml`. Nothing relevant in index.md. - docent"   # the exact entry, which the script moves out of feedback.md; ten to a patch at most
    asked: "Which API serves orders?"   # the reader's question from that entry, for the ledger in .lokf/questions.md

  - op: patch                    # minimal edits to a body, and frontmatter keys to set
    path: datasets/orders-db.md
    edits:
      - replace: { target: "nightly at 02:00", content: "nightly at 03:00" }   # target occurs exactly once
      - insert_after: { target: "## Columns", content: "" }                     # new lines after the one line holding the target
      - append: { content: "## Retention\n\nRows older than 13 months are dropped." }   # before ## Open questions, if any
    set:
      description: The orders table, loaded nightly at 03:00 from the Orders API.
    unset: [documentation]       # optional; frontmatter keys to remove, never title, description or a key the script stamps
    log: "**Changed**: the load moved to 03:00; `etl/orders.yaml` says so since 2026-08-01."
    from_feedback: "- **Disagreement** - `datasets/orders-db.md` says 02:00; `etl/orders.yaml` now says 03:00. - docent"

  - op: rewrite                  # a whole new body; the lokf:related block and ## Open questions carry over
    path: playbooks/release.md
    body: |
      # Overview
      ...
    set:                         # optional; frontmatter keys to set, and `unset` to remove, as on patch
      description: How a release is cut and published by the release workflow.
    log: "the release page was rewritten around the new workflow"

  - op: retype                   # another class of the schema for the same concept; the id, the body and the index bullets stay
    path: services/orders-export.md
    type: Dataset
    unset: [endpoint]            # optional; the keys the new class does not take, and `set` for those it needs, as on patch
    log: "**Changed**: Orders export is a Dataset; `etl/export.yaml` writes a file and serves nothing."

  - op: question                 # one open question in the curator's shape; sets status: draft
    path: policies/retention.md
    text: "the policy names 13 months and the ETL config names 12; which is current?"

  - op: resolve                  # withdraws one open question this run's actor asked, once the source settles it
    path: policies/retention.md
    target: "which is current?"  # text found in exactly one of that actor's questions; a person's note is the curator's to clear
    log: "**Resolved**: the policy and the ETL config both name 13 months since a1b2c3d."

  - op: recheck                  # this run's own verified event, replacing its previous one where it stood
    path: glossary/order.md

  - op: repin                    # another revision on this run's own records, once a rebase, an amend or a squash has replaced the commit, or a first one where they have none; the source is the same, so no day and no text changes
    path: glossary/customer.md
    revision: "sha256:9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"   # the digest of the file as committed, or the full hash of a commit the history of HEAD holds

  - op: reindex                  # both index bullets re-derived from the frontmatter; the concept is not written
    path: policies/retention.md

  - op: delete                   # the file and its index bullets; refused when a person confirmed it, refuted it or left a note on it, or an index names it in a sentence; ten to a patch at most
    path: services/legacy-sync.md
    log: "**Removal**: Legacy Sync; `services/legacy-sync/` was deleted in a1b2c3d."

handoff:                         # optional; at most ten lines of 300 characters for the reviewer, in your own words and never a reader's; written nowhere in the bundle
  - "datasets/orders-db.md and playbooks/release.md came back for the same misread date; the skill's rule on dates needs a look."
  - "https://acme.example/spec did not answer, so references/acme-spec.md was not rechecked."
```

The values are fictional, as in the skill page's example; build ids from the bundle's real `base_iri`.

Each operation takes `op`, `path` and the keys below, and the script refuses any other key by name:

- `create`: `frontmatter`, `body`, `revision`, `log`, `from_feedback`, `asked`
- `patch`: `edits`, `set`, `unset`, `revision`, `log`, `from_feedback`, `asked`
- `rewrite`: `body`, `set`, `unset`, `revision`, `log`, `from_feedback`, `asked`
- `retype`: `type`, `set`, `unset`, `revision`, `log`, `from_feedback`, `asked`
- `question`: `text`, `log`, `from_feedback`, `asked`
- `resolve`: `target`, `log`, `from_feedback`, `asked`
- `delete`: `log`, `from_feedback`, `asked`
- `repin`: `revision`
- `recheck` and `reindex`: no other key

## What the script does for you

- **Provenance.** `create`, `patch`, `rewrite` and `retype` stamp `generated: { by, at }` with this run's actor and the clock. Pass `revision` on one of those four to record it where the toolkit accepts the key: `"<full commit hash>"`, or `"sha256:<digest>"` for a file this branch changed ([golden-rules.md](golden-rules.md)).
- **A pin that history lost.** A rebase, an amend or a squash replaces a commit, and a `revision` that named it names nothing, which the gate refuses. `repin` writes another `revision` on this run's own records, the `generated` record and its `verified` event, and changes nothing else. It also writes a first `revision` where those records have none, such as one a refresh left out. The day stays, and a concept a person confirmed still reads as confirmed. It never touches a person's event. The script holds the new pin to what the gate asks: a commit is in the history of `HEAD` and holds the `resource`, and a digest is that of the file as `HEAD` holds it. Where the clone still holds the old commit, the file there must equal the file at the new pin. Where it does not, the script says it compared nothing, and the claim that the source is the same is yours.
- **Keys and the type.** `unset` removes frontmatter keys on a `patch`, a `rewrite` or a `retype`. `retype` gives the concept another class of the schema and keeps its `id`, its body and its index bullets. The toolkit's check says whether the new class takes the keys the concept holds: `unset` those it does not, and `set` those it needs.
- **Status.** `create` sets `status: draft`; `question` sets it too. Nothing else touches `status`.
- **The index.** `create` adds the concept's bullet, its title linked to its file and followed by its description, to the folder's `index.md` and to the root `index.md`. `set` of `title` or `description`, on a `patch` or a `rewrite`, rewrites both, and `delete` removes both. With a folder's last concept go its section in the root, its `index.md` and the folder itself, unless another index links the folder. `reindex` re-derives both from the frontmatter as it stands, for a bullet that drifted or a concept the script may not patch, and touches neither the concept nor the log.

  In the root, a bullet goes under the heading named after its folder, at any level, or else in a section below the title that links the folder's `index.md`. A new folder gets a new section, at the level the root's other sections use. A concept's bullet is a line that holds its link alone, optionally followed by its description, and the script rewrites every such line. An index that lists the concept another way, among other links on one line or in a sentence, keeps that line: `create`, `set` and `reindex` leave it alone, and `delete` takes the link out of a comma-separated list of links. A link inside another concept's bullet does not count as a listing.
- **The log.** Every operation but `recheck`, `repin` and `reindex` gives one bullet under today's `## YYYY-MM-DD` heading, newest day first, reusing the heading a run earlier today made. A `log` line that does not start with `**` gets the label `**Changed**` (or `**Rewrite**`, or `**Resolved**`). A `from_feedback` operation's bullet is labelled `**From reader feedback**`. When many operations make the same change, give the patch one `log` line at the top and leave theirs out. Each operation that does not give a line of its own takes the patch's, and the script writes a line once however many operations give it. A bare web address in a log line or in a `question` becomes an autolink, `<https://...>`, as Markdown linters ask; one in a code span or a link stays as written. Say there what changed and why, in your own words, and never copy the reader's.
- **Feedback and the ledger.** `from_feedback` is the exact one-line entry as `.lokf/feedback.md` holds it. The script removes it there, and a day left with no entry loses its heading. It then adds one line to `.lokf/questions.md`: the day, the entry's kind and the concept the operation names, with the reader's question from `asked` where the entry held one. That file only grows, and programs read it: `knowledge-report.sh` counts the concepts readers keep asking about, and scores whether the index leads to them.
- **Open questions.** `question` adds one in the curator's shape. `resolve` withdraws one this run's actor asked, once the source settles it, and the heading goes with its last question. Neither stamps `generated`, since an open question is not part of what the concept claims. `resolve` leaves `status` as it finds it, because confirming the concept is the curator's.
- **Carry-overs.** `rewrite` keeps the `<!-- lokf:related -->` block and the `## Open questions` section from the old body when the new body lacks them. An edit may not target text inside either. So leave `## Open questions` out of a `rewrite` body: a body that brings its own replaces the section, and the script refuses that when a person's note would go with it.
- **Blank lines.** `insert_after` keeps one blank line at most before its content, however many the content opens with. The content goes in otherwise as written, so a paragraph that continues a list item needs the item's indent.
- **Confirmed concepts it edits.** After an apply, or a dry run, the script names each concept a person confirmed that the patch edits. Each reads as *edited since a person last confirmed it* until the curator looks again, so name them in the hand-off.
- **Refutations it ends.** After an apply, or a dry run, the script names each concept whose refutation the patch ends, with who refuted it and the day. Any edit ends a refutation, so check that yours answers its `reason`.
- **A long body.** After an apply, or a dry run, the script names each concept whose body a `create`, a `patch` or a `rewrite` leaves over 32768 bytes, with its size. It does not refuse the operation. The work list then names the concept, and [golden-rules.md](golden-rules.md#the-size-of-a-body) says how to split it.
- **Lines for the reviewer.** `handoff` carries what a reviewer should know that is not a change to the bundle: the same send-back twice, a source that did not answer, entries left for the next run. The script prints the lines and writes none of them to the bundle. Each becomes one line of printable text, with any backtick turned into `'`. In a scheduled run the wrapper passes them to the pull request, which shows them as the librarian's own words in a code block. Write them yourself, and never quote a reader.

## What it refuses

Any one of these refuses the whole file:

- a line anywhere in the file that would read as a person's event (`by: human:...`) or a person's note (`- <date>, human:...`); prose may mention the actor prefix, but only ktl-curator writes one, in a live session;
- a patch after which any concept it writes would hold a person's record other than the one the file held, however the operations spelt it. The record is each mapping whose `by` names a person, under any key and with every key it holds, so an exclusion a person decided keeps its `resource` and `reason`. It is also each person's note, with the indented lines under it and in the order the file held. The script reads a note as a `-`, `*`, `+` or numbered item, also behind a quote mark or a task box, or with an escaped colon;
- a patch after which the report would no longer list a note a person left, as a second `## Open questions` heading or a code fence left open above it does;
- `by` that is not `process:<id>`, with an id of letters, digits, `.`, `_` and `-`, or that starts with `process:ktl-curator`, the actor that stands for a person in a curator's session;
- a path that is not lowercase a-z, 0-9 and hyphens under a folder, or that is `index.md` or `log.md`, or that a link leads out of the bundle;
- a key given twice in one mapping, in the patch file or in a concept's frontmatter, since YAML would keep the last and say nothing;
- a key the operation does not take, such as `edits` on a `rewrite` or `log` on a `recheck`;
- `create` on a path that exists, or any other operation on one that does not, a `delete` of a concept the same patch creates among them;
- `recheck` of a concept that the same patch creates, patches, rewrites or retypes: a check counts when a later run makes it;
- `create` or `set` carrying `generated`, `verified`, `revised`, `refuted`, `status`, `stale_after`, `timestamp`, `by`, `at` or `revision`, in any letter case; `set` carrying `id` or `type`, since `retype` changes a type; an `id` that is not `base_iri` plus the path. One spelling in other letters passes: a slot that the domain vocabulary declares in exactly those letters on the concept's class, as a published schema's `Status` is, with a value that names no person;
- `patch`, `rewrite`, `retype`, `set` or `delete` on a concept whose `generated.by` starts with `human:` (a person wrote that text; add a `question` instead);
- `delete` on a concept with a `human:` event under `verified` or `refuted`, or with a person's note or a curator's send-back under `## Open questions` (add a `question` saying the source is gone; the curator retires it);
- `question` or `delete` on a concept a person retired, one with `status: deprecated`: a question would set it back to a draft, and a retired concept stays for links and history;
- `set` or `unset` carrying `isReplacedBy`, `superseded_by` or `relations`, in any letter case, on a concept a person retired: its successor is that person's word;
- `unset` of `title` or `description`, of a key `set` may not carry, of a key the concept does not hold, or of a key that `set` names too;
- `retype` to the type the concept has;
- `repin` with a `revision` that is neither a full commit hash nor `sha256:` and a digest of 64 characters, or the one the records hold; on a concept whose `resource` is no file or folder of the repository; where this run's actor has no record; outside git or in a shallow clone; with a commit that the history of `HEAD` does not hold or that does not hold the `resource`; with a digest that is not that of the file as `HEAD` holds it; or where the file differs between the old pin and the new, since a source that changed is a `patch` or a `rewrite`;
- a `log` line that starts with `**Curation**` or `**Deprecation**`, the two lines ktl-curator writes for a person;
- `delete` on a concept that an `index.md` links in a sentence, or anywhere but in its own bullet or a comma-separated list of links (a person takes that link out, and the delete can then run);
- more than ten `delete` operations in one patch: a run that read its sources wrongly finds most of them gone, so delete the ten you are surest of and say in the hand-off how many remain;
- a relation the patch adds that does not name a concept of the bundle, or a `delete` that leaves another concept's relation pointing at the deleted one (drop or repoint it in the same patch). An IRI outside the bundle, and a relation that was already broken, are left alone. So is a domain vocabulary's own slot, which only `--check-refs` can read;
- a `replace` target that occurs zero or several times, or an `insert_after` target on zero or several lines, in the text outside the `lokf:related` block and `## Open questions`, which are never edited;
- a `resolve` target found in none of the open questions or in several, or found in one another actor asked: a person's note is the curator's to clear, on that person's word;
- a `patch`, `rewrite`, `delete` or `resolve` with no `log` line, its own or the patch's (`retype` writes one of its own when given none); a `title` with square brackets;
- a `sources` entry whose `excerpt` is empty, is longer than 500 characters, or is not in its local file;
- a `sources` entry the patch adds or changes whose `id` another entry of the same concept gives another resource or another excerpt, since the id is one source node in its concept: name the entry's id after its passage. A clash the patch did not make is the gate's (conventions rule 16);
- a `from_feedback` line the feedback file does not hold, one that two operations name, or more than ten of them in one file; `asked` on an operation with no `from_feedback`, or with no printable text;
- a `handoff` that is not a list, or holds more than ten lines, or a line that is empty or longer than 300 characters once the characters that no reader sees are gone. Those are the controls, the format characters, such as a zero-width space, a bidirectional mark or a tag character, and the other characters Unicode calls default ignorable, such as a variation selector. The script takes them out of a reader's question too.

## Exit codes

- `0`: applied, or with `--dry-run` would apply, or `--format` printed the block above. The patch file is removed after an apply unless `--keep` is passed.
- `1`: findings, one per line, and nothing written. Fix the file and run again.
- `2`: no bundle, no patch file, a file that is not YAML, a `--handoff` file that cannot be written, or no runner: no `.lokf/.venv`, no `uv`, and no `python3` of 3.11 or later with `pyyaml`. Also a run without `--dry-run` in the agent's step of a scheduled run, where the wrapper sets `KNOWLEDGE_PEN_DRY_RUN_ONLY`: the pen writes nothing and leaves the patch file for the wrapper. The sidecar's prerequisites page says who installs `uv`.

In a live session, then run `just lokf-validate`, `just lokf-check-refs` and `bash scripts/knowledge-conventions.sh knowledge` as section 2 says. In a scheduled run the workflow runs them after the wrapper applies the file.

The script writes a touched concept's frontmatter back with double quotes where a value needs quoting and keeps the blank line after the closing `---` as it found it. It uses single quotes for a value that holds a double quote or a character above U+FFFF, such as an emoji, which double quotes would hold as an escape. An operation that does not change a frontmatter key, such as `resolve`, writes the block back as the file held it, comments and folded lines too. A value YAML would read as a number, a boolean or a time goes back as the text the file held: `1.10` stays `1.10`, and an unquoted time on a person's event stays as that person's commit wrote it. The script keeps the conventions it knows, and checks the schema of what it writes when `.lokf/.venv` holds the toolkit. The relation targets are the toolkit's to check.

## A fault in the host's own text

A feedback entry that starts `Host text:` names a fault in one of the host's own files, such as a guide that names a script the repository does not hold. Never edit that file. Open it and find the fault yourself; when it is not there, write nothing for the entry and say so in the hand-off. Otherwise add a `question` to the concept that cites the file, naming the file and the fault in your own words, never the entry's, and the curator takes it to a person who can fix the file. Where no concept cites the file, derive one as for a Miss and add the question there. Change a claim only where another source settles the fact.

An entry that starts `Host text: rule broken` names code that departs from a rule which a file of the host states, such as a policy or a recorded decision. The rule stands until a person changes it, and code does not settle it. Open both files yourself. Where the code does depart from the rule, leave the concept that states the rule as it is, whatever the code now does, and add the `question` there. Name the file that states the rule and the code's path, and a person decides which of the two changes.
