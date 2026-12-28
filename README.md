# Python imports on GitHub

How many different repositories import a Python module? A project that imports NumPy in ten files counts once for NumPy and contributes ten files. A project can count toward several modules.

[Dashboard](https://recite.github.io/user/) · [Method](https://recite.github.io/user/methodology.html) · [Download counts](data/library_counts.csv)

## Most frequently recorded imports

<!-- rankings:start -->

Latest scan date 2026-12-01. The denominator is 70,011 distinct repositories. Of these, 8,200 have no historical import records and an unknown scan outcome.

| Rank | Import name | Repositories | Share of repositories | Files |
|---:|:---|---:|---:|---:|
| 1 | `numpy` | 26,042 | 37.20% | 64,058 |
| 2 | `matplotlib` | 11,779 | 16.82% | 20,842 |
| 3 | `pandas` | 9,895 | 14.13% | 19,299 |
| 4 | `requests` | 7,010 | 10.01% | 9,938 |
| 5 | `torch` | 6,941 | 9.91% | 20,833 |
| 6 | `cv2` | 6,931 | 9.90% | 14,001 |
| 7 | `setuptools` | 6,891 | 9.84% | 7,208 |
| 8 | `sklearn` | 6,283 | 8.97% | 10,921 |
| 9 | `scipy` | 5,980 | 8.54% | 9,590 |
| 10 | `PIL` | 5,926 | 8.46% | 8,890 |

<!-- rankings:end -->

The share measures a recorded import among the repositories in the roster. Repositories with no surviving records stay in the denominator. Missing records may reflect scan failures, and a scan examines only a subset of files. Local modules and tests can contribute hits. Import names can also differ from package names, as with `PIL` and Pillow. These data cannot establish production use or a percentage for all GitHub repositories.

## Reproduce the results

Run from the repository root with Python 3.14. The build uses the standard library and makes no network requests.

```sh
make build
make check
make serve
```

Open [the local dashboard](http://localhost:8000/). The checks also use Node.js for the dashboard logic. Run `make ci-docker` for the JavaScript tests on the host and lint and Python checks in Docker. To exercise the site in a browser, install Python Playwright and Chromium, then run `make browser`.

- [Historical archive](data/imports.jsonl.tar.gz) contains import names, files and repository names. The [historical roster](data/processed_repos.txt) includes names for which no records survive. Both are frozen inputs. The historical [candidate list](data/repos.jsonl) covers only the last batch.
- The [monthly workflow](.github/workflows/count_imports.yml) appends scan outcomes to `data/scans.jsonl`. Each attempt records the selection, result and any parsed files. A failed attempt can be retried. Only scans with at least one parsed file extend the denominator.
- [Counting](scripts/count_libs.py) deduplicates repository names without regard to case and preserves the case of import names. It excludes invalid Python identifiers, keywords and names in Python 3.14's standard library. Repeated hits in the same file count once.
- [Publishing](scripts/generate_dashboard_data.py) writes the table above, the CSV and a [single dashboard snapshot](docs/data/dashboard.json). The CSV columns give the import name, distinct repository count, distinct repository/file count and rank by repository count. Equal counts share a rank.

The notebooks and BigQuery query in `scripts/` are historical experiments. They do not generate the published counts. The usage notebook retains its original output. The event query samples events and requires a language match from a separate sample on January 1, 2023. Neither provides an estimate of usage across GitHub.
