# ppf_finder

Google Places API ile PPF uygulama merkezlerini bulan script + topluluk sitesi prototipi.

- `ppf_finder.py` – tarama (`python3 ppf_finder.py --il Ankara --tum-ilceler`)
- `build_site.py` – CSV'den `docs/data.js` üretir
- `docs/` – statik site (`python3 -m http.server 8765 --directory docs`)
- API anahtarı `.env` dosyasında: `GOOGLE_API_KEY=...` (repoya girmez)
