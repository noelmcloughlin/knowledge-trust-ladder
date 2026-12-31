---
type: Playbook
id: https://w3id.org/ktl/knowledge/playbooks/contributing
title: Contributing
description: "How to work on the skills: no build step but the website's, the local checks to run before opening a pull request, the role boundary a change must respect, and which pages now hold the release and signing detail."
genre: how-to
resource: CONTRIBUTING.md
generated:
  by: process:ktl-librarian
  at: "2026-12-31T03:47:14Z"
  revision: "sha256:ea754731bebdf2a0e2cb7ce943ea10f03c231afd8418b6920edbbf0ba98149c4"
status: draft
references:
  - https://w3id.org/ktl/knowledge/playbooks/repository-validation
  - https://w3id.org/ktl/knowledge/playbooks/releasing
  - https://w3id.org/ktl/knowledge/policies/ai-covenant
  - https://w3id.org/ktl/knowledge/policies/code-of-conduct
sources:
  - resource: CONTRIBUTING.md
    id: contributing-six-skills-one-tag
    excerpt: All six skills are released together under that one tag.
  - resource: CONTRIBUTING.md
    id: contributing-checks-11-11a-11w
    excerpt: Checks 11, 11a and 11w name the pairs and hold each byte-identical.
  - resource: CONTRIBUTING.md
    id: contributing-dependabot-workflows-only
    excerpt: Dependabot bumps the pinned action SHAs in `.github/workflows/` only; copy each bump into the workflow templates. CI fails an action that is not pinned to a commit.
  - resource: docs/signing-commits.md
    id: signing-required-for-human-event
    excerpt: "In the KTL repositories it is *required* for one thing: a pull request that adds or removes a `by: human:` event, a confirmation or a refutation, in `.lokf/knowledge/`."
verified:
  - by: process:ktl-librarian
    at: "2026-11-26T02:26:42Z"
---

# Overview

`CONTRIBUTING.md` is a checklist, not a design log. Each rule is a line or two linking to where its reasoning is written: a code comment, a workflow header, or a page under `docs/`. `scripts/validate-repository.sh` holds it to a word budget.

The skills need no build step: they are Markdown, YAML, shell and Python, and only `website/` builds (`bash website/scripts/build.sh`). The repository packages and distributes the four skills and two helpers, `ktl-prose` and `ktl-website`, and all six are released together under one tag.[^contributing-six-skills-one-tag] Clone, then run `bash scripts/validate-repository.sh`. The sidecar scripts' behavioural tests are under `tests/`, and `conftest.py` there says how to run them. To try a change end-to-end before publishing, install from the local clone (`gh skill install ./knowledge-trust-ladder <skill> --from-local`, or `npx skills add ./knowledge-trust-ladder --skill <skill>`).

Before a pull request:

- run `bash scripts/validate-repository.sh` and `pytest` (CI runs both plus ShellCheck, `actionlint`, markdownlint, lychee and codespell);
- run `gh skill publish --dry-run` if the GitHub CLI is present;
- add a line or two under `CHANGELOG.md`'s `[Unreleased]` when behaviour changes. The reasoning belongs beside the code, not in the changelog entry.

Other repositories link deep into this repository's files, and their own link checks follow those URLs. `validate-repository.sh` check 9 names those repositories and lists the paths. Move one only together with its links, and when a change in one of them needs something new in this repository, merge this repository's change first.

A change under a skill's `templates/` is copied over each of this repository's copies, ktl-docent's included, in the same pull request. Checks 11, 11a and 11w name the pairs and hold each byte-identical.[^contributing-checks-11-11a-11w]

When the commits would release, the pull request title must release too: `feat:`, `fix:`, `perf:`, `security:`, or a revert's `Revert`. A squash merge takes its subject from the title, and the `plan` job refuses a mismatch. Dependabot bumps the pinned action SHAs in `.github/workflows/` only, so a contributor copies each bump into the workflow templates, and CI fails an action that is not pinned to a commit.[^contributing-dependabot-workflows-only] The pull request template's checklist is the short form of this list.

A change to what an agent should actually *do* needs its *why* in the pull request, and must keep the role boundary intact:

- the librarian derives facts and never vouches for them;
- the curator records verdicts and never derives facts;
- `ktl-prose` changes wording and never a fact, a frontmatter byte or a concept a person vouched for;
- `ktl-website` presents the bundle and never writes it.

Participation is covered by the Contributor Covenant, shared with the other KTL repositories ([code of conduct](../policies/code-of-conduct.md)). AI assistance is welcome, since these skills exist for agents to run. But the person submitting is still the author, responsible for defending the change in review. An agent may not take part in discussion on their behalf ([the AI covenant](../policies/ai-covenant.md)).

Releasing is maintainer-gated. Conventional Commits decide the version, and `[Unreleased]` is the release note. A merge to `main` promotes the changelog but never tags, and a maintainer runs `publish.yml` by hand ([releasing](releasing.md)).

After a release that changes a template or `skills/ktl-librarian/`, each host's `knowledge-sync.yaml` opens a pull request that moves its copies and pin to the release within a day. To open one sooner, a maintainer starts that workflow by hand with the tag, or runs `.lokf/scripts/knowledge-sync.sh --pr <tag>` in the host.

The pin and the copies move together because, once a host turns on its scheduled librarian, the pin decides which instructions run unattended.

Signing a commit is required only for a pull request that adds or removes a `human:` event, a confirmation or a refutation, in a knowledge bundle (`docs/signing-commits.md`).[^signing-required-for-human-event] A repository running the forge-free gate also needs the signer's public key under `.lokf/curators/`, added first in a pull request of its own.

[^contributing-six-skills-one-tag]: CONTRIBUTING.md, the first paragraph of *Releasing (maintainers)*
[^contributing-checks-11-11a-11w]: CONTRIBUTING.md, the `templates/` bullet of *Before opening a pull request*
[^signing-required-for-human-event]: docs/signing-commits.md, the second paragraph

[^contributing-dependabot-workflows-only]: CONTRIBUTING.md, the Dependabot bullet
