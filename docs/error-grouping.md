# Error grouping

TraceGuard groups warning/error/critical log records into *error groups*. Grouping runs on **unique
signatures**, not individual log lines, so cost scales with the number of distinct errors rather than
the number of lines.

## Pipeline

1. **Normalise** (`app/ml/normalize.py`). The first line of the message is rewritten with typed
   placeholders: timestamps `<TS>`, UUIDs `<UUID>`, IPs `<IP>`, file paths `<FILE>`, hex values
   `<HEX>`, prefixed ids (`req-…`, `session-…`) `<ID>`, quoted values `<STR>`, and numbers `<NUM>`
   (including the numeric suffix of names such as `db-01` → `db-<NUM>`).
   `request_id=…` / `trace_id=…` pairs are dropped: they are metadata, already stored in their own
   fields. HTTP-style codes directly after words like *status* or *returned* are kept (a 502 and a 404
   are different errors).
2. **Fingerprint.** `sha1(lower(exception_type) | lower(normalized_message))[:16]`. It is stable across
   uploads, so identical logical errors map to the same group without any ML.
3. **Existing-group match.** Signatures whose fingerprint is already known to a group in the project
   join it directly. Otherwise they are compared with each existing group's representative using TF-IDF
   cosine similarity (same exception type only) and join the best match at ≥ 0.60.
4. **Cluster the rest.** Remaining signatures are vectorised with scikit-learn `TfidfVectorizer`
   (unigrams + bigrams, sublinear TF; placeholders removed and CamelCase split first), then clustered
   per exception type with `DBSCAN(eps=0.40, min_samples=1, metric="precomputed")` on cosine distance,
   i.e. two signatures are linked at similarity ≥ 0.60.
5. **Verify.** DBSCAN with `min_samples=1` is single-linkage, so it can chain A–B–C while A and C are
   dissimilar. Every member must be at least 0.50 similar to its cluster's representative (the most
   frequent signature); members below that are split into their own groups.

The "Why these errors are grouped" view is populated from what is stored: the representative's
normalised message, member signatures with their similarity scores, shared words and the thresholds.

## Threshold choices

The thresholds (0.60 link / 0.60 join / 0.50 member) were chosen empirically against the repository's
sample logs and a set of hand-written cases in `tests/test_grouping.py`:

| Case | Similarity range observed |
|---|---|
| Same error, one differing word (`db-primary` / `db-replica`) | ≈ 0.66 |
| Unrelated messages that share words (`Failed to load …` × 3) | ≈ 0.30 or lower |

There is a margin between these, but it is **not validated on production-scale data**. For stricter
grouping, lower `DBSCAN_EPS` and raise `MATCH_THRESHOLD` in `app/ml/grouping.py`.

## Limitations

- **Exception type is a hard boundary.** The same failure reported as `TimeoutError` by one service
  and with no exception type by another becomes two groups (visible with the sample Python and JSON
  logs). This protects against merging unrelated errors but costs recall.
- **Wording variants can split.** `timeout` vs `timed out`, or a long appended suffix, can fall below
  the threshold. There is no stemming or synonym handling.
- **IDF is fitted per batch** (existing representatives + new signatures). On very small batches
  the weight of a single differing word is high, so similarity scores are noisier.
- **Normalisation is regex-based.** Dynamic values in unusual shapes (for example free-text names
  that are not quoted) are not masked and produce separate signatures.
- **Scale cap.** More than 4000 unique signatures of one exception type in one upload: the overflow
  is not clustered and becomes one group per signature.
- Severity of a group is the highest severity seen among its records. Records with no parsed
  timestamp are counted but excluded from time-based trends.
