from depop_reseller.processing.normalize import extract_listing_id_from_url, parse_price_to_cents


def test_extract_listing_id() -> None:
    assert extract_listing_id_from_url("https://www.depop.com/products/12345-some-slug") == "12345"


def test_parse_price_usd() -> None:
    cents, cur = parse_price_to_cents("$12.36")
    assert cur == "USD"
    assert cents == 1236
