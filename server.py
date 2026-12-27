import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, HttpUrl
import yt_dlp

app = FastAPI(title="ClipFetch HD Video Downloader", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

BASE_DIR = Path(__file__).resolve().parent


class AnalyzeRequest(BaseModel):
    url: HttpUrl


class DownloadRequest(BaseModel):
    url: HttpUrl
    quality: str = "1080"  # best | 1080 | 720 | audio
    container: str = "mp4"  # mp4 | mkv | mp3
    no_watermark: bool = True
    subtitles: bool = False


def _sanitize_filename(name: str) -> str:
    cleaned = re.sub(r'[\\/*?:"<>|]+', "", name).strip()
    return (cleaned[:90] or "video_clipfetch")


def _cleanup_dir(path: str) -> None:
    shutil.rmtree(path, ignore_errors=True)


@app.get("/", response_class=HTMLResponse)
def serve_home():
    index_path = BASE_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="index.html introuvable")
    return HTMLResponse(index_path.read_text(encoding="utf-8"))


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "yt_dlp_version": yt_dlp.version.__version__,
        "ffmpeg_available": shutil.which("ffmpeg") is not None,
    }


@app.post("/api/analyze")
def analyze_video(req: AnalyzeRequest):
    url = str(req.url)
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "skip_download": True,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Impossible d'analyser ce lien : {exc}")

    formats = info.get("formats") or []
    heights = [f.get("height") for f in formats if isinstance(f.get("height"), int)]
    max_h = max(heights) if heights else None

    return {
        "title": info.get("title") or "Vidéo sans titre",
        "uploader": info.get("uploader") or info.get("channel") or "",
        "duration": info.get("duration"),
        "thumbnail": info.get("thumbnail") or "",
        "extractor": info.get("extractor_key") or "",
        "resolution_max": f"{max_h}p" if max_h else None,
    }


@app.post("/api/download")
def download_video(req: DownloadRequest, background_tasks: BackgroundTasks):
    url = str(req.url)
    tmpdir = tempfile.mkdtemp(prefix="clipfetch_")
    outtmpl = os.path.join(tmpdir, "%(title).80s.%(ext)s")

    is_audio = req.quality == "audio" or req.container == "mp3"
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "outtmpl": outtmpl,
        "restrictfilenames": False,
    }

    if is_audio:
        ydl_opts["format"] = "bestaudio/best"
        ydl_opts["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "320",
            }
        ]
    else:
        if req.quality == "1080":
            ydl_opts["format"] = "bv*[height<=1080]+ba/b[height<=1080]/best"
        elif req.quality == "720":
            ydl_opts["format"] = "bv*[height<=720]+ba/b[height<=720]/best"
        else:
            ydl_opts["format"] = "bv*+ba/best"
        ydl_opts["merge_output_format"] = "mkv" if req.container == "mkv" else "mp4"

    if req.subtitles:
        ydl_opts["writesubtitles"] = True
        ydl_opts["subtitleslangs"] = ["fr", "en"]
        ydl_opts["embedsubtitles"] = True

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            title = _sanitize_filename(info.get("title") or "clipfetch_video")
    except Exception as exc:
        _cleanup_dir(tmpdir)
        raise HTTPException(status_code=400, detail=f"Échec du téléchargement : {exc}")

    files = sorted(
        [p for p in Path(tmpdir).iterdir() if p.is_file() and not p.name.endswith(".part")],
        key=lambda p: p.stat().st_size,
        reverse=True,
    )
    if not files:
        _cleanup_dir(tmpdir)
        raise HTTPException(status_code=500, detail="Aucun fichier vidéo généré.")

    target_file = files[0]
    ext = target_file.suffix or (".mp3" if is_audio else ".mp4")
    download_name = f"{title}{ext}"

    background_tasks.add_task(_cleanup_dir, tmpdir)
    return FileResponse(
        path=str(target_file),
        filename=download_name,
        media_type="application/octet-stream",
    )


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run("server:app", host="0.0.0.0", port=port, reload=False)
