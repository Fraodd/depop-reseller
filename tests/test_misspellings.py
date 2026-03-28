from depop_reseller.processing.misspellings import expand_keyword_variants, variants_for_token


def test_variants_for_token_not_empty() -> None:
    v = variants_for_token("nike")
    assert "nike" not in v
    assert len(v) > 0


def test_expand_keyword_respects_cap() -> None:
    out = expand_keyword_variants("test", include_original=True, max_total=3)
    assert len(out) <= 3
    assert out[0] == "test"
