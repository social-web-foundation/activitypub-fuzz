"""Identifier generation tests."""

import activitypub_fuzz.ids as ids


def test_https_url_patterns():
    rng = ids.make_rng(42)
    urls = {ids.identifier(rng, "note", 1) for _ in range(400)}
    https = [u for u in urls if u.startswith("https://")]
    assert https, urls
    assert any("/user/" in u for u in urls)
    assert any(
        u.split("//", 1)[1].split("/", 1)[0] in ids.EXAMPLE_DOMAINS for u in https
    )


def test_scheme_mix():
    rng = ids.make_rng(7)
    urls = [ids.identifier(rng, "event", i) for i in range(400)]
    assert any(u.startswith("did:") for u in urls)
    assert any(u.startswith("urn:uuid:") for u in urls)
    assert any(u.startswith("tag:") for u in urls)
    assert any(u.startswith("https://") for u in urls)


def test_ulid_shape():
    rng = ids.make_rng(1)
    value = ids.ulid(rng)
    assert len(value) == 26
    assert all(c in ids.CROCKFORD for c in value)


def test_nanoid_shape():
    rng = ids.make_rng(2)
    value = ids.nanoid(rng)
    assert len(value) == 21


def test_identifier_deterministic_with_same_rng_state():
    a = ids.make_rng(99)
    b = ids.make_rng(99)
    seq_a = [ids.identifier(a, "note", i) for i in range(50)]
    seq_b = [ids.identifier(b, "note", i) for i in range(50)]
    assert seq_a == seq_b
