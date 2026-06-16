---
name: analizovani letaku
description: Z PNG souboru letáku v app/Download analyzuje první stranu přes Tesseract OCR a ukládá výsledky do app/log.txt
context: fork
---

## Implementace
Logika je v `app/analyzer.py`. Spouští se přes webové rozhraní nebo API endpoint.

## Instrukce pro spuštění
1. Otevři http://localhost:8000
2. Na kartě letáku klikni na tlačítko **Analyzovat**
3. Nebo zavolej přímo: `POST http://localhost:8000/api/analyze/{název_letáku}`

## Co se analyzuje
- Vstup: PNG soubor z `app/Download/` (první strana letáku)
- Preprocessing: grayscale → 2× zvětšení → kontrast +2× → doostření
- OCR engine: Tesseract v5, jazyk `ces+eng`, `--psm 4` (předpokládá jeden sloupec textu)
- Hledaná data:
  - **Název produktu** – text před cenou na stejném nebo předchozím řádku
  - **Původní cena** – vyšší z nalezených cen v kontextovém okně
  - **Akční cena** – nižší z nalezených cen v kontextovém okně

## Formát ukládání do log.txt
```
============================================================
LETÁK: 17.06 - 23.06 Spotřební zboží
Datum analýzy: 2026-06-16T14:32:01
------------------------------------------------------------
Produkt                                  Původní cena   Akční cena
------------------------------------------------------------
Pantofle různé velikosti                       179.90       149.90
```
Záznamy se přidávají (append) – každý leták tvoří vlastní blok oddělený oddělovači.

## Omezení OCR
- Tesseract špatně čte ceny v dekorativních/grafických fontech (typické pro potravinové letáky)
- Lépe funguje na textovém obsahu: oděvy, drogerie, elektronika
- Filtr: sleva musí být 2–80 %, cena 0.50–9 999 Kč (filtruje OCR chyby)
- Pro výrazně lepší výsledky na potravinových letácích by bylo potřeba Claude Vision API
