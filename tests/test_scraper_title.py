from depop_reseller.scraper.depop_scraper import infer_listing_title


def test_infer_title_prefers_link_title() -> None:
    assert infer_listing_title("Nike Air Max", "noise") == "Nike Air Max"


def test_infer_title_from_card_blob() -> None:
    blob = "Vintage cotton pants uncuffed\n$70.00\nL\n3 likes"
    t = infer_listing_title(None, blob)
    assert t is not None
    assert "cotton" in t.lower()
