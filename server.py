import base64
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import zipfile
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from pydantic import BaseModel, HttpUrl
import yt_dlp

app = FastAPI(title="ClipFetch PRO — HD Video Downloader", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

BASE_DIR = Path(__file__).resolve().parent
ICON_192_PNG = base64.b64decode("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")
ICON_512_PNG = base64.b64decode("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")

SW_JS = """
const CACHE_NAME = 'clipfetch-pro-v2';
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', (e) => {
  if (e.request.method !== 'GET') return;
  e.respondWith(fetch(e.request));
});
""".strip()

JOBS: Dict[str, dict] = {}
JOBS_LOCK = threading.Lock()


class AnalyzeRequest(BaseModel):
    url: HttpUrl
    cookies: Optional[str] = None


class JobRequest(BaseModel):
    url: HttpUrl
    quality: str = "1080"
    container: str = "mp4"
    no_watermark: bool = True
    h264: bool = True
    subtitles: bool = False
    trim: bool = False
    trim_start: str = "00:00"
    trim_end: str = "00:30"
    cookies: Optional[str] = None


class BatchItem(BaseModel):
    url: HttpUrl
    quality: str = "1080"
    container: str = "mp4"
    no_watermark: bool = True
    h264: bool = True


class BatchRequest(BaseModel):
    items: List[BatchItem]
    cookies: Optional[str] = None


def _sanitize_filename(name: str) -> str:
    cleaned = re.sub(r'[\\/*?:"<>|]+', "", name).strip()
    return (cleaned[:85] or "clipfetch_video")


def _cleanup_dir(path: str) -> None:
    shutil.rmtree(path, ignore_errors=True)


def _parse_ts(ts: str) -> float:
    parts = [p.strip() for p in ts.split(":") if p.strip().isdigit()]
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
    if len(parts) == 2:
        return int(parts[0]) * 60 + int(parts[1])
    if len(parts) == 1:
        return float(parts[0])
    return 0.0


def _fmt_speed(bps: Optional[float]) -> str:
    if not bps:
        return "--"
    mb = bps / (1024 * 1024)
    if mb >= 1:
        return f"{mb:.1f} Mo/s"
    return f"{bps / 1024:.0f} Ko/s"


def _fmt_eta(sec: Optional[float]) -> str:
    if sec is None:
        return "--"
    sec = max(0, int(sec))
    if sec >= 60:
        return f"{sec // 60}m {sec % 60:02d}s"
    return f"{sec}s"


def _write_cookies(tmpdir: str, cookies_text: Optional[str]) -> Optional[str]:
    if not cookies_text or not cookies_text.strip():
        return None
    p = os.path.join(tmpdir, "cookies.txt")
    Path(p).write_text(cookies_text.strip() + "\n", encoding="utf-8")
    return p


def _build_ydl_opts(req: JobRequest, tmpdir: str, progress_hook=None) -> dict:
    outtmpl = os.path.join(tmpdir, "%(title).75s.%(ext)s")
    is_audio = req.quality == "audio" or req.container in ("mp3", "m4a")
    is_gif = req.quality == "gif" or req.container == "gif"

    opts: dict = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "outtmpl": outtmpl,
        "restrictfilenames": False,
    }

    cookie_file = _write_cookies(tmpdir, req.cookies)
    if cookie_file:
        opts["cookiefile"] = cookie_file

    if progress_hook:
        opts["progress_hooks"] = [progress_hook]

    if is_audio:
        codec = "m4a" if req.container == "m4a" else "mp3"
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [
            {"key": "FFmpegExtractAudio", "preferredcodec": codec, "preferredquality": "320"}
        ]
    else:
        v_filter = "[vcodec^=avc1]" if (req.h264 and not is_gif) else ""
        if req.quality == "1080":
            opts["format"] = f"bv*[height<=1080]{v_filter}+ba/bv*[height<=1080]+ba/b[height<=1080]/best"
        elif req.quality == "720":
            opts["format"] = f"bv*[height<=720]{v_filter}+ba/bv*[height<=720]+ba/b[height<=720]/best"
        elif req.quality == "480":
            opts["format"] = f"bv*[height<=480]{v_filter}+ba/bv*[height<=480]+ba/b[height<=480]/best"
        else:
            opts["format"] = f"bv*{v_filter}+ba/bv*+ba/best"
        opts["merge_output_format"] = "mkv" if req.container == "mkv" else "mp4"

    if req.trim:
        start_s = _parse_ts(req.trim_start)
        end_s = _parse_ts(req.trim_end)
        if end_s > start_s:
            opts["download_ranges"] = yt_dlp.utils.download_range_func(None, [(start_s, end_s)])
            opts["force_keyframes_at_cuts"] = True

    if req.subtitles and not is_audio and not is_gif:
        opts["writesubtitles"] = True
        opts["subtitleslangs"] = ["fr", "en"]
        opts["embedsubtitles"] = True

    return opts


