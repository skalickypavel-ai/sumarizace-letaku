"""
Analyzátor letáků – extrahuje produkty, původní a akční ceny pomocí OCR.
"""
import re
import json
import datetime
from pathlib import Path

try:
    import pytesseract
    from PIL import Image
    TESSERACT_OK = True
except ImportError:
    TESSERACT_OK = False

# Cesta k Tesseract – upravit pokud je instalován jinde
TESSERACT_PATHS = [
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
]

LOG_FILE = Path(__file__).parent / "log.txt"


def setup_tesseract() -> bool:
    """Nastaví cestu k Tesseract OCR."""
    if not TESSERACT_OK:
        return False
    import pytesseract
    for path in TESSERACT_PATHS:
        if Path(path).exists():
            pytesseract.pytesseract.tesseract_cmd = path
            return True
    return False


def extract_prices_from_text(text: str) -> list[dict]:
    """
    Z OCR textu extrahuje produkty s cenami.
    Ceny v letácích mají formát: 49,90 / 149,- / 2 490,- / 49.90
    """
    products = []
    lines = [l.strip() for l in text.splitlines() if l.strip()]

    # Vzor pro ceny v Kč: 49,90 / 149,- / 2 490,- / (=49,90) / 49.90 Kč
    price_pattern = re.compile(
        r'(?:\(=(?:\d+\s*(?:kg|l|m|ks|g)\s*)?)?'
        r'(\d{1,4}(?:[,\s]\d{3})*[,.]?\d{0,2})'
        r'(?:,-)?\s*(?:Kč|kc|KC|,-)?'
        r'(?:\))?',
        re.IGNORECASE
    )

    def find_prices(s: str) -> list[str]:
        """Extrahuje čísla která jsou realistickými cenami (1 – 9999 Kč)."""
        candidates = re.findall(r'\d+[,.]\d{2}|\d+,-', s)
        result_prices = []
        for c in candidates:
            norm = c.replace(",", ".").rstrip("-")
            try:
                val = float(norm)
                if 1.0 <= val <= 9999.0:
                    result_prices.append(f"{val:.2f}")
            except ValueError:
                pass
        return result_prices

    seen_names: set[str] = set()
    window = 4  # počet řádků v kontextovém okně

    for i in range(len(lines)):
        block = lines[i:i + window]
        block_text = " ".join(block)
        prices = find_prices(block_text)

        if len(prices) < 2:
            continue

        # Název = první řádek bloku zbavený čísel/cen (nebo předchozí řádek)
        candidate_name = re.sub(r'\d+[,.]\d+|\d+,-|\d+\s*(?:kg|g|l|ml|ks|m)\b', '', block[0]).strip()
        if len(candidate_name) < 3 and i > 0:
            candidate_name = lines[i - 1]
        name = clean_product_name(candidate_name)

        if len(name) < 3:
            continue
        if re.match(r'^[\d\s,.%-]+$', name):
            continue
        if name.lower() in seen_names:
            continue

        seen_names.add(name.lower())

        # Původní cena = vyšší, akční = nižší
        vals = [float(p) for p in prices[:4]]
        puvodni = max(vals)
        akcni = min(vals)
        if puvodni == akcni:
            continue
        # Filtr: sleva max 80%, min 2%, obě ceny > 0.50 Kč
        if akcni < 0.5 or puvodni < 1.0:
            continue
        sleva_pct = (1 - akcni / puvodni) * 100
        if sleva_pct > 80 or sleva_pct < 2:
            continue

        products.append({
            "nazev": name,
            "puvodni_cena": f"{puvodni:.2f}",
            "akcni_cena": f"{akcni:.2f}",
        })

    return products


def clean_product_name(name: str) -> str:
    """Vyčistí název produktu."""
    name = re.sub(r'[^\w\s\-áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ.,]', ' ', name)
    return re.sub(r'\s+', ' ', name).strip()


def analyze_leaflet(image_path: str, leaflet_name: str) -> dict:
    """
    Analyzuje obrázek letáku a vrátí extrahovaná data.
    """
    result = {
        "letak": leaflet_name,
        "datum_analyzy": datetime.datetime.now().isoformat(),
        "produkty": [],
        "chyba": None,
    }

    if not TESSERACT_OK or not setup_tesseract():
        result["chyba"] = "Tesseract OCR není nainstalován. Viz README."
        result["produkty"] = _demo_products()
        return result

    try:
        from PIL import ImageFilter, ImageEnhance
        img = Image.open(image_path).convert("L")  # grayscale
        # Zvětšení 2x – Tesseract je přesnější na větším textu
        w, h = img.size
        img = img.resize((w * 2, h * 2), Image.LANCZOS)
        # Zvýšení kontrastu
        img = ImageEnhance.Contrast(img).enhance(2.0)
        img = ImageEnhance.Sharpness(img).enhance(2.0)

        # Česká + anglická sada znaků
        custom_cfg = r"--oem 3 --psm 4"
        text = pytesseract.image_to_string(img, lang="ces+eng", config=custom_cfg)
        result["raw_ocr"] = text
        products = extract_prices_from_text(text)
        result["produkty"] = products if products else []
        if not products:
            result["chyba"] = "OCR nenašlo žádné produkty s cenami. Zkontroluj log nebo kvalitu obrázku."
    except Exception as e:
        result["chyba"] = str(e)
        result["produkty"] = []

    return result


def _demo_products() -> list[dict]:
    """Ukázková data pro případ, že OCR není dostupné."""
    return [
        {"nazev": "Ukázkový produkt A", "puvodni_cena": "149.90", "akcni_cena": "99.90"},
        {"nazev": "Ukázkový produkt B", "puvodni_cena": "89.90", "akcni_cena": "59.90"},
    ]


def save_to_log(analysis: dict) -> None:
    """Uloží výsledky analýzy do log.txt."""
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write("\n" + "=" * 60 + "\n")
        f.write(f"LETÁK: {analysis['letak']}\n")
        f.write(f"Datum analýzy: {analysis['datum_analyzy']}\n")
        if analysis.get("chyba"):
            f.write(f"Poznámka: {analysis['chyba']}\n")
        f.write("-" * 60 + "\n")
        f.write(f"{'Produkt':<40} {'Původní cena':>14} {'Akční cena':>12}\n")
        f.write("-" * 60 + "\n")
        for p in analysis["produkty"]:
            f.write(f"{p['nazev']:<40} {p['puvodni_cena']:>14} {p['akcni_cena']:>12}\n")
        f.write("\n")


def load_log() -> list[dict]:
    """Načte a parsuje log.txt do strukturovaných dat."""
    if not LOG_FILE.exists():
        return []

    entries = []
    current = None

    with open(LOG_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.rstrip()
            if line.startswith("LETÁK:"):
                if current:
                    entries.append(current)
                current = {"letak": line[7:].strip(), "datum_analyzy": "", "produkty": []}
            elif line.startswith("Datum analýzy:") and current:
                current["datum_analyzy"] = line[14:].strip()
            elif current and line and not line.startswith(("=", "-", "Produkt", "Poznámka")):
                parts = line.rsplit(None, 2)
                if len(parts) == 3:
                    current["produkty"].append({
                        "nazev": parts[0].strip(),
                        "puvodni_cena": parts[1],
                        "akcni_cena": parts[2],
                    })

    if current:
        entries.append(current)

    return entries
