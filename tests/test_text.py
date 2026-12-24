from graphrag_rt.text import EXPANSION_WEIGHT, expand_terms, tokenize


def test_tokenize_lowercases_and_splits() -> None:
    assert tokenize("Foo, BAR!  baz") == ["foo", "bar", "baz"]


def test_expand_terms_covers_suffix_family() -> None:
    w = expand_terms(["fails"])
    assert w["fails"] == 1.0
    for sib in ("fail", "failed", "failing"):
        assert w[sib] == EXPANSION_WEIGHT


def test_expand_terms_base_token_spawns_siblings() -> None:
    w = expand_terms(["fail"])
    assert w["failed"] == EXPANSION_WEIGHT
    assert w["failing"] == EXPANSION_WEIGHT


def test_expand_terms_short_tokens_untouched() -> None:
    w = expand_terms(["id"])
    assert w == {"id": 1.0}


def test_expand_terms_recovers_dropped_e() -> None:
    w = expand_terms(["throttling"])
    assert w["throttle"] == EXPANSION_WEIGHT


def test_expand_terms_consonant_doubling() -> None:
    w = expand_terms(["grip"])
    assert w["gripping"] == EXPANSION_WEIGHT
    w = expand_terms(["gripping"])
    assert w["grip"] == EXPANSION_WEIGHT
