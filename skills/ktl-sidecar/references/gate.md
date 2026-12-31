# The gate: what `knowledge-registrar.yaml` checks, and how a confirmation passes it

`knowledge-registrar.yaml` is the registrar. It keeps the bundle's records well-formed and provenanced, and never judges whether their content is true; that is the curator's job. It does not run agent code, and none of its jobs can write to the repository. Step 5 lays it down together with the two scripts it runs, `knowledge-conventions.sh` (with its Python half) and `knowledge-provenance.sh`. [automation.md](automation.md) covers the other Step 5 files. Everything here applies only to a **git-tracked** `.lokf/` on **GitHub**, except the forge-free gate at the end.

Its three jobs, in the order a pull request meets them:

| Job | Runs when | Checks |
| --- | --- | --- |
| `validate` | every pull request touching `.lokf/**`, weekly, on demand | the schema, every relation target, the eighteen conventions below, and the run records |
| `provenance` | pull requests only | that each `human:` confirmation or refutation added, changed or removed is backed by that person's approval or signature |
| `attestation` | only when `provenance` finds an unbacked confirmation, and only once enabled | that a listed reviewer clicked Approve |

## The `validate` job

It runs on every pull request touching `.lokf/**` (or the workflow itself), weekly on Mondays at 06:17 UTC, and on demand. It holds `contents: read` only, and a newer run on the same ref cancels the older one. Keep it green: the bar is that the projected graph describes the repository as it is today.

It runs two checks on the bundle, and a third on the run records:

