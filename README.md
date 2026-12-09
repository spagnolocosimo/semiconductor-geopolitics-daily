# Semiconductor Geopolitics Daily

Automated **primary-source document monitor** for The Semiconductor Newsletter. This is not independent verification of the financial impact of policy announcements.

## Install (replace your existing repository contents)

1. Extract this ZIP locally.
2. In `spagnolocosimo/semiconductor-geopolitics-daily`, **replace** existing files at the paths below. Remove obsolete duplicate workflows/scripts only if you previously uploaded v2 separately. Do not delete historical `docs/YYYY-MM-DD.md` editions.
3. Keep folder paths exactly as packaged. GitHub Desktop is the most reliable upload method.
4. Under **Settings → Actions → General**, grant **Read and write permissions**.
5. In **Actions**, manually run **Daily official-source monitor**.
6. After a successful run, inspect `docs/latest.md`, `docs/latest.json` and `docs/index.html`.
7. In **Actions**, run **Stage 2 evidence review queue** (also triggers after a successful Stage 1 workflow).
8. For GitHub Pages, choose branch `main`, folder `/docs` in **Settings → Pages**.

## Files

- `src/pipeline.py`: Federal Register retrieval, configurable official RSS feeds, filtering and reporting.
- `src/evidence_stage2.py`: editorial review queue; no false independent-verification claims.
- `config/sources.yml`: source feeds and keyword settings.
- `.github/workflows/daily.yml`: scheduled daily monitor at 07:15 UTC.
- `.github/workflows/evidence-review.yml`: Stage 2 after Stage 1.
- `tests/`: offline API-contract and HTML-rendering tests.
- `requirements.txt`: dependencies.

## Data quality

- The Federal Register is the only active source by default. Other official RSS sources require configuration and validation.
- A source URL and publication date establish traceability, **not independent corroboration**.
- No stock returns, earnings impacts, or news claims are fabricated.
- An API failure fails the workflow rather than publishing a false zero-news report.
- Stage 2 currently only accepts Federal Register URLs. If you enable other official RSS feeds, extend the allowlist in `src/evidence_stage2.py` deliberately.
- GitHub schedule times are UTC; GitHub may delay scheduled jobs.

## Local checks

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v
python src/pipeline.py
```

Python 3.12+. The unit tests use fixtures; live API retrieval must be validated by a GitHub Actions run.
