"""
Scraper pro stahování letáků Kaufland z mojeletaky.cz
"""
import os
import re
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

DOWNLOAD_DIR = Path(__file__).parent / "Download"
SOURCE_URL = "https://mojeletaky.cz/akcni-letaky/kaufland"


def get_downloaded_leaflet_names() -> set[str]:
    """Vrátí set jmen již stažených letáků (bez přípony)."""
    return {f.stem for f in DOWNLOAD_DIR.iterdir() if f.is_file()} if DOWNLOAD_DIR.exists() else set()


def sanitize_filename(name: str) -> str:
    """Odstraní nepovolené znaky pro název souboru."""
    name = re.sub(r'[<>:"/\\|?*]', '', name)
    return name.strip()


def parse_card_text(text: str) -> tuple[str, str]:
    """
    Z textu karty extrahuje název letáku a datum.
    Vzor textu: "NOVÝ\nKaufland\nSpotřební zboží\nUŽ OD ZÍTŘKA!\n17.06 - 23.06\n10"
    """
    lines = [l.strip() for l in text.splitlines() if l.strip()]

    # Datum: formát DD.MM - DD.MM
    date_pattern = re.compile(r'\d{1,2}\.\d{2}\s*[-–]\s*\d{1,2}\.\d{2}')
    date = ""
    for line in lines:
        m = date_pattern.search(line)
        if m:
            date = m.group(0).strip()
            break

    # Název: první řádek, který není "Kaufland", datum, číslo, nebo promo text
    skip = {"kaufland", "nový", "nové", "nová", "posledni den", "poslední den",
            "už od zítřka", "uz od zitka", "od zítřka"}
    name = ""
    for line in lines:
        low = line.lower()
        if date_pattern.search(low):
            continue
        if low in skip or low.startswith("kaufland") or low.isdigit():
            continue
        if len(line) >= 3:
            name = line
            break

    return name or "Leták", date


async def fetch_leaflet_list() -> list[dict]:
    """Načte seznam aktuálních letáků ze stránky."""
    leaflets = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.goto(SOURCE_URL, wait_until="networkidle", timeout=30000)
        await page.wait_for_timeout(3000)

        cards = await page.query_selector_all("article")

        for card in cards:
            try:
                a = await card.query_selector("a")
                if not a:
                    continue
                href = await a.get_attribute("href")
                if not href:
                    continue
                if not href.startswith("http"):
                    href = "https://mojeletaky.cz" + href

                # Přeskoč externí a nerelevantní odkazy
                if "mojeletaky.cz" not in href:
                    continue
                if "/akcni-letaky/kaufland/" not in href:
                    continue

                text = await card.inner_text()
                name, date = parse_card_text(text)

                # Název souboru: "17.06 - 23.06 Spotřební zboží"
                filename = sanitize_filename(f"{date} {name}".strip() if date else name)
                leaflets.append({"title": name, "date": date, "url": href, "filename": filename})
            except Exception as e:
                print(f"  Chyba při zpracování karty: {e}")
                continue

        await browser.close()
    return leaflets


async def download_leaflet_image(url: str, filepath: Path) -> bool:
    """Stáhne první stranu letáku – nejprve zkusí přímý URL obrázku, fallback screenshot."""
    import httpx

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={"width": 1280, "height": 900})
        try:
            await page.goto(url, wait_until="networkidle", timeout=30000)
            await page.wait_for_timeout(2000)

            # Najdi URL první strany letáku (největší obrázek s image0X.webp)
            img_url = None
            imgs = await page.query_selector_all("img[src*='image0']")
            best_width = 0
            for img in imgs:
                src = await img.get_attribute("src") or ""
                if not src.startswith("http"):
                    continue
                box = await img.bounding_box()
                if box and box["width"] > best_width:
                    best_width = box["width"]
                    img_url = src

            if img_url:
                # Stáhni obrázek přímo (vyšší rozlišení = lepší OCR)
                # Zkus image01 (první strana) místo image00 (thumbnail)
                first_page_url = re.sub(r'image\d+\.', 'image01.', img_url)
                async with httpx.AsyncClient(timeout=30) as client:
                    resp = await client.get(first_page_url, headers={"Referer": "https://mojeletaky.cz/"})
                    if resp.status_code == 200:
                        # Ulož jako PNG přes Pillow (konverze z WEBP)
                        from PIL import Image
                        import io
                        img_obj = Image.open(io.BytesIO(resp.content))
                        img_obj.save(str(filepath), "PNG")
                        return filepath.exists() and filepath.stat().st_size > 5000

            # Fallback: screenshot celé stránky
            await page.screenshot(path=str(filepath), full_page=False)

        finally:
            await browser.close()

    return filepath.exists() and filepath.stat().st_size > 10000


async def check_and_download_new_leaflets() -> list[dict]:
    """
    Zkontroluje nové letáky a stáhne ty, které ještě nejsou lokálně uložené.
    """
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    downloaded = get_downloaded_leaflet_names()
    print(f"Již staženo: {len(downloaded)} letáků")

    leaflets = await fetch_leaflet_list()
    print(f"Nalezeno online: {len(leaflets)} letáků")

    newly_downloaded = []
    for leaflet in leaflets:
        filename = leaflet["filename"]
        if not filename:
            continue

        if filename in downloaded:
            print(f"  Přeskakuji (již staženo): {filename}")
            continue

        filepath = DOWNLOAD_DIR / f"{filename}.png"
        print(f"  Stahuji: {filename} z {leaflet['url']}")

        success = await download_leaflet_image(leaflet["url"], filepath)
        if success:
            leaflet["local_path"] = str(filepath)
            newly_downloaded.append(leaflet)
            print(f"  OK: {filepath}")
        else:
            print(f"  Chyba: nepodařilo se stáhnout {filename}")

    return newly_downloaded


if __name__ == "__main__":
    result = asyncio.run(check_and_download_new_leaflets())
    print(f"\nNově staženo: {len(result)} letáků")
