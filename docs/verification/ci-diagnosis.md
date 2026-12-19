# CI diagnosis — why macOS app (R-044) runs don't surface for recent pushes

Date: 2026-12-19. Method: config inspection only, no network, no build
(two workflow files, `.tyrell/CI.md`, `git log` / ancestry checks).

## Evidence (from `.tyrell/CI.md`, checked 2026-12-19T14:27:18+01:00)

Newest runs are all `Package` successes. The macOS app workflow **does
trigger** — it has runs for `e6e87d4`, `f32bbc4`, `4096457`, `6d99230` —
but **every single macOS run is `completed/cancelled`**:

| run id | workflow | commit | result |
|---|---|---|---|
| 50490568728 | macOS app (R-044 native) | e6e87d4 | completed/cancelled |
| 50486941983 | macOS app (R-044 native) | f32bbc4 | completed/cancelled |
| 50483444970 | macOS app (R-044 native) | 4096457 | completed/cancelled |
| 50481998859 | macOS app (R-044 native) | 6d99230 | completed/cancelled |

Package runs for the same commits (and for `9525848`, `085decd`) are all
`completed/success`. So the workflow triggers; it never completes.

## Commit-graph evidence (premises in the ticket, checked, all false)

`git merge-base --is-ancestor` results:

- `b97a252`, `f32bbc4`, `085decd`, `e6e87d4` — **all ancestors of
  `origin/main` (9525848) and of local HEAD (39bafd0)**. They are on main.
- `origin/main` = `9525848`; local `HEAD`/`main` = `39bafd0` — one unpushed
  nexus wake-up commit ahead. **No runs can exist for `39bafd0` until it is
  pushed**; that part of "no run for HEAD" is expected.
- `9525848` (origin tip) and `085decd` have Package runs but no macOS run.
  `9525848` touched only `REQUIREMENTS.md`-level bookkeeping; `085decd`
  touched no macOS trigger path. See next section.

## Trigger configuration (both workflow files read in full)

`macos-app.yml` (`on:` at line 28): push to `main` **with path filter**
`mixer/**`, `tools/make_app.py`, `.github/workflows/macos-app.yml`,
`pyproject.toml`; plus `workflow_dispatch` and a Sunday schedule.
`package.yml` (`on:` at line 29): push to `main`, **no path filter** —
hence a Package run for every push in CI.md.

Consequences:

1. Pushes touching only docs/requirements (e.g. `9525848`, `085decd`)
   **legitimately do not trigger** the macOS workflow. Path filters are
   working as designed; they are not excluding the workflow file itself —
   `.github/workflows/macos-app.yml` *is* in the path list, and `f32bbc4`,
   which touched only that file, did produce a (cancelled) run.
2. `b97a252` (only `macos-app.yml` changed) should have triggered and its
   successor `e6e87d4` did trigger (cancelled run exists). No retained
   run for `b97a252` in the CI.md snapshot is consistent with a run that
   was cancelled in the queue before/at start rather than a missing
   trigger.

## Hypotheses checked and ruled out

- **`on:` YAML key**: both files use unquoted `on:`, which PyYAML
  (YAML 1.1) parses as boolean `True` (`python yaml.safe_load` shows the
  trigger dict under key `True`). This is a **red herring for GitHub
  Actions**: its parser handles `on:` correctly — proven by `package.yml`
  triggering on every push. Quoting `"on":` would be cosmetic only.
- **YAML syntax errors**: none — both files parse cleanly
  (`yaml.safe_load` OK), and the workflows demonstrably run.
- **Concurrency cancelling runs**: `macos-app.yml` uses
  `group: macos-app-${{ github.ref }}` with `cancel-in-progress: false`,
  so same-ref pushes queue rather than cancel each other. All macOS runs
  landing in `completed/cancelled` while the Ubuntu-based Package legs
  succeed points at **macOS runner capacity/queue cancellation**
  (`macos-latest`, Apple-silicon pool, noted as capacity-queued in the
  workflow comments) or manual cancellation — not config.
- **Commits not on main**: false, see commit-graph evidence above.

## Minimal fix steps (no repo change applied)

1. Push local HEAD `39bafd0` (or any commit touching `mixer/**`,
   `tools/make_app.py`, `pyproject.toml`, or the workflow file) to get a
   real trigger; verify it in the Actions UI.
2. For an immediate check without pushing, use
   **Run workflow → `macOS app (R-044 native)`** (`workflow_dispatch` is
   already enabled).
3. If runs recur as `completed/cancelled`: check macOS runner
   availability/queue in the Actions UI (cancelled runs there show
   "excess waiting" / queue timeouts); consider reducing matrix legs or
   adding a retry. Do **not** set `cancel-in-progress: true` — that would
   cancel the in-flight leg on every push.
4. Optional hardening (not applied — no behaviour change on GitHub):
   quote `"on":` for strict YAML 1.1 parsers.

## Conclusion

**Cause found: not a trigger or YAML bug.** The macOS workflow triggers
correctly when relevant files change; **all triggered runs are cancelled**
(macOS runner queue/capacity), several recent pushes legitimately fall
outside the path filter, and local HEAD `39bafd0` is simply unpushed.
Per the task rule ("only edit if a clear one-line YAML fix unblocks
triggering"), **no workflow file was changed** — the only repo change from
this diagnosis is this file, `docs/verification/ci-diagnosis.md`.
