# Release policy

> **Role.** What counts as a change and how it is reflected in the version number. The text is
> taken from the project's internal decision on versioning and restated so that it stands on its
> own.

## 1. A single source of the version

The version is declared **once** — `boncal.__version__`. `pyproject.toml` reads it as
`dynamic = ["version"]`; there is no literal copy in `pyproject`, and this is enforced by a
test, not by agreement. Two copies of the version mean that a month later nobody can tell the
built artifact from the written one.

To check an installed build:

```bash
python -m boncal --version     # boncal 1.0.0
```

## 2. The tiers

The format is `MAJOR.MINOR.PATCH` (PEP 440; compatible with SemVer expectations in 0.x).

**For the stable 1.x API, the frozen contract in §5 takes precedence.** A correction to
an existing calculation answer is still a breaking change, not permission to silently
replace a stable answer. It requires a maintainer compatibility decision, explicit release
notes and an appropriate version change before publication. This document does not yet
promise a post-1.0 numerical-answer migration policy or a maintenance schedule.

### Historical 0.x policy and the 1.0.0 milestone

The following tiers describe development before the first stable release. In particular,
the historical PATCH rule is not authorization to change a stable 1.x answer in a patch.

- **PATCH** — a correction of an answer that makes it *closer* to the source or the reference: a
  fix to a preset entry, a refinement of a date, a fix to the skip/duplicate rule. **Data is
  code too:** every preset entry carries a quotation and is checked, so changing one is a
  release, not a "minor edit".
- **MINOR** — new public surface (a name, a CLI flag, a type) or a new data class admitted to
  the preset. On the `0.x` branch, **any change to an existing contract** also falls here.
- **MAJOR (1.0.0)** — when both readiness milestones are complete: the applicability boundary
  is declared in the API, and the Shen numbering question is settled by **one of two permitted
  outcomes** — confirmation of the rule **or** abandoning the hypothesis in favour of a
  permanent explicit `opt-in`. Scientific confirmation of the rule is not required for this
  (§3).

## 3. MAJOR and the Shen question

The Shen numbering question is settled **not by scientific confirmation of the rule** but by
abandoning the hypothesis as a guaranteed rule: the answer remains a hypothesis and is
available **only** through an explicit `accept_unconfirmed=True`, with the status `HYPOTHESIS`;
without the `opt-in` you get `UnconfirmedRuleError`. This is a **permanent policy** of the
stable contract, not a temporary workaround: enabling the hypothesis by default is possible
only through a new owner decision, with a compatibility analysis and a corresponding version
change.

The MAJOR tier is therefore held back by completion of the **product** question (the
applicability boundary declared, the Shen question settled by one of the two outcomes in §2),
not by the openness of the research question: that one stays open and does not block a release.
Scientific confirmation alone may be recorded without changing the computation. Any resulting
API or behaviour change must follow the stable compatibility rule in §2 and §5; confirmation
does not authorize silently enabling the hypothesis or changing existing answers.

## 4. CHANGELOG

Changes are recorded one entry per release, each with a reference to the decision or issue that
gave rise to it. No empty "pending" section is created. The format is
[CHANGELOG.md](../CHANGELOG.md).

## 5. What counts as a breaking change

The public surface is frozen: `boncal.__all__` and the type contracts. The following count as
breaking:

- removing or renaming a name from `__all__`, a CLI flag or a type;
- changing the meaning of an existing response field;
- changing a calculation's answer (even a "correct" one — it changes what the consumer
  receives);
- tightening a question that used to be answered silently.

Not breaking: adding a new name, a new optional parameter whose default preserves the previous
behaviour, and edits to prose in the documentation.
