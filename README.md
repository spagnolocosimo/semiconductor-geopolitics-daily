# Semiconductor Geopolitics | Daily Official-Source Monitor

A **daily GitHub Actions pipeline** for *The Semiconductor Newsletter*. It discovers recent first-party policy documents, checks source domains and publication dates, filters for semiconductor-related policy terms, and produces a Markdown edition, JSON feed and simple GitHub Pages site.

**Important editorial distinction:** An official-source link establishes provenance, not the correctness of a market interpretation. This project is an **automated document monitor**, not a fully verified, comprehensive geopolitical news service. No LLM generates unsupported facts. The default live source is the **US Federal Register API**. Expand coverage by adding tested official RSS feeds. Reuters/FT articles, stock prices and financial impact estimates are **not** included by default.

## Files

- `.github/workflows/daily.yml`: daily scheduler + manual run + commit.
- `src/pipeline.py`: retrieval, screening, report generation.
- `config/sources.yml`: keywords, lookback, optional official RSS sources.
- `tests/test_pipeline.py`: offline unit tests.
- `docs/`: GitHub Pages site, dated Markdown, JSON.
- `requirements.txt`: Python dependencies.

## Install on GitHub (no local terminal required)

1. Sign in to [GitHub](https://github.com/) and select **New repository**.
2. Name it `semiconductor-geopolitics-daily`, choose **Public**, and create it. If GitHub offers to add a README, leave that option off.
3. Download the ZIP provided with this project and unzip it. In the repository select **Add file → Upload files**. Upload the **contents** of the unzipped `semiconductor-geopolitics-daily` folder, keeping subfolders. **Note:** GitHub's web upload UI may not preserve nested folder structure reliably. If so, use GitHub Desktop (instructions below) or create each file via **Add file → Create new file**, entering paths such as `.github/workflows/daily.yml`.
4. Go to **Settings → Actions → General → Workflow permissions**, choose **Read and write permissions**, and save. (Organization policy may restrict this.)
5. Go to **Actions → Daily official-source monitor → Run workflow**. Open the run log; it should pass tests and write files to `docs/`.
6. Go to **Settings → Pages → Build and deployment**, choose **Deploy from a branch**, branch **main**, folder **/docs**, then save.
7. Your site should appear at `https://YOUR_USERNAME.github.io/semiconductor-geopolitics-daily/`. Replace `YOUR_USERNAME` with your GitHub username. GitHub Pages deployment may take a little time; check the Pages deployment status.
8. Review the generated `docs/latest.md`, follow source links, and **editorially approve** any material claims before republishing in the newsletter.

### More reliable upload via GitHub Desktop

1. Install [GitHub Desktop](https://desktop.github.com/).
2. Create or clone your new repository locally.
3. Copy the **contents** of the unzipped project into the repository folder, preserving `.github/workflows/`.
4. Commit all files and select **Push origin**. Then follow steps 4–8 above.

## Schedule and outputs

The workflow runs daily at **07:15 UTC**, which is **08:15 CET in winter** and **09:15 CEST in summer**. Scheduled Actions can be delayed or skipped by GitHub; inspect the Actions history. Manual execution is available with **Run workflow**.

Outputs:
- `docs/YYYY-MM-DD.md`: archived daily edition (overwrites that day's file on rerun).
- `docs/latest.md`: latest edition.
- `docs/latest.json`: machine-readable selected items and warnings.
- `docs/index.html`: mobile-friendly web page.

If all sources fail, the job **fails without overwriting reports**. If the source returns zero qualifying items, the report says so instead of inventing headlines. If some sources fail, the report flags incomplete coverage.

## Add more verified primary sources

Edit `config/sources.yml` and add **actual working RSS/Atom feeds from official publishers**. For example, if an agency publishes an RSS URL, add its real feed address and domain under `feeds`. Do not copy the example URL verbatim. The pipeline only accepts HTTPS feed links whose article hostname matches the configured agency domain. Test feeds using **Run workflow**.

Potential publishers to investigate: [US BIS](https://www.bis.gov/), [US Commerce](https://www.commerce.gov/), [Dutch Government](https://www.government.nl/), [European Commission](https://commission.europa.eu/), [Japan METI](https://www.meti.go.jp/english/), and [Taiwan MOEA](https://www.moea.gov.tw/). These are reference homepages, **not configured feeds**.

The Federal Register endpoint used is `https://www.federalregister.gov/api/v1/documents.json`. The query is intentionally narrow and can miss relevant documents; the Federal Register is US-only. RSS descriptions can be incomplete or change after publication.

## What is and isn't verified

**Automatically checked:** HTTPS first-party hostname, item publication date, deduplication, keyword relevance, and original source link presence.

**Not automatically checked:** accuracy of agency abstracts, actual policy implementation, independently corroborated news, article body, market impact, company exposure, causal stock-price effects, and comprehensiveness. A source's *claim* is not equivalent to independent confirmation.

**Editorial workflow:** Read the original document, verify effective status and scope, corroborate with company disclosures and reputable reporting, quantify exposure, then approve publication. The generated Markdown includes chart/table placeholders rather than fictional numbers.

## Run locally

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python src/pipeline.py
```

Requires Python 3.12+ and network access to retrieve live documents. The unit tests run offline. No API keys are needed for the default source.

## Troubleshooting

- **Workflow can't push:** enable Actions read/write permission, or check branch protection. Avoid force-push.
- **No stories:** zero matching official documents in the configured lookback is normal. Broaden vetted sources rather than fabricate news.
- **Network error:** check Actions logs, source API availability and rate limits. The workflow will fail closed if no usable source remains.
- **Pages 404:** verify Pages branch/folder, run status, and that `docs/index.html` was committed.

## Security and editorial policy

Do not add secrets to files. Keep third-party article text out of the repository unless licensed. Treat scraped descriptions as untrusted content. Do not equate domain allowlisting with fact-checking. Maintain human editorial review for external publication.
