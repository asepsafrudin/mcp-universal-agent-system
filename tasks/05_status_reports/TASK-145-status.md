# TASK-145 Status

**Task:** [Setup CI/CD Pipeline](../04_backlog/TASK-145-setup-ci-cd-pipeline.md)
**Last Updated:** 2026-09-29 08:15 WIB
**Updated By:** Cline IDE Agent

---

## Current Status: COMPLETED ✅ (verified — after a fix cycle)

> **Correction notice.** The first revision of TASK-145 was reported as
> "4 CI/CD files, YAML valid" and done. That was wrong on two counts:
> the workflows were **never executed**, and the "YAML valid" claim was
> checked by eye, not by a parser. When actually run, the pipeline was red
> for four separate reasons (plus one syntax error introduced during the
> fix attempt). Everything below has now been executed locally.

## Defects found and fixed

| # | Defect | Impact | Fix |
|---|--------|--------|-----|
| 1 | Makefile hard-coded `$(VENV)/bin/python`, `$(VENV)/bin/ruff` | `make test` and `make lint` died with `No such file or directory`; every CI job that calls them failed | Makefile falls back to `python3` / `pip` / `ruff` when `.venv` is absent; still prefers the local `.venv` when present |
| 2 | `entry_points()['console_scripts']` in the build job | `KeyError: 'console_scripts'` on Python 3.12 (selectable-groups dict API removed) | Use `entry_points(group="console_scripts")` and assert the **exact** 12-name set from `[project.scripts]` |
| 3 | `lint.yml` was red | ruff reported **102 errors**; `ruff format --check` wanted to reformat **37 files** | Fixed 5 real defects by hand (2× E722 bare except, 2× F841 unused local, 1× E741 ambiguous `l`), auto-fixed 39, added a documented `per-file-ignores` block for E402, ran `ruff format` |
| 4 | `typecheck.yml` named "Nightly" but blocking on every push/PR | Permanently red check (~125 mypy strict errors) that nobody could action | Renamed to `Typecheck`, `continue-on-error: true` (advisory), publishes the error count to the job summary. TASK-148 makes it blocking |
| 5 | **Self-inflicted:** inlined the mypy command so a `": "` appeared inside a plain YAML scalar | The whole `ci.yml` failed to parse — GitHub Actions would have rejected the file | Restored a `run: \|` block scalar; added a YAML validation script and ran it before pushing |

## Verification (executed against a fresh clone, `.venv` absent)

| Aspek | Perintah | Hasil |
|-------|----------|-------|
| Workflow syntax | `yaml.safe_load` on all 5 `.github/workflows/*.yml` | **0 failed**, jobs parsed |
| Lint job | `make lint` (no `.venv`) | All checks passed / 88 files formatted, **exit 0** |
| Lint timing | `time ruff check` + `time ruff format --check` | 0.009s + 0.010s — **~0.02s**, not "~30 s" as previously claimed |
| Test job | `pytest tests/ -q` | **116 passed** |
| Build job | `python -m build --wheel` then inspect `entry_points.txt` | wheel built; exactly **12** `mcp-*` console scripts, matching `[project.scripts]` |

## Files delivered

```
.github/workflows/ci.yml         (test + build; pytest, ruff, advisory mypy, wheel entrypoints)
.github/workflows/lint.yml       (ruff check + ruff format --check)
.github/workflows/typecheck.yml  (mypy --strict, advisory)
.github/dependabot.yml           (weekly pip + github-actions updates)
Makefile                         (venv-or-ambient tool resolution)
pyproject.toml                   (per-file-ignores for E402, documented)
```

## Commits

```
5403331  fix(ci): correct YAML syntax error and strengthen entrypoint check
aee6bc2  fix(ci): make CI/lint/typecheck actually pass (TASK-143, TASK-145 follow-up)
bfba0cf  ci: add dependabot for pip + github-actions (TASK-145)
c1c0e41  ci: add nightly typecheck workflow (TASK-145)
6c93664  ci: add fast-lane lint workflow (TASK-145)
1698f84  ci: add full CI workflow (pytest + ruff + mypy + build) (TASK-145)
```

## Blockers

None. One outstanding behavioural question: whether `typecheck.yml` should
become blocking (TASK-148) or stay advisory indefinitely.

## Recommended follow-up (not yet a task)

The failure mode that produced this whole cycle was **shipping CI without
running it**. Recommend adding:

1. `actionlint` (or `rhysd/actionlint` action) as a required job — catches
   invalid workflow syntax and bad `needs:`/matrix references.
2. A `workflow_dispatch` smoke job that runs `make lint && make test` on the
   same runner image, so a green local run is meaningful.

Suggest tracking as `TASK-153 — CI self-validation gate`.

## Handover Note

CI is green as of the verification above, with the caveat that GitHub's own
runner was not observed executing it (no API access to Actions run logs from
here). The equivalent commands were executed locally on a fresh clone with no
`.venv`, which is the same starting condition as a `ubuntu-latest` runner.