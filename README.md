# Kaufland Leták Analyzátor

## Spuštění
Dvojklikem spusť `spustit.bat`, nebo v terminálu:
```
cd app
python -m uvicorn main:app --port 8000
```
Pak otevři prohlížeč na **http://localhost:8000**

## Co aplikace dělá
1. Při startu automaticky zkontroluje nové letáky na mojeletaky.cz/akcni-letaky/kaufland
2. Stáhne chybějící letáky do složky `app/Download/`
3. Přes tlačítko **Analyzovat** extrahuje z první strany produkty a ceny (OCR)
4. Výsledky ukládá do `app/log.txt`

## Lepší analýza – Tesseract OCR (nepovinné)
Pro skutečné OCR (analýzu textu z obrázků) je potřeba nainstalovat Tesseract:
1. Stáhni instalátor z: https://github.com/UB-Mannheim/tesseract/wiki
2. Při instalaci zaškrtni **Czech language data**
3. Instaluj do výchozí složky (`C:\Program Files\Tesseract-OCR\`)

Bez Tesseractu aplikace zobrazuje ukázková data.

## Struktura
```
AKCE/
├── app/
│   ├── main.py        – FastAPI server
│   ├── scraper.py     – stahování letáků
│   ├── analyzer.py    – OCR analýza
│   ├── Download/      – stažené letáky (PNG)
│   ├── log.txt        – výsledky analýz
│   └── static/
│       └── index.html – webové rozhraní
└── spustit.bat        – spouštěcí skript
```
