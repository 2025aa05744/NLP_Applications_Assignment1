"""Recreate the curated corpus in ./data from public sources (IPCC, IEA, Wikimedia Commons / NOAA / NASA charts)."""
import re
from html.parser import HTMLParser
from pathlib import Path

import requests

D = Path(__file__).resolve().parent.parent / "data"
UA = {"User-Agent": "Mozilla/5.0 (research bot)"}
PDFS = {
    "pdf_long/IPCC_AR6_SYR_SPM.pdf": "https://www.ipcc.ch/report/ar6/syr/downloads/report/IPCC_AR6_SYR_SPM.pdf",
    "pdf_long/IEA_NetZero_2050_summary.pdf": "https://iea.blob.core.windows.net/assets/deebef5d-0c34-4539-9d0c-10b13d840027/NetZeroby2050-ARoadmapfortheGlobalEnergySector_CORR.pdf",
    "pdf_short/IPCC_AR6_WGIII_Energy_FactSheet.pdf": "https://www.ipcc.ch/report/ar6/wg3/downloads/outreach/IPCC_AR6_WGIII_FactSheet_Energy.pdf",
}
PAGES = {
    "txt/IPCC_AR6_WGI_press_release.txt": "https://www.ipcc.ch/2021/08/09/ar6-wg1-20210809-pr/",
    "txt/IPCC_AR6_WGII_press_release.txt": "https://www.ipcc.ch/2022/02/28/pr-wgii-ar6/",
    "txt/IPCC_AR6_WGIII_press_release.txt": "https://www.ipcc.ch/2022/04/04/ipcc-ar6-wgiii-pressrelease/",
}
IMAGES = {
    "images/global_temperature_anomaly.png": "Global_Temperature_Anomaly.svg",
    "images/mauna_loa_co2.png": "Mauna_Loa_CO2_monthly_mean_concentration.svg",
    "images/global_carbon_emissions_by_type.png": "Global_Carbon_Emission_by_Type.png",
}


class _P(HTMLParser):
    def __init__(s):
        super().__init__(); s.o = []; s.skip = 0
    def handle_starttag(s, t, a):
        s.skip += t in ("script", "style", "nav", "header", "footer")
    def handle_endtag(s, t):
        s.skip -= t in ("script", "style", "nav", "header", "footer")
        if t in ("p", "h1", "h2", "h3", "li"): s.o.append("\n\n")
    def handle_data(s, d):
        if not s.skip: s.o.append(d)


def html_to_text(html):
    p = _P(); p.feed(html)
    t = re.sub(r"[ \t]+", " ", "".join(p.o))
    return re.sub(r"\n\s*\n+", "\n\n", t).strip()


for rel, url in PDFS.items():
    f = D / rel; f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(requests.get(url, headers=UA, timeout=180).content); print("saved", rel)
for rel, url in PAGES.items():
    f = D / rel; f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(html_to_text(requests.get(url, headers=UA, timeout=60).text)); print("saved", rel)
for rel, name in IMAGES.items():
    f = D / rel; f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(requests.get(f"https://commons.wikimedia.org/wiki/Special:FilePath/{name}?width=1000", headers=UA, timeout=60).content)
    print("saved", rel)
