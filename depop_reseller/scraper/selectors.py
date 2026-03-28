"""
Centralized selectors and JS snippets for Depop.

Site markup changes frequently — adjust here only.
"""

# Primary wait: any product link visible
PRODUCT_LINK = 'a[href*="/products/"]'

# Fallback containers (optional future use)
LISTING_CARD = 'article, [data-testid*="product"], [class*="ProductCard"]'

# Extract minimal listing blobs from the live DOM (runs in browser)
EXTRACT_LISTINGS_JS = r"""
() => {
  const anchors = Array.from(document.querySelectorAll('a[href*="/products/"]'));
  const seen = new Set();
  const rows = [];
  for (const a of anchors) {
    const href = a.href || '';
    const m = href.match(/\/products\/(\d+)/i);
    if (!m) continue;
    const id = m[1];
    if (seen.has(id)) continue;
    seen.add(id);
    let card = a.closest('article');
    if (!card) card = a.closest('[data-testid]');
    if (!card) card = a.parentElement && a.parentElement.parentElement;
    const text = (card && card.innerText) ? card.innerText : (a.innerText || '');
    const title = (a.getAttribute('aria-label') || a.title || '').trim() || null;
    rows.push({ id, url: href.split('?')[0], title, blob: text.slice(0, 800) });
  }
  return rows;
}
"""
