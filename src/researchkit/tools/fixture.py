"""Offline search and fetch over the fixture corpus. Deterministic, no network."""

from __future__ import annotations

import math
from collections import Counter
from typing import Any

from pydantic import BaseModel, ConfigDict

from researchkit.core.registry import FETCHERS, SEARCH
from researchkit.core.schemas import Page, SearchHit
from researchkit.core.text import content_tokens, sentences
from researchkit.tools.corpus import load_corpus


class FixtureParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str = "data/fixtures"


class FixtureSearch:
    """TF-IDF over whole pages; the snippet is the best-matching sentence."""

    def __init__(self, path: str) -> None:
        self.pages = load_corpus(path)
        self._tf = {
            url: Counter(content_tokens(p.title + " " + p.text)) for url, p in self.pages.items()
        }
        df = Counter(tok for tf in self._tf.values() for tok in tf)
        n = len(self.pages)
        self._idf = {tok: math.log(1 + n / count) for tok, count in df.items()}

    async def search(self, query: str, k: int) -> list[SearchHit]:
        q = set(content_tokens(query))
        scored = []
        for url, tf in self._tf.items():
            score = sum((1 + math.log(tf[t])) * self._idf[t] for t in q if tf[t])
            if score > 0:
                scored.append((score, url))
        scored.sort(key=lambda s: (-s[0], s[1]))
        return [self._hit(url, score, q) for score, url in scored[:k]]

    def _hit(self, url: str, score: float, q: set[str]) -> SearchHit:
        page = self.pages[url]
        best = max(sentences(page.text), key=lambda s: len(q & set(content_tokens(s))), default="")
        return SearchHit(url=url, title=page.title, snippet=best, score=round(score, 4))


class FixtureFetcher:
    def __init__(self, path: str) -> None:
        self.pages = load_corpus(path)

    async def fetch(self, url: str) -> Page:
        page = self.pages.get(url)
        return page if page else Page(url=url, error="not found in fixture corpus")


@SEARCH.register("fixture", params=FixtureParams)
def _search(params: FixtureParams, **_: Any) -> FixtureSearch:
    return FixtureSearch(params.path)


@FETCHERS.register("fixture", params=FixtureParams)
def _fetcher(params: FixtureParams, **_: Any) -> FixtureFetcher:
    return FixtureFetcher(params.path)
