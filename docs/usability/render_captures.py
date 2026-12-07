# Render CLI capture .txt files and the static report to PNG (screenshots only; no interaction, no Web Audio).
import html, pathlib
from playwright.sync_api import sync_playwright
D = pathlib.Path(__file__).resolve().parent
CAP = D / "captures"
def term_html(title, text):
    return ("<html><body style='margin:0;background:#1e1e1e'><pre style='color:#ddd;font:14px monospace;"
            "padding:16px;margin:0;white-space:pre-wrap;width:1100px'>"
            f"<b style='color:#7fd'>{html.escape(title)}</b>\n{html.escape(text)}</pre></body></html>")
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1140, "height": 600})
    for f in sorted(CAP.glob("*.txt")):
        pg.set_content(term_html(f.name, f.read_text()))
        pg.screenshot(path=str(CAP / (f.stem + ".png")), full_page=True)
    rep = CAP / "report.before.html"
    pg.set_viewport_size({"width": 1000, "height": 900})
    pg.goto(rep.as_uri()); pg.screenshot(path=str(CAP / "04_static_report.png"), full_page=True)
    b.close()
print("rendered")
