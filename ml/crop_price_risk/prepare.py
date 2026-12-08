"""SUG-71 data step: the Bangladesh monthly producer prices of 8 crops out of the FAOSTAT bulk file.

Source: FAO. 2026. FAOSTAT: Producer Prices. Bulk file Prices_E_All_Data_(Normalized).zip from
https://bulks-faostat.fao.org/production/ (accessed 8 December 2026). Licence: CC-BY-4.0.
Usage (the unzipped CSV is untrusted input, kept outside the repo):
    ..\\price_risk\\.venv\\Scripts\\python.exe -I prepare.py <path to Prices_E_All_Data_(Normalized).csv>
Writes data/faostat_producer_prices_bgd.csv (crop, year, month, price_lcu_per_tonne, flag) and prints its sha256.
"""
from __future__ import annotations

import csv
import hashlib
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent / "data" / "faostat_producer_prices_bgd.csv"
BANGLADESH, PRICE_LCU, ANNUAL = "16", "5530", "7021"
CROPS = {  # FAOSTAT item -> our key
    "Potatoes": "potato", "Onions and shallots, dry (excluding dehydrated)": "onion", "Wheat": "wheat",
    "Maize (corn)": "maize", "Lentils, dry": "lentil", "Tomatoes": "tomato",
    "Chillies and peppers, green (Capsicum spp. and Pimenta spp.)": "green_chilli", "Green garlic": "garlic",
}
MONTHS = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August",
                                       "September", "October", "November", "December"], 1)}


def main(src: str) -> None:
    rows = []
    with open(src, encoding="latin-1", newline="") as f:
        for r in csv.DictReader(f):
            if (r["Area Code"] == BANGLADESH and r["Element Code"] == PRICE_LCU and r["Item"] in CROPS
                    and r["Months Code"] != ANNUAL and r["Months"] in MONTHS):
                value = float(r["Value"])
                assert value > 0, r
                rows.append((CROPS[r["Item"]], int(r["Year"]), MONTHS[r["Months"]], f"{value:.2f}", r["Flag"]))
    rows.sort()
    assert len({(c, y, m) for c, y, m, *_ in rows}) == len(rows), "duplicate crop-month"
    assert {r[0] for r in rows} == set(CROPS.values()), "a crop is missing"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["crop", "year", "month", "price_lcu_per_tonne", "flag"])
        w.writerows(rows)
    print(len(rows), "rows ->", OUT.name, hashlib.sha256(OUT.read_bytes()).hexdigest())


if __name__ == "__main__":
    main(sys.argv[1])
