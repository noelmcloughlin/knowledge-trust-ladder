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
  - resource: https://arxiv.org/html/2606.16523v1
    id: skillwiki-paper-states
    excerpt: the lifecycle model tracks skills across Raw Experience, Candidate, Draft, Verified, Released, Degraded, Deprecated, and Archived states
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
  - resource: https://raw.githubusercontent.com/Huangdingcheng/SkillWiki/050d540215374f73cf295c410a8beb4415f7c128/skillwiki/skillwiki/models/skill_model.py
    id: skillwiki-skill-model-degraded
    excerpt: 'DEGRADED = "S5" # 降级，成功率下降 ... return self.state in (SkillState.RELEASED, SkillState.DEGRADED)'
  - resource: https://raw.githubusercontent.com/Huangdingcheng/SkillWiki/050d540215374f73cf295c410a8beb4415f7c128/skillwiki/skillwiki/models/experience_model.py
    id: skillwiki-experience-model-confidence
    excerpt: "class SkillProposal(BaseModel): ... confidence: float = Field(default=0.8, ge=0.0, le=1.0"
  - resource: https://raw.githubusercontent.com/Huangdingcheng/SkillWiki/050d540215374f73cf295c410a8beb4415f7c128/skillwiki/skillwiki/models/graph_model.py
    id: skillwiki-graph-model-confidence
    excerpt: "class SkillEdge(BaseModel): ... confidence: float = Field(default=1.0, ge=0.0, le=1.0"
  - resource: https://raw.githubusercontent.com/Huangdingcheng/SkillWiki/050d540215374f73cf295c410a8beb4415f7c128/skillwiki/skillwiki/models/maintenance_model.py
    id: skillwiki-maintenance-model-confidence
    excerpt: "class MaintenanceProposal(BaseModel): ... confidence: float = Field(default=0.5, ge=0.0, le=1.0)"
  - resource: https://raw.githubusercontent.com/Huangdingcheng/SkillWiki/050d540215374f73cf295c410a8beb4415f7c128/skillwiki/skillwiki/layers/skill_runtime/retriever.py
    id: skillwiki-retriever-confidence
    excerpt: "class RetrievalResult: ... confidence: float = 0.0"
  - resource: https://raw.githubusercontent.com/Huangdingcheng/SkillWiki/050d540215374f73cf295c410a8beb4415f7c128/skillwiki/skillwiki/layers/feedback_evolution/repair.py
    id: skillwiki-repair-confidence
    excerpt: "class RepairResult: ... confidence: float = 0.0"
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
  at: "2026-12-30T03:08:53Z"
status: draft
verified:
  - by: human:noelmcloughlin
    at: "2026-10-13T00:59:27Z"
  - by: process:ktl-librarian
    at: "2026-12-27T11:58:36Z"
  - by: human:noelmcloughlin
    at: "2026-10-19T12:28:10Z"
  - by: human:noelmcloughlin
    at: "2026-12-26T01:03:15Z"
  - by: human:noelmcloughlin
    at: "2026-12-26T01:09:53Z"
stale_after: 2028-12-26
---

# Overview

*SkillWiki: A Living Knowledge Infrastructure for Agent Skills* (Huang et al., Harbin Institute of Technology, Tencent and Nanyang Technological University, June 2026, arXiv:2606.16523) is a paper with code, cited here at commit `050d540`. This concept records what Knowledge Trust Ladder (KTL) took from both, and where the two designs part. SkillWiki is not WikiSkill, the Google Research paper that [WikiSkill](wikiskill.md) covers.

SkillWiki turns trajectories, documents, API specifications, scripts, earlier skills and agent execution experience into skills. It governs them through a lifecycle of eight stored states,[^skillwiki-paper-states] a provenance graph and feedback from their runs. A SkillWiki skill is executable, and a KTL concept is a claim about a repository with the sources it rests on. So SkillWiki asks whether a skill still works, and KTL asks who stands behind a claim.

# What KTL took from it

Reading the paper changed the skills in four places, which `CHANGELOG.md` lists:

- **A program counts reliance.** `knowledge-report.sh` prints how many other concepts rely on each one through a typed relation. It ranks the curator's queue, *Worth ten minutes today*, and `ktl-curator` quotes that queue.[^changelog-curator-queue]
- **A retired concept names what replaced it.** A deprecated SkillWiki skill can carry a `replacement_skill_id`.[^skillwiki-repository-replacement-skill] `ktl-curator` writes the successor in the concept's `superseded_by`, the key OKF gives a retired concept.[^changelog-superseded-by] It also links the successor in the `**Deprecation**` line in `log.md`.[^changelog-retired-successor] The report's label reads *retired, replaced by* that path, and the docent opens the successor before it falls back to the repository.
- **A reader's dispute shows on the concept.** SkillWiki defines a *Degraded* state for a released skill whose success rate has fallen, and an agent can still use the skill.[^skillwiki-skill-model-degraded] Until the librarian handles a docent's Disagreement, the concept's label adds *a reader disputed this* and the day.[^changelog-reader-disagreement]
- **A confirming commit records the verdict.** SkillWiki's structured diff sorts a change by what it touches before review. Conventions rule 14 reads each commit of a pull request. A commit that records a person's confirmation may change what the concept says only when `generated.by` names that person.[^changelog-rule-14]