def _convert_to_gif(input_path: Path, tmpdir: str) -> Path:
    gif_path = Path(tmpdir) / (input_path.stem + ".gif")
    palette = Path(tmpdir) / "palette.png"
    vf = "fps=15,scale=540:-1:flags=lanczos"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(input_path), "-t", "15", "-vf", f"{vf},palettegen", str(palette)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(input_path), "-i", str(palette), "-t", "15", "-lavfi", f"{vf} [x]; [x][1:v] paletteuse", str(gif_path)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    return gif_path


def _purge_old_jobs():
    now = time.time()
    with JOBS_LOCK:
        stale = [jid for jid, j in JOBS.items() if now - j.get("created_at", now) > 900]
        for jid in stale:
            tmpdir = JOBS[jid].get("tmpdir")
            if tmpdir:
                _cleanup_dir(tmpdir)
            JOBS.pop(jid, None)


def _run_job(job_id: str, req: JobRequest):
    tmpdir = tempfile.mkdtemp(prefix="clipfetch_job_")
    with JOBS_LOCK:
        JOBS[job_id]["tmpdir"] = tmpdir
        JOBS[job_id]["stage"] = "Extraction du flux HD..."
        JOBS[job_id]["progress"] = 8

    def hook(d):
        status = d.get("status")
        with JOBS_LOCK:
            if job_id not in JOBS:
                return
            if status == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                downloaded = d.get("downloaded_bytes") or 0
                pct = (downloaded / total * 82.0) if total > 0 else 45.0
                JOBS[job_id]["progress"] = max(10, min(88, 10 + pct))
                JOBS[job_id]["stage"] = "Téléchargement en cours..."
                JOBS[job_id]["speed"] = _fmt_speed(d.get("speed"))
                JOBS[job_id]["eta"] = _fmt_eta(d.get("eta"))
            elif status == "finished":
                JOBS[job_id]["progress"] = 92
                JOBS[job_id]["stage"] = "Fusion HD / Conversion FFmpeg..."
                JOBS[job_id]["eta"] = "2s"

    try:
        opts = _build_ydl_opts(req, tmpdir, progress_hook=hook)
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(str(req.url), download=True)
            title = _sanitize_filename(info.get("title") or "clipfetch_video")

        files = sorted(
            [p for p in Path(tmpdir).iterdir() if p.is_file() and not p.name.endswith((".part", ".txt", ".png"))],
            key=lambda p: p.stat().st_size,
            reverse=True,
        )
        if not files:
            raise RuntimeError("Aucun fichier généré")

        target = files[0]
        if req.quality == "gif" or req.container == "gif":
            with JOBS_LOCK:
                JOBS[job_id]["stage"] = "Création du GIF animé (15s max)..."
                JOBS[job_id]["progress"] = 95
            target = _convert_to_gif(target, tmpdir)

        ext = target.suffix or ".mp4"
        with JOBS_LOCK:
            JOBS[job_id].update({
                "status": "ready",
                "progress": 100,
                "stage": "Prêt !",
                "file_path": str(target),
                "filename": f"{title}{ext}",
                "title": info.get("title") or title,
            })
    except Exception as exc:
        _cleanup_dir(tmpdir)
        with JOBS_LOCK:
            JOBS[job_id].update({
                "status": "error",
                "error": str(exc)[:220],
                "stage": "Erreur",
            })


@app.get("/", response_class=HTMLResponse)
def serve_home():
    index_file = BASE_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="index.html introuvable")
    return HTMLResponse(index_file.read_text(encoding="utf-8"))


@app.get("/manifest.webmanifest")
def serve_manifest():
    return JSONResponse(
        content={
            "name": "ClipFetch PRO — Vidéo HD",
            "short_name": "ClipFetch",
            "description": "Studio de téléchargement vidéo HD sans filigrane (TikTok, YouTube, Instagram, Facebook, Snapchat, Pinterest).",
            "start_url": "/",
            "scope": "/",
            "display": "standalone",
            "background_color": "#09090b",
            "theme_color": "#09090b",
            "orientation": "portrait",
            "icons": [
                {"src": "/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any maskable"},
                {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"},
            ],
            "share_target": {
                "action": "/",
                "method": "GET",
                "params": {"title": "shared_title", "text": "shared_text", "url": "shared_url"},
            },
        },
        media_type="application/manifest+json",
    )


@app.get("/sw.js")
def serve_sw():
    return Response(content=SW_JS, media_type="application/javascript")


@app.get("/icon-192.png")
def serve_icon_192():
    return Response(content=ICON_192_PNG, media_type="image/png")


@app.get("/icon-512.png")
def serve_icon_512():
    return Response(content=ICON_512_PNG, media_type="image/png")


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "version": "2.0.0",
        "yt_dlp_version": yt_dlp.version.__version__,
        "ffmpeg_available": shutil.which("ffmpeg") is not None,
    }


