# Data

## `fixtures/`

A small corpus about **Marrow Isle**, a fictional island written for this project. The offline baseline searches and "fetches" these pages instead of the web, so tests and CI need no network or API keys. All content is original and released under the repository's MIT license. Facts about Marrow Isle are invented; do not cite them as real.

Each file has front matter with the `url` the fixture tools serve it under (`.example` domains are reserved and never resolve) and a `title`.

## Live runs

Live configs search with Tavily and fetch real pages. Search results and fetched pages are cached under `.cache/`, which is git-ignored: Tavily's terms do not allow redistributing results.
