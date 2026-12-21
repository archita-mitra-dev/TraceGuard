"""Error grouping: exact-fingerprint match, then TF-IDF + cosine + DBSCAN clustering.

Pure functions only (no database access) so the algorithm is easy to test.

Pipeline for a batch of *unique signatures* (not raw log lines):
 1. Signatures whose fingerprint is already known to an existing group join it directly.
 2. Remaining signatures are compared (TF-IDF cosine) with existing group representatives of the
    same exception type; a match above ``MATCH_THRESHOLD`` joins that group.
 3. Everything else is clustered per exception type with DBSCAN on cosine distance.
 4. A verification pass splits out any cluster member whose similarity to the cluster
    representative is below ``MIN_MEMBER_SIMILARITY`` (guards against single-linkage chaining).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np
from sklearn.cluster import DBSCAN
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.ml.normalize import text_for_vectorizer

DBSCAN_EPS = 0.40  # cosine distance, i.e. similarity >= 0.60 links two signatures
MATCH_THRESHOLD = 0.60  # same similarity bar as clustering (1 - DBSCAN_EPS) to join an existing group
MIN_MEMBER_SIMILARITY = 0.50  # every member must be this similar to its cluster representative
MAX_CLUSTER_SIGNATURES = 4000  # per exception-type bucket; overflow stays ungrouped (own groups)


_WORD_RE = re.compile(r"[a-z][a-z0-9]+")


@dataclass
class Sig:
    fingerprint: str
    exception_type: str | None
    normalized: str
    count: int = 1

    @property
    def text(self) -> str:
        return text_for_vectorizer(self.exception_type, self.normalized)

    @property
    def bucket(self) -> str:
        return (self.exception_type or "").lower()


@dataclass
class ExistingGroup:
    group_id: object
    exception_type: str | None
    normalized: str
    member_fingerprints: set[str] = field(default_factory=set)

    @property
    def text(self) -> str:
        return text_for_vectorizer(self.exception_type, self.normalized)

    @property
    def bucket(self) -> str:
        return (self.exception_type or "").lower()


@dataclass
class NewCluster:
    representative: Sig
    members: list[Sig]
    similarity: dict[str, float]  # fingerprint -> similarity to representative


@dataclass
class GroupingResult:
    to_existing: dict[str, tuple[object, float]]  # fingerprint -> (group_id, similarity)
    new_clusters: list[NewCluster]


def _vectorizer() -> TfidfVectorizer:
    return TfidfVectorizer(token_pattern=r"[a-z][a-z0-9]+", sublinear_tf=True, ngram_range=(1, 2), min_df=1)


def shared_tokens(sigs: list[Sig]) -> list[str]:
    """Words present in every member's normalised message (the common extracted pattern)."""
    if not sigs:
        return []
    token_sets = [set(_WORD_RE.findall(s.text)) for s in sigs]
    common = set.intersection(*token_sets)
    first_order = _WORD_RE.findall(sigs[0].text)
    seen: list[str] = []
    for tok in first_order:
        if tok in common and tok not in seen:
            seen.append(tok)
    return seen


def group_signatures(sigs: list[Sig], existing: list[ExistingGroup] | None = None) -> GroupingResult:
    existing = existing or []
    fp_to_group = {fp: g.group_id for g in existing for fp in g.member_fingerprints}
    to_existing: dict[str, tuple[object, float]] = {}
    novel: list[Sig] = []
    for s in sigs:
        if s.fingerprint in fp_to_group:
            to_existing[s.fingerprint] = (fp_to_group[s.fingerprint], 1.0)
        else:
            novel.append(s)
    if not novel:
        return GroupingResult(to_existing, [])

    corpus = [g.text for g in existing] + [s.text for s in novel]
    try:
        vec = _vectorizer().fit(corpus)
        x_novel = vec.transform([s.text for s in novel])
        x_exist = vec.transform([g.text for g in existing]) if existing else None
    except ValueError:  # empty vocabulary (messages made only of placeholders)
        return GroupingResult(to_existing, [_singleton(s) for s in novel])

    remaining: list[int] = []
    if x_exist is not None:
        sims = cosine_similarity(x_novel, x_exist)
        for i, s in enumerate(novel):
            best_j, best = -1, 0.0
            for j, g in enumerate(existing):
                if g.bucket == s.bucket and sims[i, j] > best:
                    best_j, best = j, float(sims[i, j])
            if best_j >= 0 and best >= MATCH_THRESHOLD:
                to_existing[s.fingerprint] = (existing[best_j].group_id, round(best, 3))
            else:
                remaining.append(i)
    else:
        remaining = list(range(len(novel)))

    buckets: dict[str, list[int]] = {}
    for i in remaining:
        buckets.setdefault(novel[i].bucket, []).append(i)

    clusters: list[NewCluster] = []
    for idxs in buckets.values():
        clusters.extend(_cluster_bucket([novel[i] for i in idxs], x_novel[idxs]))
    return GroupingResult(to_existing, clusters)


def _singleton(s: Sig) -> NewCluster:
    return NewCluster(representative=s, members=[s], similarity={s.fingerprint: 1.0})


def _cluster_bucket(sigs: list[Sig], x) -> list[NewCluster]:
    if len(sigs) == 1:
        return [_singleton(sigs[0])]
    if len(sigs) > MAX_CLUSTER_SIGNATURES:
        head = _cluster_bucket(sigs[:MAX_CLUSTER_SIGNATURES], x[:MAX_CLUSTER_SIGNATURES])
        return head + [_singleton(s) for s in sigs[MAX_CLUSTER_SIGNATURES:]]

    sim = cosine_similarity(x)
    dist = np.clip(1.0 - sim, 0.0, 2.0)
    labels = DBSCAN(eps=DBSCAN_EPS, min_samples=1, metric="precomputed").fit_predict(dist)

    out: list[NewCluster] = []
    for label in sorted(set(labels.tolist())):
        members = [i for i, lab in enumerate(labels) if lab == label]
        rep = max(members, key=lambda i: (sigs[i].count, sigs[i].fingerprint))
        kept, split = [], []
        for i in members:
            (kept if i == rep or sim[i, rep] >= MIN_MEMBER_SIMILARITY else split).append(i)
        out.append(
            NewCluster(
                representative=sigs[rep],
                members=[sigs[i] for i in kept],
                similarity={sigs[i].fingerprint: round(float(sim[i, rep]), 3) for i in kept},
            )
        )
        out.extend(_singleton(sigs[i]) for i in split)
    return out