@app.post("/api/update-engine")
def update_engine():
    try:
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "-U", "--no-cache-dir", "yt-dlp"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120
        )
        ver = subprocess.check_output(
            [sys.executable, "-c", "import yt_dlp; print(yt_dlp.version.__version__)"],
            text=True
        ).strip()
        return {"status": "updated", "version": ver}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Mise à jour échouée : {exc}")


@app.post("/api/analyze")
def analyze_video(req: AnalyzeRequest):
    tmpdir = tempfile.mkdtemp(prefix="clipfetch_meta_")
    try:
        ydl_opts = {"quiet": True, "no_warnings": True, "noplaylist": True, "skip_download": True}
        cookie_file = _write_cookies(tmpdir, req.cookies)
        if cookie_file:
            ydl_opts["cookiefile"] = cookie_file
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(str(req.url), download=False)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Impossible d'analyser ce lien : {exc}")
    finally:
        _cleanup_dir(tmpdir)

    formats = info.get("formats") or []
    heights = [f.get("height") for f in formats if isinstance(f.get("height"), int)]
    max_h = max(heights) if heights else None
    return {
        "title": info.get("title") or "Vidéo sans titre",
        "uploader": info.get("uploader") or info.get("channel") or "",
        "duration": info.get("duration"),
        "thumbnail": info.get("thumbnail") or "",
        "resolution_max": f"{max_h}p" if max_h else None,
    }


@app.post("/api/jobs")
def create_job(req: JobRequest):
    _purge_old_jobs()
    job_id = uuid.uuid4().hex[:12]
    with JOBS_LOCK:
        JOBS[job_id] = {
            "status": "running",
            "progress": 5,
            "stage": "Démarrage...",
            "speed": "--",
            "eta": "--",
            "created_at": time.time(),
        }
    threading.Thread(target=_run_job, args=(job_id, req), daemon=True).start()
    return {"job_id": job_id}


@app.get("/api/jobs/{job_id}")
def get_job_status(job_id: str):
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Tâche introuvable")
        return {
            "status": job["status"],
            "progress": job.get("progress", 0),
            "stage": job.get("stage", ""),
            "speed": job.get("speed", "--"),
            "eta": job.get("eta", "--"),
            "filename": job.get("filename"),
            "title": job.get("title"),
            "error": job.get("error"),
        }


@app.get("/api/jobs/{job_id}/file")
def download_job_file(job_id: str, background_tasks: BackgroundTasks):
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job or job.get("status") != "ready":
            raise HTTPException(status_code=404, detail="Fichier non disponible")
        file_path = job["file_path"]
        filename = job["filename"]
        tmpdir = job["tmpdir"]
        JOBS.pop(job_id, None)

    background_tasks.add_task(_cleanup_dir, tmpdir)
    return FileResponse(path=file_path, filename=filename, media_type="application/octet-stream")


@app.post("/api/batch")
def batch_download(req: BatchRequest, background_tasks: BackgroundTasks):
    if not req.items or len(req.items) > 15:
        raise HTTPException(status_code=400, detail="Entre 1 et 15 liens maximum par lot.")
    tmpdir = tempfile.mkdtemp(prefix="clipfetch_batch_")
    zip_path = Path(tmpdir) / "clipfetch_lot.zip"
    added = 0
    try:
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for idx, item in enumerate(req.items, 1):
                sub = tempfile.mkdtemp(dir=tmpdir)
                jreq = JobRequest(
                    url=item.url,
                    quality=item.quality,
                    container=item.container,
                    no_watermark=item.no_watermark,
                    h264=item.h264,
                    cookies=req.cookies,
                )
                try:
                    opts = _build_ydl_opts(jreq, sub)
                    with yt_dlp.YoutubeDL(opts) as ydl:
                        info = ydl.extract_info(str(item.url), download=True)
                        title = _sanitize_filename(info.get("title") or f"video_{idx}")
                    files = sorted(
                        [p for p in Path(sub).iterdir() if p.is_file() and not p.name.endswith((".part", ".txt"))],
                        key=lambda p: p.stat().st_size,
                        reverse=True,
                    )
                    if files:
                        zf.write(files[0], arcname=f"{idx:02d}_{title}{files[0].suffix}")
                        added += 1
                except Exception:
                    continue
        if added == 0:
            _cleanup_dir(tmpdir)
            raise HTTPException(status_code=400, detail="Aucune vidéo du lot n'a pu être téléchargée.")
    except HTTPException:
        raise
    except Exception as exc:
        _cleanup_dir(tmpdir)
        raise HTTPException(status_code=500, detail=str(exc))

    background_tasks.add_task(_cleanup_dir, tmpdir)
    return FileResponse(path=str(zip_path), filename=f"clipfetch_lot_{added}_videos.zip", media_type="application/zip")


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run("server:app", host="0.0.0.0", port=port, reload=False)
