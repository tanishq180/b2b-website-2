"""Render the Flask/Jinja website into static files for GitHub Pages.

GitHub Pages cannot run the Flask server, so pages are rendered at build time
and catalog interactions use a JSON product file in the browser.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
BASE_PATH = "/b2b-website-2/"

sys.path.insert(0, str(ROOT / "backend"))
from app import app, load_products  # noqa: E402


def static_html(html: str) -> str:
    """Adjust Flask root-relative URLs for this repository's Pages subpath."""
    html = html.replace("/download/catalog-pdf", "/static/docs/SUNKA_Battery_Catalogue.pdf")
    # Prefix root-relative links and resources, leaving external URLs untouched.
    html = re.sub(
        r'((?:href|src|action)=[\"\'])/(?!/)',
        lambda match: match.group(1) + BASE_PATH,
        html,
        flags=re.IGNORECASE,
    )
    # SVG use references and inline style URLs also point to root-relative assets.
    html = html.replace('href="/static/', 'href="' + BASE_PATH + 'static/')
    html = html.replace("url('/static/", "url('" + BASE_PATH + "static/")
    html = html.replace('url("/static/', 'url("' + BASE_PATH + 'static/')
    html = html.replace('url(/static/', 'url(' + BASE_PATH + 'static/')
    html = html.replace("fetch('/api/rfq'", "fetch('" + BASE_PATH + "api/rfq'")

    html = re.sub(r'/download/datasheet/([\w-]+)', r'/download/datasheet/\1.pdf', html)
    return html.replace("</head>", f'<script>window.SITE_BASE_PATH = "{BASE_PATH}";</script></head>')


def prepare_js():
    # The catalog and autocomplete use a JSON snapshot because Pages has no API server.
    js = (SITE / "static/js/main.js").read_text(encoding="utf-8")
    search_fetch = "fetch(`/api/products?q=${encodeURIComponent(q)}`)"
    js = js.replace(search_fetch, "fetch(`${window.SITE_BASE_PATH}products.json`)")
    js = js.replace(
        "        .then(data => {\n          if (data.status === 'success' && data.products.length > 0) {",
        "        .then(data => {\n          data.products = data.products.filter(p => [p.model, p.title, p.chemistry, ...(p.applications || [])].some(value => String(value || '').toLowerCase().includes(q.toLowerCase())));\n          if (data.status === 'success' && data.products.length > 0) {",
        1,
    )
    start = js.find("    fetch('/api/filter', {")
    if start != -1:
        end = js.find("      .catch(err => {", start)
        if end == -1:
            raise RuntimeError("Could not find the end of the catalog filter request")
        end = js.find("\n      });", end) + len("\n      });")
        replacement = '''    fetch(`${window.SITE_BASE_PATH}products.json`)
      .then(res => res.json())
      .then(data => {
        const aliases = {
          'Solar & Energy Storage': ['Solar & Renewable Energy', 'Solar Lighting', 'Solar Power Systems'],
          'Fire & Security': ['Alarm & Security Systems', 'Alarms & Security Systems', 'Security & Alarm Systems', 'Security Equipment', 'Security Systems']
        };
        const filtered = data.products.filter(p => {
          const chemOK = !chemistry.length || chemistry.includes(p.chemistry_code) || chemistry.includes(p.chemistry);
          const voltageOK = !voltage.length || voltage.some(v => {
            const n = Number(v), pv = Number(p.voltage || 0);
            return (n === 4 && pv >= 3.5 && pv <= 4.5) || (n === 6 && pv >= 5 && pv <= 7) || (n === 12 && pv >= 11.5 && pv <= 13.5) || Math.abs(pv - n) < 0.5;
          });
          const capacityOK = !capacity.length || capacity.some(v => String(p.capacity_bucket || '') === v || `${p.capacity_ah}Ah` === v);
          const terminalOK = !terminal.length || terminal.includes(p.terminal_code);
          const apps = p.applications || [];
          const appOK = !applications.length || applications.some(a => [a, ...(aliases[a] || [])].some(name => apps.includes(name)));
          const q = search.toLowerCase();
          const searchOK = !q || [p.model, p.title, p.chemistry, ...(p.applications || [])].some(value => String(value || '').toLowerCase().includes(q));
          return chemOK && voltageOK && capacityOK && terminalOK && appOK && searchOK;
        });
        renderCatalogProducts(filtered);
        const countText = `Showing ${filtered.length} of ${data.products.length} Batteries`;
        if (resultCountEl) resultCountEl.textContent = countText;
        if (mobileCountEl) mobileCountEl.textContent = `${filtered.length} Models`;
      })
      .catch(err => console.error('Error loading static catalog data:', err));'''
        js = js[:start] + replacement + js[end:]
    js = js.replace('href="/product/${p.id}"', 'href="${window.SITE_BASE_PATH}product/${p.id}/"')
    js = re.sub(r'// Background sync to local Flask backend.*?catch \(_\) \{\}', '', js, flags=re.S)
    js = js.replace("'/static/", "'" + BASE_PATH + "static/")
    (SITE / "static/js/main.js").write_text(js, encoding="utf-8")

def write_page(client, route: str, destination: Path) -> None:
    response = client.get(route)
    if response.status_code != 200:
        raise RuntimeError(f"Rendering {route} failed: HTTP {response.status_code}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(static_html(response.get_data(as_text=True)), encoding="utf-8")


def main() -> None:
    if SITE.exists():
        shutil.rmtree(SITE)
    SITE.mkdir(parents=True)
    shutil.copytree(ROOT / "frontend/static", SITE / "static")

    prepare_js()
    (SITE / "download/datasheet").mkdir(parents=True)
    # The production catalog PDF is included with the static assets when present.
    client = app.test_client()
    pages = {
        "/": SITE / "index.html",
        "/catalog": SITE / "catalog/index.html",
        "/contact": SITE / "contact/index.html",
        "/about": SITE / "about/index.html",
    }
    for route, destination in pages.items():
        write_page(client, route, destination)

    products = load_products()
    for product in products:
        product_id = product["id"]
        pdf = client.get(f"/download/datasheet/{product_id}")
        if pdf.status_code != 200 or not pdf.data.startswith(b"%PDF"):
            raise RuntimeError(f"Missing datasheet for {product_id}")
        (SITE / "download/datasheet" / f"{product_id}.pdf").write_bytes(pdf.data)
        write_page(client, f"/product/{product_id}", SITE / "product" / product_id / "index.html")

    # Provide the read-only product data used by the static catalog/search.
    def prefix_asset_urls(value):
        if isinstance(value, dict):
            return {key: prefix_asset_urls(item) for key, item in value.items()}
        if isinstance(value, list):
            return [prefix_asset_urls(item) for item in value]
        if isinstance(value, str) and value.startswith("/static/"):
            return BASE_PATH.rstrip("/") + value
        return value

    data = {"status": "success", "count": len(products), "products": prefix_asset_urls(products)}
    (SITE / "products.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    # Friendly fallback for unknown URLs on the static host.
    (SITE / "404.html").write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Page not found</title>'
        '<link rel="stylesheet" href="' + BASE_PATH + 'static/css/styles.css"><main class="container" style="padding:5rem 1rem;text-align:center">'
        '<h1>Page not found</h1><p>The page you requested could not be found.</p><a class="btn btn-accent" href="' + BASE_PATH + '">Return home</a></main></html>',
        encoding="utf-8",
    )
    print(f"Built {len(products) + len(pages)} static pages into {SITE}")


if __name__ == "__main__":
    main()