1. `just lokf-check-refs`, which runs `lokf validate --check-refs --check-excerpts --check-ids --shacl`: the schema check, every typed relation must point at a concept in the bundle, every `sources[].excerpt` must be found in its local file, one file declares each concept's IRI, and the projected graph must keep LOKF's SHACL shapes. The shapes see what the other checks cannot, such as a relation whose target is a `Person` and not a concept, or a concept that gives one source node two excerpts. The recipe passes `--shacl` where `uv.lock` holds lokf's `shacl` extra, which the sidecar's `pyproject.toml` names, so a broken install fails the step rather than skipping the shapes. Without the extra, the recipe prints that the shapes were not checked. When the justfile's `schema` line names a domain vocabulary, the recipe checks against it too, and the shapes come from it.
2. `bash scripts/knowledge-conventions.sh knowledge --strict`: the eighteen conventions below, which the toolkit cannot see. `--strict` fails the step when the script could not check a rule, so a runner without `uv` never passes. On a pull request it adds `--since` with the pull request's base, which conventions 6, 14 and 17 read, and `--head` with its last commit. The job checks out a merge of the pull request into its base, so `--head` keeps conventions 6 and 14 to the pull request's own commits.
3. `uv run --locked python scripts/knowledge-runs.py check`, where `.lokf/runs/` holds run records: each is valid against `.lokf/schema/run-record.yaml` and named by its end date and id ([automation.md](automation.md#the-run-record)).

It checks out the full history, because conventions 6, 11, 13, 14 and 17 read the bundle's commits. It installs the toolkit with `uv sync --locked`: what `.lokf/uv.lock` names, each file checked against its recorded hash. A lock that is missing or behind `.lokf/pyproject.toml` fails the job, so the gate never runs a toolkit nobody reviewed.

### The eighteen conventions

`lokf validate` reads a concept body as an opaque string and never opens `log.md`. `knowledge-conventions.sh` checks the bundle against eighteen conventions the toolkit never sees. ktl-librarian's audit runs the same script before handing off.

1. `log.md` has one bare `## YYYY-MM-DD` heading per day, newest first (OKF §9, and how the KTL Curator plugin finds today).
2. Every `at:` is quoted, and is a UTC time to the second, such as `"2026-09-08T14:00:00Z"`. Times in that one shape compare as strings, which is how the KTL Curator plugin and a person reading by hand compare them. The scripts read every shape OKF 0.3 allows, but a reader that compares strings puts an offset, a lower-case letter or a fraction out of order, and a person's event read out of order can seem to confirm a later edit.
3. `verified` is a list, carrying at most one `process:ktl-librarian` event.
4. Each `## Open questions` bullet has the `- YYYY-MM-DD, <actor>: ...` shape the curator quotes.
5. Every `resource:` that is not a URL names a file or directory that still exists relative to the repository root, so a vanished source fails the gate rather than waiting for the librarian's next refresh. URLs are never fetched.
6. Every commit-shaped `revision` on an event names a commit that holds the concept's local `resource`, in the history of the checkout. A commit that only another branch holds fails in every clone, not only in a fresh one. With `--since`, the `revision` does not name a commit made after the base. A squash merge or a rebase replaces the commits of a pull request, so a pin on one would name nothing once it is merged, and each later pull request would fail on it. For a file the pull request changed, the event pins the content as a `sha256:` digest, which the report script compares with the file. A digest, an ETag and a version label are not checked here. An all-hex value, such as a git blob id or the label `20261206`, fails, and the message says what it names. A shallow clone is reported, not passed.
7. One file per `id`. A sync client's conflict copy carries its original's `id`, validates, and silently merges into it in the graph.
8. Every path is lowercase. Two paths differing only by case collide on Windows, macOS and SharePoint, and a space, a parenthesis or an upper-case host name is how sync clients name a conflict copy.
9. Every concept is a file of its own, not a symbolic link, with a closed frontmatter block, no byte order mark or blank line in front of it, no space or tab after a `---` delimiter and no other `---` inside it. The toolkit reads a link as the file it points at. LOKF section 5 reads a block after a byte order mark or blank lines and ends it at a `---` with spaces after it, so it would read what the gates do not.
10. The fields the provenance gates read line by line are `id`, `verified`, `generated`, `refuted`, and `by`, `at` and `revision` on an event. They are spelt with no quoted or explicit key, space before the colon, escape or block scalar, and none is given twice in one mapping. A value does not span lines or sit below its key, and a comment does not sit beside one or inside a flow form. The whole block has no tag, anchor, alias or merge key, on any field, because a line reader resolves none of them and an alias can stand in for an event or a source wherever it sits. The block is not indented whole or one flow mapping, and its only line break is the line feed. Each of those is valid YAML that `lokf validate` accepts and a line reader cannot follow, so both gates refuse a change to one. A line reader takes a comment for part of the value, so the report script cannot read that time and the concept never reads as edited since. The report script and conventions 5 and 6 read `resource` line by line too, so it keeps the same spellings, though a comment may stand beside it. `sources` and `exclusions` have no flow form, because a line reader does not see a `resource:` inside one: a source that is gone would not fail a rule, would never move, and would not count for a file. `refuted` does not have one either: a `reason` is free text, and a comma or a quote in it can read as the end of the value.

    The report script reads `revised` as it reads `generated`, and reads `status`, `stale_after` and the other fields of a label line by line, so every key at the top of the block keeps that spelling. The value of `status`, `stale_after` and `type` there is one value on its key's line, not a list or a mapping, and a comment may follow it. A line inside a value does not start in the first column with a name and a colon, and does not read `resource:` at any depth. A parser reads such a line in a quoted value as text and a line reader as a key, so a `generated:` there would re-date the concept's last edit.

    The block does not hold a tab. A parser reads one inside a quoted value as part of the value, and the line readers cut their rows at tabs. A tab in an `id` would move the actor out of the cell the provenance gate checks.

    A value inside `verified`, `generated`, `revised` or `refuted` does not span lines. The report script reads each line there as a key or an item of an event, and a line inside a quoted value can read `at:` or `by:`. So the `reason` of a `refuted` event stays on one line. Each of the four holds events and not a plain value: a parser reads `by:human:ada`, with no space after the colon, as one word, and the report script would cut it at the colon. `generated` and `revised` are one mapping each, as lokf reads them.

11. No `at:` is later than the commit that first recorded it, or, before it is committed, than now. An event written as a flow mapping is read too. A time written ahead of the clock, such as local time labelled `Z` or a round placeholder, sorts after the edits and confirmations that really followed it. So a concept reads as edited since it was confirmed when it was not. A rename or a shallow clone can only make that commit look later, so the rule can miss a bad time but never flags a good one. Outside git it is skipped.
12. An index bullet that names a concept carries that concept's title and description. That holds in the folder's `index.md` and in the root's. ktl-docent chooses what to open from the bullets alone, so one left behind by an edit hides the concept it names. `knowledge-apply.sh` keeps the three equal for every concept it writes, and its `reindex` operation repairs one any other hand left behind. A concept that no index lists is not a finding.
13. A concept labelled confirmed by a person still says what that person confirmed. The label holds while `generated.at` is no later than the confirmation, so an edit that leaves `generated` alone would keep it. After the commit that recorded the latest confirmation, a change to the body or to a frontmatter field must move `generated.at` past that confirmation, and the label then reads *edited since*. A move of the bundle's `base_iri` is no edit: an id or relation target that moved with it still says the same.

    The open questions, KTL Registrar's `lokf:related` block, and the fields that record who checked what and when (`generated`, `verified`, `refuted`, `status`, `stale_after`, `timestamp`, `usage_window` and each source's `usage_count`) are not part of what a person confirms. `knowledge-apply.sh` restamps every change it writes. A change by any other hand moves `generated.at` itself, or the person confirms the concept again. Parsed values are compared, so a value written back with other quotes is not a change. The newest commit that put the confirmation into the frontmatter is the one compared with, so the rule can miss an edit but never flags a concept the person saw. A commit that only repeats the confirmation's time, in a comment or in the body, is not that commit. A renamed concept is followed, by its `id`, to the path it was confirmed under. Outside git it is skipped.
14. A commit that records a person's confirmation changes the verdict, not what the concept says. Rule 13 compares with the commit that recorded the confirmation, so an edit made in that same commit would read as confirmed. With `--since`, each commit after the base, up to `--head`, is read against every parent, as the `provenance` job reads one. A commit that adds a `human:` event that no parent holds may change the concept's claims only when `generated.by` names the same person. That is how *Correct now* records an edit the person made. A merge that brings in a confirmation made elsewhere adds nothing new. A renamed concept is read against the file it was, found by its `id`, so a rename alone claims nothing. The `validate` job passes the pull request's base and its last commit. Without `--since` the rule is skipped, because a squash merge on the default branch folds an edit and a later confirmation into one commit.
15. Every concept names where it came from: a top-level `resource`, or a `sources` list with at least one entry. The librarian's refresh follows those fields back to the origin, and the coverage count credits a file to a concept through them, so a concept with neither can be neither re-verified nor counted.
16. A footnote joins a claim to a source. In a concept body, outside a code fence or a code span:

    - each `[^label]` reference and each `[^label]: text` definition line uses the `id` of one of that concept's `sources` entries;
    - each `sources[].id` is cited at least once, and each cited label has a definition line;
    - the definition holds that entry's `resource` verbatim, so a reader sees the source beside the claim.

    An `id` uses lowercase a-z, 0-9, `.`, `_` and `-`, the characters rule 8 allows in a path. Within a concept one `id` names one `resource` and at most one `excerpt`: lokf names the source's node `<concept IRI>#<id>`. Two entries of a concept that use one id for two resources merge them into one RDF node, and two excerpts on one node fail LOKF's SHACL shapes, which allow it one (section 9). Two concepts may use the same id for different sources. OKF v0.2 section 5.1 says that a footnote whose label equals `id` attributes the claim to that entry. A concept with no footnotes and no ids is not a finding.
17. A logged write has a file behind it. Each `**Added**` and `**Deprecation**` bullet in `log.md` names a concept the bundle holds. A bullet that holds a Markdown link names the concept its first link resolves to, against the bundle root with a leading `../` or `./` stripped, as `knowledge-report.sh` reads a `**Deprecation**` line. Any other bullet starts, after its bold label and colon, with the `title` of a concept, followed by the end of the line, a comma, a full stop, a colon, a semicolon or a space, as the pen writes an `**Added**` line. With `--since`, the rule reads the bullets added to `log.md` since the base; without it, the bullets under the newest day heading, where the latest run's claims sit. A `**Removal**` bullet under the same or a newer day heading that names the same path or title excuses a bullet whose concept is gone.
18. Each `exclusions` entry gives a `reason` that is not blank, and a material is not both a source and an exclusion of one concept. Paths are compared as `lokf validate` compares them, so `./docs/a.md`, `docs/a.md` and `docs/a.md/` name one material. The toolkit only warns of a material listed both ways; the gate fails it.

Each of the first five, and the eleventh, has been broken by an agent that had it in prose, which is why it is a script. The twelfth was three copies kept equal by attention alone. The thirteenth relied on the pen alone to restamp, so an edit by any other hand left the trust label behind. The fourteenth holds the curator's hand to the verdict, which only prose held before. The fifteenth, sixteenth and seventeenth tie a concept to its sources, a claim to its footnote and a log line to a file, which prose alone had asked for. The eighteenth keeps an exclusion something a reviewer can check. The rest are there so that a pin, a duplicate, a file the script could not read or an event the gate could not fails loudly instead of passing unread.

Rules 2, 3, 8, 10 and 18 are house rules, stricter than the format, which permits an unquoted datetime, a bare `verified` mapping, any file name, any YAML, a blank reason and a material listed both ways. The gate asks more so that a datetime reaches every consumer as one string in one shape, and an event is always appended to a list. It also asks that a name never collides on a case-insensitive host, that an event reads the same to a line reader as to a parser, and that an exclusion always says why and never contradicts a source. Every reader here still accepts a bare mapping, as OKF requires, so that half of rule 3 is style, not safety.

The script is two files. Rules 2, 3, 4, 7, 9, 10, 12, 13 and 18 are questions about a document's YAML, which a real parser decides where grep and awk only approximate. Rules 15, 16 and 17 join that YAML to a body and to `log.md`. `knowledge-conventions.sh` runs `knowledge-conventions.py` beside it for both groups, through `uv run`, which reads the script's own dependency header and needs nothing preinstalled. That header names one PyYAML release.

Rules 13, 14 and 17 read git too, from the Python half. Rules 1, 5, 6, 8 and 11 are git and filesystem facts and stay in the shell script, which runs with bash, grep and awk alone; without `uv` it still runs and says which rules it skipped, and exits 2 under `--strict`. Both read every file with carriage returns and a leading byte order mark stripped, so a Windows checkout gives the verdict CI gives.

### After a rebase, an amend or a squash

A history rewrite replaces commits, and a `revision` that named one of them names nothing: convention 6 refuses each. Run `bash .lokf/scripts/knowledge-conventions.sh` again after every rewrite and before the hand-off. The preflight's `revisions` line counts the values.

- **An agent's own record.** ktl-librarian reads the `resource` again and, where it is the same, applies the pen's `repin` with the value its golden rules give: the full hash of a commit the base branch holds, or a `sha256:` digest for a file the branch changed. `repin` changes the `revision` alone, so the day stays and a concept a person confirmed still reads as confirmed. Where the source changed, the repair is a `patch` or a `rewrite`.
- **A person's event.** It is that person's to change. Name the concept, the event and the lost commit in the hand-off, for ktl-curator.

## The `provenance` job

It runs on pull requests only, and enforces the other half of the registrar's remit: that the paperwork is *provenanced*, not merely well-formed.

A `human:<id>` verification claims that a named person checked a concept against its source. Nothing in the format proves one. Any writer that can edit the file can type the string, and `lokf validate` sees a perfectly valid event.

So the job collects the actor of every `human:` event the pull request adds, changes or removes under `.lokf/knowledge/`. An event is a `verified` entry, a `refuted` entry, or the `generated` record the curator's Correct writes. The job reads each one whole from the frontmatter, a `refuted` entry with its `reason`, and keys it by the concept's `id` and its place. A concept that keeps its path matches itself alone, and a concept that is new on one side and gone on the other matches by `id`. So:

- a re-dated event counts;
- an event moved or copied into another concept counts, as one removed and one added;
- a renamed concept does not;
- an id quoted in an `## Open questions` note or a body code fence is not an event.

A removal is a claim too, because a person's record is never removed without that person. A `verified` or `refuted` event that the base holds and the head does not needs its actor's backing, whether the event was struck out or its concept deleted. A person's `generated` record may give way to another person's, which is what the curator's Correct writes and which the second person backs as an addition. It may give way to nothing else without the first person. With that person's backing, it may give way to `process:ktl-curator`, which ktl-curator writes when that person sends a concept back and releases the text they wrote to the librarian.

For each actor it then requires evidence from the forge, one of:

- an approving review from that account, which still stands; or
- a signature of *theirs* on each commit that introduced or removed the event, whoever opened the pull request. GitHub will not let authors approve their own pull request, so the signature is the route for them.

An approval stands until the account requests changes or the approval is dismissed, and only while each changed concept that carries the person's name is byte for byte what the approved commit held. A confirmation pushed after the approval needs a new one; a merge of the base branch that leaves those concepts alone does not.

Signature status comes from GitHub's API rather than `git log %G?`. A runner has neither a GPG keyring nor an allowed-signers file, so locally every signature reads as unverifiable however good it is. GitHub checks a signature against the committer's keys, so the job reads the signer from the committer: the author is a name anyone may type. On a commit made in GitHub's web editor, which GitHub signs, it reads the author, the signed-in person. Each event the pull request adds or removes must be one that such a commit adds or removes.

The job stops, and backs nothing, when git or GitHub does not answer one of its reads.

The job needs `pull-requests: read` and `contents: read`, and `fetch-depth: 0` because it diffs against the merge base. Where the repository carries curator keys under `.lokf/curators/`, it also runs the forge-free gate below as a second opinion.

This is what makes ktl-curator's confirmations mean anything to a later reader. Without it, "confirmed by a person" is only as good as whatever wrote the file. The cost is intended: a curation pull request now needs its curator's approval or signature before it can merge.

### When the confirming person opens the pull request: sign the commits

Set up signing once, reusing the SSH key you already push with:

```sh
git config --global gpg.format ssh
git config --global user.signingkey ~/.ssh/id_ed25519.pub
git config --global commit.gpgsign true
```

Then add that same key again at `github.com/settings/keys`, this time as a **signing** key. GitHub keeps authentication and signing keys in separate lists, and the gate reads GitHub's verdict, so a key registered only for auth leaves every commit Unverified however correct the local setup is. Skipping this step is the usual reason the gate still fails after someone has started signing. The commit's email must also be a verified email on that account. Commits made through GitHub's web editor are signed by GitHub automatically. The skills' home repository covers GPG as the alternative, key renewal and what to do when signing fails: [signing your commits](https://github.com/noelmcloughlin/knowledge-trust-ladder/blob/main/docs/signing-commits.md).

A signature is the better route anyway. It is cryptographic and still checkable years later, where a review approval is a mutable record, and one that a later push to the concept ends.

**The skills show these lines and never run them.** `--global` changes how you commit in every unrelated repository, and a wrong `user.signingkey` makes `git commit` fail everywhere until you find it. The half a skill could do is also the half that does not help: the step the gate reads is the key registered with GitHub. **A committed `.gitconfig` cannot do it either.** Git reads `/etc/gitconfig`, `~/.gitconfig` and `.git/config`, never a file in the working tree, since a config file arriving with a clone could otherwise run commands on checkout. A tracked `.gitconfig` is inert.

### If you cannot sign: the `attestation` job

The third job is an opt-in escape hatch for a repository that cannot sign and has nobody else to approve. Enabling it takes two steps, and the first is the one that does the work:

1. **Settings -> Environments -> New environment.** Name it (`knowledge-curation`, say; this is a GitHub setting, not a file, and unrelated to the curation policy concept of the same name), tick **Required reviewers**, add the people allowed to attest, and save.
2. **Settings -> Secrets and variables -> Actions -> Variables**: set `KNOWLEDGE_CURATION_ENVIRONMENT` to that environment's name.

Do not do the second without the first. An environment with no required reviewers approves itself the instant it is reached, so setting the variable while skipping the reviewers silently disables the gate. With the variable unset (the default), the `attestation` job never runs and `provenance` simply fails on an unbacked confirmation.

It is **not** a setting that turns the check off. A permanent "provenance: off" switch gets set for one urgent afternoon and never reset, and from then on the bundle asserts confirmations nothing supports while the health line still promises otherwise. Instead the job asks for a fresh human action on each pull request that needs one: the run pauses, GitHub emails the environment's reviewers, and a person clicks Approve in a browser. An environment reviewer **may** be the person who opened the pull request, since environments have no self-approval ban; that is what makes it usable for a solo maintainer. Each click is recorded in the deployment log.

Say plainly to whoever clicks what the attestation means. It records that a person with repository access vouched for the confirmation out of band. It is not evidence that anyone opened the concept's source. That is why signing is the recommended path and this is the fallback.

### Marking the required checks

Mark `validate` and `provenance` as required in branch protection, and `attestation` too if you enable it. A repository whose release job pushes to the default branch with `GITHUB_TOKEN`, as the KTL repositories' do, cannot: the rule would refuse that push too, and a ruleset cannot exempt the job's token. There, a person reads the checks before each merge. When a confirmation is backed, `attestation` is skipped rather than run. If your branch protection treats a skipped required check as blocking, that errs toward a stuck pull request rather than a silent bypass.

Add one line to the repository's pull request template for whoever approves a curation pull request: *I opened the sources named by every confirmation I am approving.* An approval then records a task done, not only a click. The gate can prove who approved, never what they read.

One wrinkle follows. On the librarian's own pull request this workflow waits for a person, because GitHub holds the `pull_request` runs of a pull request opened with the default `GITHUB_TOKEN` until someone with write access approves them. Its `apply` and `publish` jobs run their own checks before opening it, the unattended form of the forge-free gate below among them. But a required `validate` or `provenance` sits at "Expected" until a person selects *Approve workflows to run* on the pull request. ktl-librarian's [scheduled-task.md](../../ktl-librarian/references/scheduled-task.md) has the detail.

## The forge-free gate: `knowledge-provenance.sh`

The `provenance` job needs GitHub. Where it cannot run (another forge, or none), and as a second opinion where it does, `knowledge-provenance.sh` does the signature half of its work with plain git, and gpg or ssh-keygen, on any CI or by hand. Step 5 lays it down at `.lokf/scripts/knowledge-provenance.sh`.

- **Who may confirm.** The repository carries one public key per curator id under `.lokf/curators/`: `<id>.asc` for GPG (`gpg --armor --export <key>`, subkeys included) or `<id>.pub` for SSH (the `ssh-keygen` public key file, one key per line). That directory is the machine-readable list of who may confirm: a key not there is not a curator, whatever the forge says. The id is the forge login the curator skill records, so the two gates name the same person.
- **What is checked.** For every commit in a range that adds, changes or removes a `human:<id>` event under the bundle (a `verified` or `refuted` entry, or the `generated` record), the script verifies the commit's signature against that id's key. A removal is read as the GitHub job reads it: a `verified` or `refuted` event every parent held, or a person's `generated` record that no other person's replaces. Events are read whole from the frontmatter, against every parent of the commit, and keyed by the concept's `id` and its place, exactly as the GitHub job reads them. So a re-dated `at`, a moved `revision`, a flow-style event or an event moved or copied into another concept counts, while a renamed concept, a merge that brings in another curator's confirmation, and an example in a body code fence do not. Frontmatter the reader cannot follow, and a symbolic link under the bundle, are refused and not read: see [What the gates cannot see](#what-the-gates-cannot-see).

  A GPG signature is checked with `git verify-commit` in a throwaway keyring, matched against every fingerprint the key file carries, since most keys sign with a subkey. An SSH signature is checked with `ssh-keygen -Y verify` (OpenSSH 8.2+) over the commit's own payload, with the id as the principal.
- **What fails.** An unsigned commit. One signed by another key, by an expired or revoked key, or by a key of the other kind. An id with no key on file. And a range that adds, alters or removes an id's own key file and records a confirmation *by that id* together. So nobody registers a key and vouches with it in one step; a key is added in its own reviewed change first. Another curator's key added beside a confirmation is fine. One finding per problem, and exit 1.
- **What it proves** is what the GitHub job's signature route proves: that the holder of that key made that commit. Not that anyone read the source, and it says so.

**The unattended form.** `knowledge-provenance.sh --unattended` needs neither a key nor a forge. It compares the working tree with `HEAD` and reports every way a change nobody stands behind touches a person's record. That is a `human:` event added, changed or removed, frontmatter the gate cannot read added, changed or removed, a symbolic link left under the bundle, a person's note under `## Open questions` added or removed, and text a person wrote changed. `knowledge-apply.sh` refuses each of those before it writes. This is the same refusal, checked on the result, and the librarian workflow runs it twice: in the wrapper, and again in the `publish` job, on a checkout the agent never shared.

With no `.lokf/curators/` the signed form says so and passes: a host that has not opted in loses nothing. The GitHub job runs it as an extra step when a key file exists. On another forge or a plain CI, run it with the pull or merge request's `<base> <head>`. The preflight's `curators` line says how many keys are on file and whether the current machine's signing key is among them. So a curator learns before a session, not at the gate, that theirs is missing. The request to send is in [prerequisites.md](prerequisites.md). [Signing your commits](https://github.com/noelmcloughlin/knowledge-trust-ladder/blob/main/docs/signing-commits.md) says how to export a key for the directory.

## What the gates cannot see

Both gates read frontmatter with a hand-written line reader, so that they need only bash and awk. A YAML parser reads more spellings than that reader follows, and the toolkit reads more of a file than either. So when the reader meets a shape it cannot follow, it reports the actor `(unreadable)`, which is not a login, and the gate refuses the change. It never reads such a shape as the absence of an event. A symbolic link under the bundle, or at `.lokf`, is refused too, because the toolkit follows it and git does not. Only the bundle's two names may be links, each onto the other.

That leaves these limits:

- **A refusal is about the spelling, and cannot name anyone.** It says the frontmatter may hold a person's record, not whose. Some refusals are of valid YAML with no person in it, such as a comma inside a quoted value in a flow event. Spell it as rule 10 asks.
- **Only a changed file is read.** A spelling or a link already on the default branch stands until a change touches it. In a file with a spelling the gates cannot read, any change to the frontmatter is refused, because they cannot tell what it changed. A change to the body alone passes, unless the block has no closing `---` line of its own. The weekly `validate` job reports it under rules 9 and 10.
- **Nobody can sign for `(unreadable)`.** Repairing a spelling already merged reads as removing what it held, so no signature or approval backs the repair. It takes an administrator's merge, or the `attestation` job where no key is on file.
- **Only `verified`, `refuted` and `generated` are held to a person.** A `human:` actor under `revised`, or on an `exclusions` entry, does not need an approval or a signature, because no trust label reads it. ktl-prose leaves alone a concept with a person's `revised`, so typing one costs only a rewording.
- **The report refuses nothing.** `knowledge-report.sh` reads the plain spellings alone. An event spelt another way counts as no event there, which understates trust, or hides a refutation. A link reads as the file it points at, which can overstate trust until rule 9 or a gate refuses it.
- **Some readings are stricter than a parser's.** A block closed by `---` with a space after it reads on into the body, so an example event there counts as a claim until rule 9 is met. A `verified`, `refuted` or `generated` key written twice is read both times, where a parser keeps the last, and a second `id` makes the file one the gates cannot read.
- **`lokf validate` accepts all of these.** Its pass says nothing about a spelling or a link. It also ends a block early at a `---` inside a value and reads the rest as body, which rule 9 reports.
- **A pull request can change its own gate.** On GitHub the `pull_request` event runs the workflow and the scripts the pull request holds, so a change to `.github/workflows/` or `.lokf/scripts/` can remove the check that would refuse it. A forge-free CI that checks out the change has the same limit. Only review holds this: require one for those paths, with `CODEOWNERS` or a ruleset. The librarian's `publish` job is the exception, because its path check keeps the patch out of the scripts it runs.
- **Not every awk has run this reader.** Its tests ran on mawk and BusyBox awk, and not on macOS's awk. An awk that handles bytes differently could miss U+0085, U+2028 or U+2029, which rule 10 still reports.
