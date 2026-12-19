"""Drive the running UI (http://localhost:8000) and save full-flow screenshots for the report."""
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent.parent / "reports" / "screenshots"
DATA = Path(__file__).resolve().parent.parent / "data"

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1500, "height": 1000})
    pg.goto("http://localhost:8000"); pg.wait_for_timeout(1500)
    pg.screenshot(path=OUT / "01_home_knowledge_base.png")

    pg.set_input_files("#files", [str(DATA / "images/mauna_loa_co2.png"), str(DATA / "txt/IPCC_AR6_WGI_press_release.txt")])
    pg.click("#uploadBtn"); pg.wait_for_timeout(6000)
    pg.screenshot(path=OUT / "02_bulk_upload.png")

    def ask(q, name, retries=2):
        pg.fill("#retries", str(retries)); pg.evaluate(f"document.querySelector('#retries').dispatchEvent(new Event('input'))")
        pg.fill("#q", q); pg.click("#ask")
        pg.wait_for_function("!document.querySelector('#ask').disabled", timeout=60000)
        pg.wait_for_timeout(500)
        pg.screenshot(path=OUT / name)

    ask("How much have solar and wind costs fallen since 2010?", "03_answer_high_confidence.png")
    ask("ghg cuts needed for 1.5", "04_query_rewrite_triggered.png", 3)
    ask("Who will win the football world cup?", "05_out_of_domain_fallback.png", 2)
    pg.click("#summaryBtn"); pg.wait_for_timeout(500)
    pg.screenshot(path=OUT / "06_audit_summary.png")
    b.close()
