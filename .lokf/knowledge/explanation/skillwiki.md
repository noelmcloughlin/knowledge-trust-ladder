---
type: Explanation
id: https://w3id.org/ktl/knowledge/explanation/skillwiki
title: What KTL took from SkillWiki
description: "What Knowledge Trust Ladder (KTL) took from the SkillWiki paper (Huang et al., 2026) and its code: the four changes the reading made to the skills, the check of each excerpt against its source, and where the two designs part, such as who stands behind a decision."
genre: explanation
resource: https://arxiv.org/abs/2606.16523
sources:
  - resource: https://arxiv.org/abs/2606.16523
  - resource: https://arxiv.org/html/2606.16523v1
    id: skillwiki-paper-autonomous
    excerpt: By default, the governance workflow can operate fully autonomously, enabling continuous maintenance and evolution of large-scale skill repositories. Meanwhile, users can inspect governance records, review proposed changes, and intervene at any stage when desired. User decisions always take precedence over autonomous governance actions.
  - resource: https://github.com/Huangdingcheng/SkillWiki/tree/050d540215374f73cf295c410a8beb4415f7c128
  - resource: https://raw.githubusercontent.com/Huangdingcheng/SkillWiki/050d540215374f73cf295c410a8beb4415f7c128/skillwiki/skillwiki/layers/skill_repository/repository.py
    id: skillwiki-repository-transition-author
    excerpt: return self._store.transition_skill_state( skill.name, skill.version, new_state, author="repository", reason=reason, )
  - resource: https://raw.githubusercontent.com/Huangdingcheng/SkillWiki/050d540215374f73cf295c410a8beb4415f7c128/skillwiki/skillwiki/layers/skill_repository/repository.py
    id: skillwiki-repository-replacement-skill
    excerpt: "skill = await self.transition_state(skill_id, SkillState.DEPRECATED, reason=reason) if replacement_id: skill.replacement_skill_id = replacement_id"
  - resource: https://raw.githubusercontent.com/Huangdingcheng/SkillWiki/050d540215374f73cf295c410a8beb4415f7c128/skillwiki/skillwiki/api/routes/evolution.py
    id: skillwiki-evolution-pending-proposals
    excerpt: "if queued.status == MaintenanceProposalStatus.PENDING and _proposal_identity(queued) == identity: return queued"
  - resource: CHANGELOG.md
    id: changelog-curator-queue
    excerpt: "**The curator's queue comes from the script**: `knowledge-report.sh` prints it, from reliance counts to *Worth ten minutes today*, ranked as `references/trust-fields.md` says, and ktl-curator quotes it."
  - resource: CHANGELOG.md
    id: changelog-retired-successor
    excerpt: '**A retired concept names what replaced it.** ktl-curator''s *Retire* links the successor after "replaced by" in its `**Deprecation**` line in `log.md`, which `knowledge-report.sh labels` and ktl-docent read.'
  - resource: CHANGELOG.md
    id: changelog-superseded-by
    excerpt: "**The curator's Retire writes the successor as `superseded_by`, the key OKF 0.3 gives a retired concept, in place of `isReplacedBy`, so a reader that knows only OKF finds the replacement.**"
  - resource: CHANGELOG.md
    id: changelog-reader-disagreement
    excerpt: "**A reader's disagreement shows on the concept.** `knowledge-feedback.sh --concept <path>`, which ktl-docent passes, names the disputed concept, and `knowledge-report.sh labels` marks it *a reader disputed this on* that day."
  - resource: CHANGELOG.md
    id: changelog-rule-14
    excerpt: "**Conventions rule 14: a commit that records a person's confirmation changes the verdict, not what the concept says**, unless `generated.by` names that person, as *Correct now* does."
  - resource: CHANGELOG.md
    id: changelog-check-excerpts
    excerpt: "**`just lokf-check-refs` runs lokf's `--check-excerpts`**, so the gate fails an excerpt that its file no longer holds."
  - resource: https://raw.githubusercontent.com/nicholsn/lokf/68d754cc39b206d7b3d06e1a2e197ea14f5386d9/lokf.yaml
    id: lokf-yaml-signals-not-score
    excerpt: OKF stores signals, never a score.
  - resource: docs/how-it-works.md
about:
  - https://w3id.org/ktl/knowledge/glossary/knowledge-bundle
relatedTo:
  - https://w3id.org/ktl/knowledge/explanation/wikiskill
  - https://w3id.org/ktl/knowledge/explanation/skills-repositories
  - https://w3id.org/ktl/knowledge/glossary/trust-label
  - https://w3id.org/ktl/knowledge/playbooks/ktl-curator-skill
generated:
  by: process:ktl-librarian
  at: "2026-12-26T01:00:28Z"
verified:
  - by: human:noelmcloughlin
    at: "2026-10-13T00:59:27Z"
  - by: process:ktl-librarian
    at: "2026-12-25T10:10:46Z"
  - by: human:noelmcloughlin
    at: "2026-10-19T12:28:10Z"
stale_after: 2027-04-19
status: draft
---

# Overview

*SkillWiki: A Living Knowledge Infrastructure for Agent Skills* (Huang et al., Harbin Institute of Technology, Tencent and Nanyang Technological University, June 2026, arXiv:2606.16523) is a paper with code, cited here at commit `050d540`. This concept records what Knowledge Trust Ladder (KTL) took from both, and where the two designs part. SkillWiki is not WikiSkill, the Google Research paper that [WikiSkill](wikiskill.md) covers.

