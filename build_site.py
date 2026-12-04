#!/usr/bin/env python3
"""cikti/ppf_firmalar.csv -> docs/data.js (sadece isim, ilçe, puan, harita linki; telefon yayınlanmaz)."""
import csv
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
rows = list(csv.DictReader(open(os.path.join(HERE, "cikti", "ppf_firmalar.csv"), encoding="utf-8-sig")))
out = []
for r in rows:
    if r["oncelik"] == "düşük":
        continue
    out.append({
        "ad": r["isim"], "ilce": r["ilce"] or "Diğer", "il": r["il"] or "Ankara",
        "puan": float(r["puan"]) if r["puan"] else None,
        "yorum": int(r["yorum_sayisi"]) if r["yorum_sayisi"] else 0,
        "skor": int(r["ppf_skor"]), "harita": r["harita_linki"],
    })
out.sort(key=lambda x: -x["skor"])
os.makedirs(os.path.join(HERE, "docs"), exist_ok=True)
with open(os.path.join(HERE, "docs", "data.js"), "w", encoding="utf-8") as f:
    f.write("window.FIRMALAR = " + json.dumps(out, ensure_ascii=False) + ";\n")
print(len(out), "firma -> docs/data.js")
