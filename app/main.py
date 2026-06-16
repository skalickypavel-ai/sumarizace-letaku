"""
Kaufland leták analyzátor – FastAPI backend
"""
import asyncio
from pathlib import Path
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse
import aiofiles

from scraper import check_and_download_new_leaflets, get_downloaded_leaflet_names, DOWNLOAD_DIR
from analyzer import analyze_leaflet, save_to_log, load_log, LOG_FILE

app = FastAPI(title="Kaufland Leták Analyzátor")

# Statické soubory (frontend)
STATIC_DIR = Path(__file__).parent / "static"
STATIC_DIR.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Stav běžících úloh
_task_status: dict = {"running": False, "message": "Připraven"}


@app.get("/", response_class=HTMLResponse)
async def index():
    """Vrátí hlavní HTML stránku."""
    html_file = STATIC_DIR / "index.html"
    if html_file.exists():
        async with aiofiles.open(html_file, "r", encoding="utf-8") as f:
            return await f.read()
    return "<h1>Chyba: index.html nenalezen</h1>"


@app.get("/api/status")
async def get_status():
    """Vrátí aktuální stav aplikace."""
    return _task_status


@app.get("/api/leaflets")
async def list_leaflets():
    """Vrátí seznam stažených letáků."""
    if not DOWNLOAD_DIR.exists():
        return {"leaflets": []}
    leaflets = []
    for f in sorted(DOWNLOAD_DIR.iterdir()):
        if f.is_file() and f.suffix.lower() in (".png", ".jpg", ".jpeg", ".pdf"):
            leaflets.append({
                "name": f.stem,
                "filename": f.name,
                "size_kb": round(f.stat().st_size / 1024, 1),
            })
    return {"leaflets": leaflets}


@app.get("/api/leaflets/{filename}/image")
async def get_leaflet_image(filename: str):
    """Vrátí obrázek letáku."""
    for ext in (".png", ".jpg", ".jpeg"):
        path = DOWNLOAD_DIR / (filename + ext)
        if path.exists():
            return FileResponse(str(path))
    raise HTTPException(status_code=404, detail="Leták nenalezen")


@app.post("/api/check-new")
async def check_new_leaflets(background_tasks: BackgroundTasks):
    """Spustí kontrolu a stažení nových letáků."""
    if _task_status["running"]:
        return {"message": "Kontrola již probíhá"}
    background_tasks.add_task(_run_check)
    return {"message": "Kontrola zahájena"}


async def _run_check():
    _task_status["running"] = True
    _task_status["message"] = "Kontroluji nové letáky..."
    try:
        new_leaflets = await check_and_download_new_leaflets()
        if new_leaflets:
            _task_status["message"] = f"Staženo {len(new_leaflets)} nových letáků"
        else:
            _task_status["message"] = "Žádné nové letáky"
    except Exception as e:
        _task_status["message"] = f"Chyba: {str(e)}"
    finally:
        _task_status["running"] = False


@app.post("/api/analyze/{filename}")
async def analyze_leaflet_endpoint(filename: str):
    """Analyzuje konkrétní leták a uloží výsledky do log.txt."""
    image_path = None
    for ext in (".png", ".jpg", ".jpeg"):
        p = DOWNLOAD_DIR / (filename + ext)
        if p.exists():
            image_path = str(p)
            break

    if not image_path:
        raise HTTPException(status_code=404, detail="Leták nenalezen")

    result = analyze_leaflet(image_path, filename)
    save_to_log(result)
    return result


@app.get("/api/log")
async def get_log():
    """Vrátí obsah log.txt jako strukturovaná data."""
    return {"entries": load_log()}


@app.get("/api/log/raw")
async def get_log_raw():
    """Vrátí surový obsah log.txt."""
    if not LOG_FILE.exists():
        return {"content": "Log je prázdný."}
    async with aiofiles.open(LOG_FILE, "r", encoding="utf-8") as f:
        content = await f.read()
    return {"content": content}


@app.on_event("startup")
async def startup_event():
    """Při startu aplikace automaticky zkontroluje nové letáky."""
    asyncio.create_task(_run_check())
