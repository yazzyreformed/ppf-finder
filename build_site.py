#!/usr/bin/env python3
"""cikti/ppf_firmalar.csv -> docs/data.js (sadece isim, ilçe, puan, harita linki; telefon yayınlanmaz)."""
import csv
import json
import os
import re

ANKARA = {"Akyurt","Altındağ","Ayaş","Bala","Beypazarı","Çamlıdere","Çankaya","Çubuk","Elmadağ","Etimesgut","Evren","Gölbaşı","Güdül","Haymana","Kahramankazan","Kalecik","Keçiören","Kızılcahamam","Mamak","Nallıhan","Polatlı","Pursaklar","Sincan","Şereflikoçhisar","Yenimahalle"}

HERE = os.path.dirname(os.path.abspath(__file__))
rows = list(csv.DictReader(open(os.path.join(HERE, "cikti", "ppf_firmalar.csv"), encoding="utf-8-sig")))
out = []
for r in rows:
    if r["oncelik"] == "düşük":
        continue
    ilce = r["ilce"] if r["ilce"] in ANKARA else ("Altındağ" if r["ilce"].endswith("Altındağ") else "Diğer")
    out.append({
        "ad": re.sub(r"\s+", " ", r["isim"]).strip(), "ilce": ilce, "il": r["il"] or "Ankara",
        "puan": float(r["puan"]) if r["puan"] else None,
        "yorum": int(r["yorum_sayisi"]) if r["yorum_sayisi"] else 0,
        "skor": int(r["ppf_skor"]), "harita": r["harita_linki"],
    })
out.sort(key=lambda x: -x["skor"])
os.makedirs(os.path.join(HERE, "docs"), exist_ok=True)
with open(os.path.join(HERE, "docs", "data.js"), "w", encoding="utf-8") as f:
    f.write("window.FIRMALAR = " + json.dumps(out, ensure_ascii=False) + ";\n")
print(len(out), "firma -> docs/data.js")
