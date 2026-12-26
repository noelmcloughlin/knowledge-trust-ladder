# Auditing the bundle: what each check catches, and what is left to you

This page is for the **librarian**: it backs SKILL.md section 2 with what each tool proves, what it cannot, and what to audit by hand.

## What the tools prove

- **`just lokf-validate`** checks frontmatter and the assembled bundle against the declared vocabulary with the generated JSON Schema. A bundle that extends the vocabulary validates with `--schema` ([domain-vocabulary.md](domain-vocabulary.md)). It reads a body as an opaque string and never opens `log.md`.
- **`just lokf-check-refs`** runs `lokf validate --check-refs --check-excerpts --check-ids`, with `--shacl` where `uv.lock` holds lokf's `shacl` extra. `--check-refs` takes the relation slots from the schema and resolves every target inside `base_iri` to a concept in the bundle. JSON Schema alone passes a fabricated or stale IRI in `dependsOn` and the other slots, since it is still a valid IRI, and this closes that gap. It cannot tell you a target is *wrong*, only that it is *missing*: a `dependsOn` pointed at the right concept's evil twin still passes.
- **The same recipe passes `--check-excerpts`.** Each `sources[].excerpt` must be found in its local `resource`, with whitespace and case ignored, punctuation kept, and at most one `...` gap inside one heading section. A quote that no longer matches its file fails. An excerpt on a URL is counted, never fetched. It proves the file holds the passage, and not that the passage supports the claim ([excerpts.md](excerpts.md)).
- **The same recipe passes `--check-ids`.** Two files that declare one IRI, such as a sync client's conflict copy, merge into one subject in the graph, and the check fails them.
- **The SHACL shapes** the toolkit generates for the projected graph run with `--shacl`, where `uv.lock` holds the `shacl` extra that the sidecar's `pyproject.toml` names; without it the recipe says the shapes were not checked. The shapes see what the other checks cannot, such as a relation target that is a Person and not a Concept.
- **`bash scripts/knowledge-conventions.sh`** checks the eighteen conventions `lokf validate` cannot see, the ones this skill and both Obsidian plugins rely on. The ktl-sidecar skill lays it down, and the registrar gate runs it on every `.lokf/**` pull request, so a bundle it rejects fails the gate. Run it before handing off. Its rules are listed in ktl-sidecar's [gate.md](../../ktl-sidecar/references/gate.md).
- **`bash scripts/knowledge-report.sh`** computes every trust label and the health line. Quote it; never work a label out yourself.
- **`bash scripts/knowledge-report.sh coverage`** counts, per top-level folder, the tracked files that no path in a concept's `resource` or `sources` covers. `coverage <folder>` lists them, and `coverage .` lists all of them. A file git does not track yet is counted apart: commit it before a concept names it, or ignore it if it is runtime state, such as an installed skill. A folder the source map names in its `sources` is accounted for, with or without a concept of its own. A file under a concept's `exclusions` is counted apart, as left out on purpose, unless another concept names it. The count then says what nobody has looked at, and the map's rows say what was looked at and left out, and why. It cannot tell a reason that still holds from one that does not: `coverage --why <file>` names the concept and the entry that claim a file, whose row or exclusion you re-read. The `.lokf/` tree is left out, apart from the ingest's mirror, as the preflight's to compare with its templates.

## What to audit by hand

- **Correctness.** The class matches the asset. Each excerpt says what its footnoted claim says: the same number, name or qualifier, with no condition left out. Typed relations point the right way (`isPartOf` versus `hasPart`, `dependsOn` versus `derivedFrom`). Each relation target resolves to the *intended* concept, not merely to *a* concept, which `lokf-check-refs` cannot catch. `id` and `base_iri` give the expected IRIs, and the namespace passes Rule 2's authority test. `endpoint` and `resource` still resolve.
- **Gaps.** A file the coverage count names, and a new file under a folder the source map names, which the work list flags as moved and the count does not: `coverage --why` on it names the entry whose row to re-read. Untyped body links that should be typed relations. A concept or small group `knowledge-report.sh isolated` names, whose source states a relation that nothing records. A missing `id` on a concept other bundles link to. A class left as a generic `lokf:Concept` where the vocabulary has a proper type, in the core list or the host's domain vocabulary. Provenance or trust that is knowable but unrecorded: a missing `generated` or `sources`, or no `status` or `stale_after` on content that has clearly gone deprecated or stale.
- **Bugs.** Malformed YAML. An invalid enum or datatype. A relation target that resolves to nothing. A missing `base_iri` or `context` in the root `index.md`. A `lokf` constraint in `.lokf/pyproject.toml` with no `>=` floor, or one behind the latest release (SKILL.md section 1, step 7).

Report the findings as a checklist, fix the mechanical ones through the pen, and run `just lokf-validate` again.

## Lint the Markdown too

The toolkit validates frontmatter and the projected graph, so a bundle can be schema-valid and still fail the host's lint gate on its bodies. Treat that as part of the audit, not as the host's problem. If the host has a markdownlint config at its root (`.markdownlint-cli2.jsonc`, `.markdownlint.jsonc`, `.markdownlint.json` or `.markdownlint.yaml`), run `npx markdownlint-cli2 <files>` on the files you touched, and fix what it reports. A bare `'**/*.md'` also lints `.lokf/.venv/`, whose packages include Markdown that is not yours.

Where `npx` is missing, grep the files you changed for the mistake that has already failed CI for this skill. Markdown reads a line that begins with a dash and a space as a list item. So a spaced dash ("X - Y") in carried-over text that wrapping moves to the start of a line turns a paragraph into a list, and fails `MD032/blanks-around-lists`. Look for such a line whose previous line is unindented prose: not blank, not a heading, not another list item, and not the indented continuation of a wrapped bullet. Writing each paragraph as one unwrapped line avoids the trap, since there is then no line break before the dash.

## Without `uv`

Without `uv` or the `lokf` package there is no substitute for the generated validator and the reference check. Fall back to the manual structural cross-check against the raw schema that ktl-sidecar's Step 4 describes, and say so in the audit report rather than claim full coverage. The fallback has no cardinality check, so a bare scalar where a slot is multivalued (Rule 4) passes it and fails only real `lokf validate`. A bundle that has only passed the manual fallback is not proven schema-valid; report it as such.

## Raising the toolkit floor

Take the newest `lokf` from the index `uv sync` reads, never from GitHub: a floor above what that index serves breaks `uv sync` on the host, so wait until a mirror carries a release before raising the floor to it.

When SKILL.md's step 7 raises the floor, two things change with it. A host with a domain vocabulary refreshes its pinned `lokf.yaml` ([domain-vocabulary.md](domain-vocabulary.md)). The no-Python fallback link in `.lokf/README.md` moves to the commit tagged `v<version>`, never to the tag itself; a sync moves it only to a release's own floor, and only where it is a list item of its own. Either command prints that commit; use the second where a proxy blocks git over HTTPS but lets the API through:

```bash
git ls-remote https://github.com/nicholsn/lokf 'refs/tags/v<version>' 'refs/tags/v<version>^{}'
gh api repos/nicholsn/lokf/commits/refs/tags/v<version> --jq .sha
```

The commit is the last line the first command prints, since an annotated tag adds a `^{}` line and a plain tag has only its own, and it is what the second prints. Where both fail, leave the link as it is and say so in the hand-off: an older schema still serves a cross-check, and a guessed commit does not.
