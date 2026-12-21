from app.ml.grouping import MATCH_THRESHOLD, ExistingGroup, Sig, group_signatures
from app.ml.normalize import make_signature, normalize_message


def sig(message: str, exc: str | None = None, count: int = 1) -> Sig:
    s = make_signature(message, exc)
    return Sig(s.fingerprint, s.exception_type, s.normalized, count)


# ---------- normalisation ----------
def test_dynamic_values_replaced():
    n = normalize_message("Request 3f2504e0-4f89-11d3-9a0c-0305e82c3301 from 10.1.2.3:8080 at 2024-05-01 12:00:00 took 1500ms")
    assert "<UUID>" in n and "<IP>" in n and "<TS>" in n and "<NUM>ms" in n
    assert "10.1" not in n and "2024" not in n


def test_quoted_values_paths_and_hex():
    n = normalize_message("User 'alice' failed reading /var/log/app/data.json id 0xDEADBEEF")
    assert "alice" not in n and "<FILE>" in n and "<HEX>" in n


def test_http_status_codes_preserved_but_other_numbers_replaced():
    assert normalize_message("Upstream returned status 503 after 3 retries") == "Upstream returned status 503 after <NUM> retries"


def test_request_id_pairs_are_dropped_from_signature():
    a = make_signature("Database connection failed for host db-01 request_id=req-aaaa1111", None)
    b = make_signature("Database connection failed for host db-02 request_id=req-bbbb2222 trace_id=abc12345", None)
    assert a.normalized == "Database connection failed for host db-<NUM>"
    assert a.fingerprint == b.fingerprint


def test_only_first_line_is_used():
    assert normalize_message("Boom 1\nsecond line 2") == "Boom <NUM>"


def test_fingerprint_stable_and_discriminating():
    a = make_signature("Database connection failed for host db-01", None)
    b = make_signature("Database connection failed for host db-02", None)
    c = make_signature("Database connection failed for host db-01", "OperationalError")
    d = make_signature("Cache miss storm for key 7", None)
    assert a.fingerprint == b.fingerprint
    assert a.fingerprint != c.fingerprint  # exception type is part of identity
    assert a.fingerprint != d.fingerprint
    assert a.fingerprint == make_signature("Database connection failed for host db-01", None).fingerprint


# ---------- grouping ----------
def test_spec_example_groups_together():
    sigs = [sig(f"Database connection failed for host db-0{i}") for i in (1, 2, 3)]
    # all three normalise to one fingerprint -> a single signature
    assert len({s.fingerprint for s in sigs}) == 1


def test_messages_differing_by_one_word_cluster():
    # Real hostnames are not digits, so normalisation alone cannot merge them; similarity must.
    sigs = [
        sig("Database connection failed for host db-primary", count=30),
        sig("Database connection failed for host db-replica", count=5),
        sig("Database connection failed for host db-analytics", count=2),
    ]
    assert len({s.fingerprint for s in sigs}) == 3
    clusters = group_signatures(sigs).new_clusters
    assert len(clusters) == 1
    assert clusters[0].representative.count == 30  # most frequent signature represents the group
    assert len(clusters[0].members) == 3
    assert all(v >= 0.5 for v in clusters[0].similarity.values())


def test_extra_trailing_context_clusters():
    sigs = [
        sig("Failed to send email to user: SMTP connection timed out"),
        sig("Failed to send email to user: SMTP connection timed out after retries"),
    ]
    assert len(group_signatures(sigs).new_clusters) == 1


def test_shared_prefix_alone_does_not_group():
    sigs = [
        sig("Failed to load user profile from cache"),
        sig("Failed to load invoice template from disk"),
        sig("Failed to load plugin manifest from registry"),
    ]
    assert len(group_signatures(sigs).new_clusters) == 3


def test_unrelated_errors_sharing_a_word_are_not_grouped():
    sigs = [
        sig("Connection refused by upstream server"),
        sig("Connection pool exhausted waiting for client"),
        sig("Failed to connect to payment gateway"),
        sig("Failed to parse config file for payment"),
    ]
    assert len(group_signatures(sigs).new_clusters) == 4


def test_different_exception_types_never_merge():
    sigs = [sig("Operation failed for resource 5", "TimeoutError"), sig("Operation failed for resource 6 now", "ValueError")]
    assert len(group_signatures(sigs).new_clusters) == 2


def test_member_similarity_guard_splits_weak_chain():
    # A~B and B~C may be linked by DBSCAN, but A and C are far apart; the guard must not keep a
    # member whose similarity to the representative is below the minimum.
    a = sig("disk write failed on volume alpha beta gamma delta", count=10)
    b = sig("disk write failed on volume alpha beta epsilon zeta eta", count=1)
    c = sig("volume epsilon zeta eta theta iota kappa lambda mu", count=1)
    for cl in group_signatures([a, b, c]).new_clusters:
        for fp, s in cl.similarity.items():
            assert s >= 0.55 or fp == cl.representative.fingerprint


def test_cross_upload_exact_fingerprint_match():
    s = sig("Database connection failed for host db-09")
    existing = [ExistingGroup(group_id="g1", exception_type=None, normalized=s.normalized, member_fingerprints={s.fingerprint})]
    result = group_signatures([sig("Database connection failed for host db-77")], existing)
    assert result.to_existing[s.fingerprint] == ("g1", 1.0)
    assert result.new_clusters == []


def test_cross_upload_similar_variant_joins_existing_group():
    base = sig("Database connection failed for host db-primary")
    existing = [ExistingGroup("g1", None, base.normalized, {base.fingerprint})]
    variant = sig("Database connection failed for host db-replica")
    result = group_signatures([variant], existing)
    assert result.to_existing[variant.fingerprint][0] == "g1"
    assert result.to_existing[variant.fingerprint][1] >= MATCH_THRESHOLD
    assert result.new_clusters == []


def test_unrelated_error_does_not_join_existing_group():
    base = sig("Payment gateway timeout after 3000ms for order 1234")
    existing = [ExistingGroup("g1", None, base.normalized, {base.fingerprint})]
    other = sig("Disk quota exceeded on volume data")
    result = group_signatures([other], existing)
    assert result.to_existing == {} and len(result.new_clusters) == 1


def test_empty_vocabulary_does_not_crash():
    result = group_signatures([sig("12345 67890"), sig("111 222 333")])
    assert result.new_clusters  # falls back to singleton groups


def test_shared_tokens_are_clean_words():
    from app.ml.grouping import shared_tokens

    toks = shared_tokens([sig("Database connection failed for host db-primary"), sig("Database connection failed for host db-replica")])
    assert "database" in toks and "connection" in toks
    assert all(t.isalnum() for t in toks)  # no dangling "db-" fragments
