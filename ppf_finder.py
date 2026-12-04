#!/usr/bin/env python3
"""PPF uygulama merkezi bulucu (Google Places API New, sadece standart kütüphane).

Örnekler:
  python3 ppf_finder.py --il Ankara --ilce Yenimahalle
  python3 ppf_finder.py --il Ankara --tum-ilceler
  python3 ppf_finder.py --tum-iller
Çıktı: cikti/ppf_firmalar.csv (Excel'de açılır, tekrar çalıştırınca kaldığı yerden devam eder)
"""
import argparse
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "cikti")
OUT_FILE = os.path.join(OUT_DIR, "ppf_firmalar.csv")
DONE_FILE = os.path.join(OUT_DIR, "tamamlanan_aramalar.txt")

SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"
DETAIL_URL = "https://places.googleapis.com/v1/places/{}"

# Pro alanları (aylık 5.000 istek ücretsiz): telefon/web YOK
SEARCH_MASK = ",".join(f"places.{f}" for f in [
    "id", "displayName", "formattedAddress", "rating", "userRatingCount",
    "businessStatus", "googleMapsUri",
])
# Enterprise alanları (aylık 1.000 istek ücretsiz): sadece uygun adaylar için
DETAIL_MASK = "nationalPhoneNumber,websiteUri"

# PPF'e özgü sorgular (bir yerin bunlarda çıkması güçlü kanıt)
SPECIFIC_QUERIES = ["ppf", "ppf kaplama", "boya koruma filmi", "şeffaf koruma filmi",
                    "stek ppf", "xpel ppf", "llumar ppf", "suntek ppf", "shark ppf"]
# Genel sorgular (adında PPF yazmayan atölyeleri yakalamak için)
GENERIC_QUERIES = ["araç kaplama", "seramik kaplama", "detailing", "oto kuaför",
                   "cam filmi", "oto yıkama kaplama"]
QUERIES = SPECIFIC_QUERIES + GENERIC_QUERIES
WEB_KEYWORDS = ["ppf", "boya koruma filmi", "paint protection", "şeffaf koruma",
                "stek", "xpel", "llumar", "suntek", "tpu film"]
SOCIAL = ["instagram.com", "facebook.com", "wa.me", "linktr.ee"]

STRONG = ["ppf", "boya koruma", "paint protection", "seramik kaplama", "nano seramik"]
BRANDS = ["stek", "llumar", "xpel", "shark", "suntek", "hexis", "gyeon", "nova zone",
          "3m", "ultimate", "kpmf", "avery", "carbon", "folio", "foliyo"]
WEAK = ["kaplama", "wrap", "detailing", "detaylı", "cam filmi", "film", "garage", "garaj",
        "oto kuaför", "koruma"]

IL_LISTESI = [
    "Adana", "Adıyaman", "Afyonkarahisar", "Ağrı", "Aksaray", "Amasya", "Ankara", "Antalya",
    "Ardahan", "Artvin", "Aydın", "Balıkesir", "Bartın", "Batman", "Bayburt", "Bilecik",
    "Bingöl", "Bitlis", "Bolu", "Burdur", "Bursa", "Çanakkale", "Çankırı", "Çorum",
    "Denizli", "Diyarbakır", "Düzce", "Edirne", "Elazığ", "Erzincan", "Erzurum",
    "Eskişehir", "Gaziantep", "Giresun", "Gümüşhane", "Hakkari", "Hatay", "Iğdır",
    "Isparta", "İstanbul", "İzmir", "Kahramanmaraş", "Karabük", "Karaman", "Kars",
    "Kastamonu", "Kayseri", "Kırıkkale", "Kırklareli", "Kırşehir", "Kilis", "Kocaeli",
    "Konya", "Kütahya", "Malatya", "Manisa", "Mardin", "Mersin", "Muğla", "Muş",
    "Nevşehir", "Niğde", "Ordu", "Osmaniye", "Rize", "Sakarya", "Samsun", "Siirt",
    "Sinop", "Sivas", "Şanlıurfa", "Şırnak", "Tekirdağ", "Tokat", "Trabzon", "Tunceli",
    "Uşak", "Van", "Yalova", "Yozgat", "Zonguldak",
]

ILCELER = {
    "Ankara": [
        "Akyurt", "Altındağ", "Ayaş", "Bala", "Beypazarı", "Çamlıdere", "Çankaya", "Çubuk",
        "Elmadağ", "Etimesgut", "Evren", "Gölbaşı", "Güdül", "Haymana", "Kahramankazan",
        "Kalecik", "Keçiören", "Kızılcahamam", "Mamak", "Nallıhan", "Polatlı", "Pursaklar",
        "Sincan", "Şereflikoçhisar", "Yenimahalle",
    ],
}

