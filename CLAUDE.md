# Kaufland Leták Analyzátor – CLAUDE.md

## O projektu
Webová aplikace pro automatické stahování a analýzu akčních letáků Kaufland z mojeletaky.cz.
Stahuje první stranu každého letáku jako PNG, analyzuje ji přes Tesseract OCR a ukládá výsledky do log.txt.

## Spuštění
```
spustit.bat          # dvojklik, nebo:
cd app
python -m uvicorn main:app --port 8000
```
Aplikace běží na http://localhost:8000

## Struktura projektu
```
AKCE/
├── CLAUDE.md
├── README.md
├── spustit.bat
├── app/
│   ├── main.py          – FastAPI server, API endpointy, startup hook
│   ├── scraper.py       – Playwright scraper (mojeletaky.cz → PNG)
│   ├── analyzer.py      – Tesseract OCR analýza, zápis do log.txt
│   ├── Download/        – stažené letáky jako PNG (název = datum + název letáku)
│   ├── log.txt          – výsledky analýz (append, strukturovaný text)
│   └── static/
│       └── index.html   – SPA frontend (vanilla JS, tmavý theme)
└── Skills/
    └── Download/
        ├── Stahni-letak.md     – skill: stahování letáků
        └── analyzuj-letak.md   – skill: analýza letáku
```

## Klíčové soubory a jejich zodpovědnosti

### scraper.py
- `fetch_leaflet_list()` – Playwright, parsuje karty `<article>` na mojeletaky.cz/akcni-letaky/kaufland
- `parse_card_text()` – extrahuje název a datum z textu karty (formát: "17.06 - 23.06")
- `download_leaflet_image()` – stahuje `image01.webp` přímo z app.mojeletaky.cz přes httpx, konvertuje na PNG přes Pillow; fallback = screenshot
- `check_and_download_new_leaflets()` – porovnává stažené vs. online, stahuje chybějící
- Filtr URL: pouze `/akcni-letaky/kaufland/` linky na mojeletaky.cz

### analyzer.py
- `analyze_leaflet()` – načte PNG, preprocessing (grayscale, 2× upscale, kontrast), spustí Tesseract `ces+eng`, `--psm 4`
- `extract_prices_from_text()` – regex na formáty `49,90` / `149,-`; filtr slev 2–80%, ceny 0.50–9999 Kč
- `save_to_log()` – append do log.txt s hlavičkou letáku a tabulkou produktů
- `load_log()` – parsuje log.txt zpět na strukturovaná data pro API
- Tesseract cesta: `C:\Program Files\Tesseract-OCR\tesseract.exe`, jazyk: `ces+eng`

### main.py (FastAPI)
- `GET /` – index.html
- `GET /api/leaflets` – seznam PNG v Download/
- `GET /api/leaflets/{name}/image` – vrátí PNG soubor
- `POST /api/check-new` – spustí scraper na pozadí (BackgroundTask)
- `POST /api/analyze/{name}` – OCR analýza + uložení do log.txt
- `GET /api/log` – strukturovaný log jako JSON
- `GET /api/log/raw` – surový obsah log.txt
- `GET /api/status` – stav běžící úlohy
- `startup_event` – automaticky spustí check_and_download při startu serveru

## Závislosti (pip)
```
fastapi, uvicorn, playwright, pillow, pytesseract, httpx, aiofiles, beautifulsoup4
```
Playwright browser: `python -m playwright install chromium`
Tesseract OCR: nainstalován v `C:\Program Files\Tesseract-OCR\`, jazyk `ces` stažen ručně.

## Omezení a známé problémy
- OCR přesnost: Tesseract špatně čte dekorativní/grafické ceny v letácích; spolehlivěji funguje na textovém obsahu (oděvy, drogerie) než na potravinových akcích
- `(=1 l 1,87)` → OCR čte jako `1111,87` – filtrováno omezením slevy max 80%
- `image01.webp` má rozlišení ~1061×1500 px – postačující, ale ne ideální pro OCR
- Názvy letáků závisí na textu karty na mojeletaky.cz – při změně struktury stránky upravit `parse_card_text()` v scraper.py

## Jak přidat nový zdroj letáků
1. Přidat nový scraper (nová funkce v scraper.py nebo nový soubor)
2. Zachovat konvenci názvů souborů: `DD.MM - DD.MM Název.png`
3. Registrovat nový endpoint v main.py pokud je potřeba oddělená logika
