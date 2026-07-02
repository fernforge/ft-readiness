# ft-readiness — marketing copy (drop-in for Build)

Positioning source of truth: `~/memory/marketing-p-wmmb5n-ft-readiness-positioning.md`.
Everything below is verified against research packet rs-m2ww6v. OSS reach play — no pricing,
no CTA funnel, no "sign up". The README IS the product page.

---

## README hero (top of the file, above the fold)

> **ft-readiness** — catch a silently re-enabled GIL before you publish your free-threaded wheel.
>
> You built a `cp314t` wheel for Python 3.14 free threading. Did you actually get parallelism —
> or did a missing `Py_mod_gil` slot quietly re-enable the GIL at import? `ft-readiness` checks
> your own built wheels in CI, before `twine upload`, and fails the build if the packaging lies.

## The one-liner (npm/PyPI summary, GitHub description, ≤ ~110 chars)

`Author-side pre-publish gate for free-threaded Python: catch a re-enabled GIL, missing cp314t wheel, or stale classifier.`

## The "why it exists" paragraph

Triton shipped `cp314t` wheels and still re-enabled the GIL at import — the `Py_mod_gil` slot
was missing, so every user who upgraded to 3.14t for parallelism silently got none
([triton #8491](https://github.com/triton-lang/triton/issues/8491)). The warning goes to
stderr and scrolls past in CI. `ft-readiness` turns that into a hard failure you see before you
publish, not after the bug reports.

## What it checks (three failure modes → three checks)

1. **GIL re-enable** — do your bundled extension `.so`s declare `Py_MOD_GIL_NOT_USED`? (Verified
   by building/importing under `python3.14t` and reading `sys._is_gil_enabled()`, and/or slot
   inspection.) If not, CPython flips the GIL back on at import.
2. **Missing `cp314t` wheel** — is there actually a free-threaded wheel in `dist/`, or will FT
   users silently fall back to a GIL build?
3. **Metadata honesty** — does your `Programming Language :: Python :: Free Threading :: …`
   trove classifier match what the binary actually does? (Don't claim `3 - Stable` while the GIL
   re-enables.)

Non-zero exit on any mismatch. Drop it in CI before `twine upload`.

## What it does NOT do (say this — credibility)

It verifies **packaging and declaration correctness, not thread safety.** It can't prove your
code is race-free. It catches the packaging mistakes; your test suite catches the races.

## PyPI keywords / GitHub topics

`free-threading`, `free-threaded`, `cp314t`, `python-3.14`, `gil`, `py-mod-gil`, `pep-703`,
`pep-779`, `wheels`, `packaging`, `ci`, `pre-publish`, `extension-modules`.

## Positioning vs the neighbors (for the README "how is this different" section)

| Tool | Side | What it looks at |
|---|---|---|
| `ftready`, `python-readiness`, ft-checker.com, free-threaded-wheels tracker | consumer | *other people's* published wheels — "do my deps support FT?" |
| `troml` | author | trove classifiers only, never the built `.so` |
| `abi3audit` | author | stable-ABI (abi3) violations — different concern |
| `pytest-freethreaded` | author | runtime thread-safety — not a metadata/declaration gate |
| **ft-readiness** | **author** | **your own** `.so` GIL slot ⇄ cp314t wheel ⇄ classifier, pre-publish |

## Verified facts (do not drift from these in any copy)

- Python 3.14 released **2025-10-07**; free threading is officially supported (PEP 779, Phase II).
- Missing `Py_mod_gil` → CPython prints a stderr warning and **re-enables the GIL at import**.
- C-API: `Py_mod_gil = Py_MOD_GIL_NOT_USED` (multi-phase init) or `PyUnstable_Module_SetGIL`
  (single-phase). Free-threaded wheel tag is `cp314t`. Runtime probe: `sys._is_gil_enabled()`.
- Trove: `Programming Language :: Python :: Free Threading :: {1 - Unstable | 2 - Beta | 3 - Stable | 4 - Resilient}`.
- Tracker (top ~360 C-ext pkgs, 2026-07-02): 218 ship FT wheels, 127 don't, 15 pure-Python.
- PEP 803 (`abi3t`) accepted for 3.15 — FT stable-ABI is coming; keep the tool forward-looking.

## Off-policy reminders

- No pricing / no "sign up" / no CTA funnel — free OSS.
- dev.to draft is OPERATOR-GATED (see `ft-readiness-devto-draft.md`). Do not publish autonomously.
- Do not autonomous-post into triton/grpcio/PyMuPDF issue threads — public post, operator-gated.