COLUMNS = ["place_id", "isim", "il", "ilce", "adres", "telefon", "web", "puan",
           "yorum_sayisi", "web_ppf", "ppf_skor", "oncelik", "bulunan_sorgular", "harita_linki"]


def load_key():
    key = os.environ.get("GOOGLE_API_KEY")
    if not key:
        env = os.path.join(HERE, ".env")
        if os.path.exists(env):
            for line in open(env, encoding="utf-8"):
                if line.startswith("GOOGLE_API_KEY="):
                    key = line.split("=", 1)[1].strip()
    if not key:
        sys.exit("GOOGLE_API_KEY bulunamadı (.env dosyasına yaz).")
    return key


class Client:
    def __init__(self, key, max_requests):
        self.key = key
        self.max_requests = max_requests
        self.count = 0

    def _call(self, url, body, mask, method="POST"):
        if self.count >= self.max_requests:
            raise SystemExit(f"\nİstek limiti ({self.max_requests}) doldu, durduruldu. "
                             "Tekrar çalıştırınca kaldığı yerden devam eder.")
        self.count += 1
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers={
            "Content-Type": "application/json",
            "X-Goog-Api-Key": self.key,
            "X-Goog-FieldMask": mask,
        })
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    return json.loads(r.read().decode())
            except urllib.error.HTTPError as e:
                msg = e.read().decode(errors="replace")
                if e.code in (429, 500, 503) and attempt < 2:
                    time.sleep(2 * (attempt + 1))
                    continue
                sys.exit(f"API hatası {e.code}: {msg[:400]}")
            except urllib.error.URLError:
                time.sleep(2)
        sys.exit("Ağ hatası, tekrar dene.")

    def search(self, query, max_pages=3):
        results, token = [], None
        for _ in range(max_pages):
            body = {"textQuery": query, "languageCode": "tr", "regionCode": "TR", "pageSize": 20}
            if token:
                body["pageToken"] = token
            data = self._call(SEARCH_URL, body, SEARCH_MASK + ",nextPageToken")
            results += data.get("places", [])
            token = data.get("nextPageToken")
            if not token:
                break
            time.sleep(0.3)
        return results

    def details(self, place_id):
        return self._call(DETAIL_URL.format(place_id), None, DETAIL_MASK, method="GET")


def score(name, hit_queries):
    n = name.replace("İ", "i").replace("I", "ı").lower()
    s = 0
    if any(k in n for k in STRONG):
        s += 3
    if any(k in n for k in BRANDS):
        s += 2
    if any(k in n for k in WEAK):
        s += 1
    spec = len([q for q in hit_queries if q in SPECIFIC_QUERIES])
    gen = len([q for q in hit_queries if q in GENERIC_QUERIES])
    s += min(spec, 3)
    if gen >= 2:
        s += 1
    return s


def priority(s):
    return "yüksek" if s >= 4 else "orta" if s >= 2 else "düşük"


