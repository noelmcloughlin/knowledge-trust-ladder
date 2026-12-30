---
type: Policy
id: https://w3id.org/ktl/knowledge/policies/versioning
title: Versioning policy
description: One repository-level semantic version covering all six skills, released together under a single tag, with patch, minor and major decided by Conventional Commits.
genre: reference
resource: docs/releasing.md
sources:
  - resource: docs/releasing.md
  - resource: docs/architecture.md
  - resource: CONTRIBUTING.md
  - resource: CHANGELOG.md
    id: changelog.md
    excerpt: "**A `!` after the type releases a major version.** `.releaserc.json` names the Conventional Commits preset, so a `feat!:` commit no longer releases nothing"
  - resource: .github/workflows/publish.yml
  - resource: .releaserc.json
  - resource: .github/workflows/semantic-release.yml
  - resource: .release/package.json
    id: release-package-commit-analyzer
    excerpt: '"@semantic-release/commit-analyzer": "14.0.0"'
  - resource: .release/package.json
    id: release-package-conventionalcommits
    excerpt: '"conventional-changelog-conventionalcommits": "10.4.3"'
  - resource: https://github.com/semantic-release/commit-analyzer/blob/v14.0.0/README.md
  - resource: https://github.com/semantic-release/commit-analyzer/blob/v14.0.0/lib/default-release-rules.js
    id: commit-analyzer-default-rules
    excerpt: '{ breaking: true, release: "major" }, { revert: true, release: "patch" }, ... { type: "feat", release: "minor" }, { type: "fix", release: "patch" }, { type: "perf", release: "patch" },'
  - resource: https://unpkg.com/conventional-changelog-conventionalcommits@10.4.3/src/parser.js
    id: conventionalcommits-header-pattern
    excerpt: "headerPattern: /^([^\\s:()!]*)(?:\\((.*)\\))?!?: (.*)$/,"
generated:
  by: process:ktl-librarian
  at: "2026-12-30T02:15:10Z"
  revision: "cc2df04809fffe777b4d3a88b9baba58d2aaf984"
status: draft
about: []
verified:
  - by: process:ktl-librarian
    at: "2026-12-27T11:58:36Z"
  - by: human:noelmcloughlin
    at: "2026-09-10T00:00:00Z"
  - by: human:noelmcloughlin
    at: "2026-09-26T20:08:48Z"
  - by: human:noelmcloughlin
    at: "2026-10-03T09:44:34Z"
  - by: human:noelmcloughlin
    at: "2026-11-13T14:57:53Z"
    revision: "e5826e759a160b3dfb53cece4481eb5b1ba78046"
stale_after: 2027-11-13
relatedTo:
  - https://w3id.org/ktl/knowledge/playbooks/releasing
---

# Overview

`vMAJOR.MINOR.PATCH`. The bump is computed from [Conventional Commits](https://www.conventionalcommits.org/), and nobody picks a version number.

`docs/releasing.md` gives the bump for each type:

- `feat:` is minor.
- `fix:`, `perf:` and `security:` are patch.
- A revert as `git revert` writes it, a subject that starts `Revert` and a body that says `This reverts commit <hash>.`, is a patch, unless the commit it reverts is still unreleased: then neither counts.
- A `BREAKING CHANGE:` footer or `!` after the type is major.
- `docs:`, `chore:`, `refactor:`, `style:`, `test:`, `build:` and `ci:`, and a `revert:` typed by hand without that sentence, release nothing: the change is merged, and its changelog entries are released with the next release that does.

The configuration agrees with that page on `!`.[^changelog.md] `.releaserc.json` names the Conventional Commits preset (`"preset": "conventionalcommits"`). `semantic-release.yml` installs the release tools with `npm ci` from `.release/`, whose lockfile pins every package, each checked by its hash. Among them are `conventional-changelog-conventionalcommits` 10.4.3[^release-package-conventionalcommits] and `@semantic-release/commit-analyzer` 14.0.0.[^release-package-commit-analyzer] That preset's header pattern allows a `!` after the type,[^conventionalcommits-header-pattern] so a `feat!:` or `fix!:` commit gives a major release, as a `BREAKING CHANGE:` note does. The analyzer's default rules also give `perf:` and a revert a patch,[^commit-analyzer-default-rules] and `.releaserc.json` adds `security:` as a patch. The `plan` job in `semantic-release.yml` counts a commit as one that would release when its subject's type is `feat`, `fix`, `perf` or `security` or carries a `!`, when it has a `BREAKING CHANGE` footer, or when it is a revert that says which commit it reverts. When the commits would release, the job refuses a pull request title that would not, and it takes a revert's own title only over such a revert.

All six skills are released together under one tag rather than versioned independently, so a set pinned to one tag agrees with itself (`docs/architecture.md`).

One asymmetry to know: tags carry a `v` prefix (`v0.16.0`), and `publish.yml` refuses a version typed without it, while `CHANGELOG.md` headings never do (`## [0.16.0]`). The workflow's cross-check strips the `v` before comparing the two.

[^changelog.md]: CHANGELOG.md, the Fixed entry on a `!` after the type

[^release-package-conventionalcommits]: .release/package.json, the `dependencies` block
[^release-package-commit-analyzer]: .release/package.json, the `dependencies` block
[^conventionalcommits-header-pattern]: <https://unpkg.com/conventional-changelog-conventionalcommits@10.4.3/src/parser.js>, the `headerPattern` line
[^commit-analyzer-default-rules]: <https://github.com/semantic-release/commit-analyzer/blob/v14.0.0/lib/default-release-rules.js>, the first rules of the exported list

## Open questions

- 2026-12-30, process:ktl-curator: sent back on three points of wording. No fact is in question. Remove these phrases. 1. "and nobody picks a version number": "computed" already says that. 2. "so a `feat!:` or `fix!:` commit gives a major release, as a `BREAKING CHANGE:` note does": the list above says that both are major. 3. "so a set pinned to one tag agrees with itself": "released together under one tag" already says that.