SkillWiki turns trajectories, documents, API specifications, scripts, earlier skills and agent execution experience into skills. It governs them through a lifecycle of eight stored states, a provenance graph and feedback from their runs. A SkillWiki skill is executable, and a KTL concept is a claim about a repository with the sources it rests on. So SkillWiki asks whether a skill still works, and KTL asks who stands behind a claim.

# What KTL took from it

Reading the paper changed the skills in four places, which `CHANGELOG.md` lists:

- **A program counts reliance.** `knowledge-report.sh` prints how many other concepts rely on each one through a typed relation. It ranks the curator's queue, *Worth ten minutes today*, and `ktl-curator` quotes that queue.[^changelog-curator-queue]
- **A retired concept names what replaced it.** A deprecated SkillWiki skill can carry a `replacement_skill_id`.[^skillwiki-repository-replacement-skill] `ktl-curator` writes the successor in the concept's `superseded_by`, the key OKF gives a retired concept,[^changelog-superseded-by] and links it in the `**Deprecation**` line in `log.md`.[^changelog-retired-successor] The report's label reads *retired, replaced by* that path, and the docent opens the successor before it falls back to the repository.
- **A reader's dispute shows on the concept.** SkillWiki defines a *Degraded* state for a released skill that keeps failing while it stays usable. Until the librarian handles a docent's Disagreement, the concept's label adds *a reader disputed this* and the day.[^changelog-reader-disagreement]
- **A confirming commit records the verdict.** SkillWiki's structured diff sorts a change by what it touches before review. Conventions rule 14 reads each commit of a pull request. A commit that records a person's confirmation may change what the concept says only when `generated.by` names that person.[^changelog-rule-14]

One more change came from LOKF's `sources[].excerpt`. SkillWiki's verifier specs check an output by program, and `sources[].excerpt` lets a program check the exact passage a concept relies on against its source. `just lokf-check-refs` runs that check, `lokf validate --check-excerpts`, so the gate fails a quote that drifted from its source.[^changelog-check-excerpts]

`docs/how-it-works.md` describes the first three changes at work, under *How readers and verdicts steer the next run*.

# Where the designs part

- **Who stands behind a decision.** Transitions made through SkillWiki's repository manager are recorded with `author="repository"`,[^skillwiki-repository-transition-author] and the paper says that by default its governance workflow "can operate fully autonomously", though user decisions always take precedence.[^skillwiki-paper-autonomous] KTL records a verdict only for a person the forge can name.
- **What a state names.** SkillWiki stores a skill's state. KTL stores no label: `knowledge-report.sh` computes each one from the events.
- **Scores and signals.** SkillWiki attaches a `confidence` number. LOKF's schema says that "OKF stores signals, never a score",[^lokf-yaml-signals-not-score] and KTL records a named person's verdict where SkillWiki has a number.
- **A declined proposal.** SkillWiki compares a new proposal with the pending ones, so it can raise a rejected proposal again.[^skillwiki-evolution-pending-proposals] The librarian proposes nothing again from a pull request a person closed without merging, until the source moves, a person leaves a new note or a reader asks again.

[^changelog-curator-queue]: CHANGELOG.md, the entry on the curator's queue coming from the script
[^changelog-retired-successor]: CHANGELOG.md, the entry on a retired concept naming what replaced it
[^changelog-superseded-by]: CHANGELOG.md, the entry on Retire writing the successor as `superseded_by`
[^changelog-reader-disagreement]: CHANGELOG.md, the entry on a reader's disagreement showing on the concept
[^changelog-rule-14]: CHANGELOG.md, the entry on conventions rule 14
[^changelog-check-excerpts]: CHANGELOG.md, the entry on `just lokf-check-refs` running `--check-excerpts`
[^skillwiki-paper-autonomous]: https://arxiv.org/html/2606.16523v1, the paragraph on user oversight of the governance workflow
[^lokf-yaml-signals-not-score]: https://raw.githubusercontent.com/nicholsn/lokf/68d754cc39b206d7b3d06e1a2e197ea14f5386d9/lokf.yaml, the description of the class that supersedes Citation

[^skillwiki-repository-transition-author]: https://raw.githubusercontent.com/Huangdingcheng/SkillWiki/050d540215374f73cf295c410a8beb4415f7c128/skillwiki/skillwiki/layers/skill_repository/repository.py, the `transition_state` method
[^skillwiki-repository-replacement-skill]: https://raw.githubusercontent.com/Huangdingcheng/SkillWiki/050d540215374f73cf295c410a8beb4415f7c128/skillwiki/skillwiki/layers/skill_repository/repository.py, the `deprecate` method
[^skillwiki-evolution-pending-proposals]: https://raw.githubusercontent.com/Huangdingcheng/SkillWiki/050d540215374f73cf295c410a8beb4415f7c128/skillwiki/skillwiki/api/routes/evolution.py, the `_store_proposal` function

## Open questions

- 2026-12-26, human:noelmcloughlin: sent back for two sentences that say more than their sources, and for three excerpts. 1. "SkillWiki records each transition with `author="repository"`" is too strong: only transitions made through its repository manager (`skillwiki/skillwiki/layers/skill_repository/repository.py`) are recorded so, and other code changes a skill's state directly. Say "Transitions made through SkillWiki's repository manager are recorded with `author="repository"`". 2. "`docs/how-it-works.md` holds what KTL took from the paper" is too strong: its section *How readers and verdicts steer the next run* does not name SkillWiki and leaves out conventions rule 14. Say "`docs/how-it-works.md` describes the first three changes at work". 3. Give a footnote and an excerpt, from SkillWiki's code at commit `050d540`, to the recorded author, to `replacement_skill_id` (`skillwiki/skillwiki/models/skill_model.py`) and to a rejected proposal being raised again (`skillwiki/skillwiki/api/routes/evolution.py`).