def load_existing():
    rows = {}
    if os.path.exists(OUT_FILE):
        with open(OUT_FILE, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                rows[r["place_id"]] = r
    return rows


def save(rows):
    os.makedirs(OUT_DIR, exist_ok=True)
    ordered = sorted(rows.values(), key=lambda r: (-int(r["ppf_skor"] or 0), r["il"], r["ilce"]))
    with open(OUT_FILE, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(ordered)


def load_done():
    if os.path.exists(DONE_FILE):
        return set(open(DONE_FILE, encoding="utf-8").read().splitlines())
    return set()


def mark_done(tag):
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(DONE_FILE, "a", encoding="utf-8") as f:
        f.write(tag + "\n")


def split_il_ilce(address):
    # Türkiye adres formatı: "... 06370 Yenimahalle/Ankara"
    tail = address.rsplit(" ", 1)[-1] if address else ""
    if "/" in tail:
        ilce, il = tail.split("/", 1)
        return il, ilce
    return "", ""


def scan_location(client, il, ilce, rows, min_score):
    place = f"{ilce} {il}" if ilce else il
    found = {}
    for q in QUERIES:
        for p in client.search(f"{q} {place}"):
            if p.get("businessStatus") == "CLOSED_PERMANENTLY":
                continue
            pid = p["id"]
            d = found.setdefault(pid, {"p": p, "q": set()})
            d["q"].add(q)
    new = 0
    for pid, d in found.items():
        p = d["p"]
        name = p.get("displayName", {}).get("text", "")
        s = score(name, d["q"])
        if pid in rows:
            old = rows[pid]
            qs = set(filter(None, old["bulunan_sorgular"].split("|"))) | d["q"]
            old["bulunan_sorgular"] = "|".join(sorted(qs))
            old["ppf_skor"] = score(name, qs) + (3 if old.get("web_ppf") == "evet" else 0)
            old["oncelik"] = priority(int(old["ppf_skor"]))
            continue
        if s < min_score:
            continue
        addr = p.get("formattedAddress", "")
        a_il, a_ilce = split_il_ilce(addr)
        rows[pid] = {
            "place_id": pid, "isim": name, "il": a_il or il, "ilce": a_ilce or ilce,
            "adres": addr, "telefon": "", "web": "",
            "puan": p.get("rating", ""), "yorum_sayisi": p.get("userRatingCount", ""), "web_ppf": "",
            "ppf_skor": s, "oncelik": priority(s),
            "bulunan_sorgular": "|".join(sorted(d["q"])), "harita_linki": p.get("googleMapsUri", ""),
        }
        new += 1
    return len(found), new


def check_web(url):
    """Sitenin ana sayfasında PPF kanıtı var mı: evet / hayır / sosyal / erisilemedi."""
    if any(d in url for d in SOCIAL):
        return "sosyal"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as r:
            html = r.read(400_000).decode("utf-8", errors="ignore")
    except Exception:
        return "erisilemedi"
    t = html.replace("İ", "i").replace("I", "ı").lower()
    return "evet" if any(k in t for k in WEB_KEYWORDS) else "hayir"


def fill_web(rows):
    todo = [r for r in rows.values()
            if r["web"].startswith("http") and not r["web_ppf"]]
    print(f"Web sitesi kontrolü: {len(todo)} site")
    for i, r in enumerate(todo, 1):
        r["web_ppf"] = check_web(r["web"])
        if r["web_ppf"] == "evet":
            r["ppf_skor"] = int(r["ppf_skor"]) + 3
            r["oncelik"] = priority(int(r["ppf_skor"]))
    save(rows)


def fill_details(client, rows, min_score):
    todo = [r for r in rows.values()
            if not r["telefon"] and not r["web"] and int(r["ppf_skor"]) >= min_score]
    print(f"Telefon/web çekilecek: {len(todo)} firma")
    for i, r in enumerate(todo, 1):
        d = client.details(r["place_id"])
        r["telefon"] = d.get("nationalPhoneNumber", "") or "-"
        r["web"] = d.get("websiteUri", "") or "-"
        if i % 20 == 0:
            save(rows)
    save(rows)
    fill_web(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--il")
    ap.add_argument("--ilce")
    ap.add_argument("--tum-ilceler", action="store_true", help="İlin tüm ilçelerini tara (Ankara tanımlı)")
    ap.add_argument("--tum-iller", action="store_true", help="81 ili il bazında tara")
    ap.add_argument("--min-skor", type=int, default=1, help="Listeye alınacak en düşük PPF skoru")
    ap.add_argument("--detay-min-skor", type=int, default=2, help="Telefon/web çekilecek en düşük skor")
    ap.add_argument("--detay-yok", action="store_true", help="Telefon/web çekme (tamamen ücretsiz kalır)")
    ap.add_argument("--max-istek", type=int, default=800, help="Bu çalıştırmada en fazla API isteği")
    a = ap.parse_args()

    targets = []  # (il, ilce)
    if a.tum_iller:
        targets = [(il, None) for il in IL_LISTESI]
    elif a.il and a.ilce:
        targets = [(a.il, a.ilce)]
    elif a.il and a.tum_ilceler:
        if a.il not in ILCELER:
            sys.exit(f"{a.il} için ilçe listesi tanımlı değil.")
        targets = [(a.il, i) for i in ILCELER[a.il]]
    elif a.il:
        targets = [(a.il, None)]
    else:
        ap.error("--il, --tum-iller veya --il/--ilce ver")

    client = Client(load_key(), a.max_istek)
    rows, done = load_existing(), load_done()
    for il, ilce in targets:
        tag = f"{il}/{ilce or '*'}"
        if tag in done:
            continue
        seen, new = scan_location(client, il, ilce, rows, a.min_skor)
        save(rows)
        mark_done(tag)
        print(f"{tag:35s} bulunan={seen:3d} yeni={new:3d} toplam={len(rows)} istek={client.count}")
    if not a.detay_yok:
        fill_details(client, rows, a.detay_min_skor)
    print(f"\nBitti. {len(rows)} firma -> {OUT_FILE} (istek: {client.count})")


if __name__ == "__main__":
    main()
