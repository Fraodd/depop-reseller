import io

from depop_reseller.processing.export_csv import DEAL_FIELDNAMES, write_deals_csv


def test_write_deals_csv_header_and_rows() -> None:
    deals = [
        {
            "listing_id": "1",
            "title": "Test",
            "url": "https://example.com/p/1",
            "price_cents": 1000,
            "estimated_cents": 2000.0,
            "profit_cents": 100,
            "roi_percent": 5.5,
            "score": 80.0,
            "confidence": 0.7,
            "likes": 3,
            "brand": "X",
        }
    ]
    buf = io.StringIO()
    write_deals_csv(deals, buf)
    out = buf.getvalue()
    assert DEAL_FIELDNAMES[0] in out
    assert "1000" in out
    assert "Test" in out


def test_write_deals_csv_empty() -> None:
    buf = io.StringIO()
    write_deals_csv([], buf)
    assert "listing_id" in buf.getvalue()
