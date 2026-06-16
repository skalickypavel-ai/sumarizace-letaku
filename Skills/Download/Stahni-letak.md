---
name: stahovani letaku
description: Ze stránky https://mojeletaky.cz/akcni-letaky/kaufland stahuje aktuální letáky Kaufland jako PNG do složky app/Download
context: fork
---

## Implementace
Logika je v `app/scraper.py`. Spouští se automaticky při startu serveru i přes API endpoint.

## Instrukce pro ruční spuštění
1. Spusť aplikaci přes `spustit.bat` nebo `python -m uvicorn main:app --port 8000`
2. Otevři http://localhost:8000 a klikni na **Zkontrolovat nové letáky**
3. Nebo zavolej přímo: `POST http://localhost:8000/api/check-new`

## Co se stáhne
- Zdroj: https://mojeletaky.cz/akcni-letaky/kaufland
- Scraper najde všechny karty `<article>` s odkazem `/akcni-letaky/kaufland/...`
- Z textu karty extrahuje **datum** (formát `17.06 - 23.06`) a **název letáku** (např. `Spotřební zboží`)
- Název souboru: `{datum} {název}.png` → `17.06 - 23.06 Spotřební zboží.png`
- Ukládá se do: `app/Download/`

## Deduplikace
- Před stažením se porovná seznam souborů v `Download/` s online letáky
- Leták se stáhne jen pokud soubor se stejným názvem (bez přípony) ještě neexistuje

## Technické detaily
- Playwright (Chromium, headless) načte stránku a počká na `networkidle`
- Obrázek první strany se stahuje přímo z `https://app.mojeletaky.cz/{id}/image01.webp`
- Konverze WEBP → PNG přes Pillow
- Fallback: pokud přímý URL selže, pořídí se screenshot stránky