One more change came from LOKF's `sources[].excerpt`. SkillWiki's verifier specs check an output by program, and `sources[].excerpt` lets a program check the exact passage a concept relies on against its source. `just lokf-check-refs` runs that check, `lokf validate --check-excerpts`, so the gate fails a quote that drifted from its source.[^changelog-check-excerpts]

`docs/how-it-works.md` describes the first three changes at work, under *How readers and verdicts steer the next run*.

# Where the designs part

- **Who stands behind a decision.** Transitions made through SkillWiki's repository manager are recorded with `author="repository"`,[^skillwiki-repository-transition-author] and the paper says that by default its governance workflow "can operate fully autonomously", though user decisions always take precedence.[^skillwiki-paper-autonomous] KTL records a verdict only for a person the forge can name.
- **What a state names.** SkillWiki stores a skill's state. KTL does not store a label: `knowledge-report.sh` computes each one from the events.
- **Scores and signals.** In SkillWiki's `models/` folder, three things carry a `confidence` number from 0 to 1: a proposal for a new skill,[^skillwiki-experience-model-confidence] a relation between two skills,[^skillwiki-graph-model-confidence] and a proposal to maintain a skill.[^skillwiki-maintenance-model-confidence] Other classes in its code carry one too, such as the result of a search for skills[^skillwiki-retriever-confidence] and the result of a repair.[^skillwiki-repair-confidence] The `Skill` class itself does not. LOKF's schema says that "OKF stores signals, never a score",[^lokf-yaml-signals-not-score] and KTL records a named person's verdict.
- **A declined proposal.** SkillWiki compares a new proposal with the pending ones, so it can raise a rejected proposal again.[^skillwiki-evolution-pending-proposals] When a person closes the librarian's pull request without merging it, the librarian does not propose those changes again until the source moves, a person leaves a new note or a reader asks again.

[^changelog-curator-queue]: CHANGELOG.md, the entry on the curator's queue coming from the script
[^changelog-retired-successor]: CHANGELOG.md, the entry on a retired concept naming what replaced it
[^changelog-superseded-by]: CHANGELOG.md, the entry on Retire writing the successor as `superseded_by`
[^changelog-reader-disagreement]: CHANGELOG.md, the entry on a reader's disagreement showing on the concept
[^changelog-rule-14]: CHANGELOG.md, the entry on conventions rule 14
[^changelog-check-excerpts]: CHANGELOG.md, the entry on `just lokf-check-refs` running `--check-excerpts`
[^skillwiki-paper-autonomous]: <https://arxiv.org/html/2606.16523v1>, the paragraph on user oversight of the governance workflow
[^skillwiki-paper-states]: <https://arxiv.org/html/2606.16523v1>, the paragraph on organizing skills
[^lokf-yaml-signals-not-score]: <https://raw.githubusercontent.com/nicholsn/lokf/68d754cc39b206d7b3d06e1a2e197ea14f5386d9/lokf.yaml>, the description of the class that supersedes Citation

[^skillwiki-repository-transition-author]: <https://raw.githubusercontent.com/Huangdingcheng/SkillWiki/050d540215374f73cf295c410a8beb4415f7c128/skillwiki/skillwiki/layers/skill_repository/repository.py>, the `transition_state` method
[^skillwiki-repository-replacement-skill]: <https://raw.githubusercontent.com/Huangdingcheng/SkillWiki/050d540215374f73cf295c410a8beb4415f7c128/skillwiki/skillwiki/layers/skill_repository/repository.py>, the `deprecate` method
[^skillwiki-evolution-pending-proposals]: <https://raw.githubusercontent.com/Huangdingcheng/SkillWiki/050d540215374f73cf295c410a8beb4415f7c128/skillwiki/skillwiki/api/routes/evolution.py>, the `_store_proposal` function

[^skillwiki-skill-model-degraded]: <https://raw.githubusercontent.com/Huangdingcheng/SkillWiki/050d540215374f73cf295c410a8beb4415f7c128/skillwiki/skillwiki/models/skill_model.py>, the `SkillState` values and `is_usable`
[^skillwiki-experience-model-confidence]: <https://raw.githubusercontent.com/Huangdingcheng/SkillWiki/050d540215374f73cf295c410a8beb4415f7c128/skillwiki/skillwiki/models/experience_model.py>, the `SkillProposal` model
[^skillwiki-graph-model-confidence]: <https://raw.githubusercontent.com/Huangdingcheng/SkillWiki/050d540215374f73cf295c410a8beb4415f7c128/skillwiki/skillwiki/models/graph_model.py>, the `SkillEdge` model
[^skillwiki-maintenance-model-confidence]: <https://raw.githubusercontent.com/Huangdingcheng/SkillWiki/050d540215374f73cf295c410a8beb4415f7c128/skillwiki/skillwiki/models/maintenance_model.py>, the `MaintenanceProposal` model
[^skillwiki-retriever-confidence]: <https://raw.githubusercontent.com/Huangdingcheng/SkillWiki/050d540215374f73cf295c410a8beb4415f7c128/skillwiki/skillwiki/layers/skill_runtime/retriever.py>, the `RetrievalResult` class
[^skillwiki-repair-confidence]: <https://raw.githubusercontent.com/Huangdingcheng/SkillWiki/050d540215374f73cf295c410a8beb4415f7c128/skillwiki/skillwiki/layers/feedback_evolution/repair.py>, the `RepairResult` class

## Open questions

- 2026-12-30, human:noelmcloughlin: sent back. The three things that carry `confidence` are only those in SkillWiki's `models/` folder. Say so, and say that other classes in its code carry one too.
