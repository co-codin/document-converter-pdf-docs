import asyncio
import re
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pdf2docx import Converter

MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB
SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
TO_PDF_EXTS = {".doc", ".docx", ".odt", ".rtf", ".txt", ".html", ".htm"}

app = FastAPI(title="Doc ↔ PDF Converter")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _safe_stem(filename: str) -> str:
    """Sanitize the user-supplied filename's stem for use in the response Content-Disposition.
    Strips path separators and unusual characters; falls back to 'file' if everything was stripped."""
    stem = Path(filename).stem
    cleaned = SAFE_NAME_RE.sub("_", stem).strip("._-")
    return cleaned or "file"


async def _read_capped(file: UploadFile) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_UPLOAD_BYTES:
            raise HTTPException(413, f"File exceeds {MAX_UPLOAD_BYTES // (1024 * 1024)} MB limit")
        chunks.append(chunk)
    return b"".join(chunks)


def _cleanup(path: Path) -> None:
    shutil.rmtree(path, ignore_errors=True)


def _run_libreoffice(src: Path, outdir: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(outdir), str(src)],
        capture_output=True,
        text=True,
        timeout=120,
    )


def _run_pdf2docx(src: Path, dst: Path) -> None:
    cv = Converter(str(src))
    try:
        cv.convert(str(dst))
    finally:
        cv.close()


@app.get("/health")
def health():
    return {"status": "ok", "libreoffice": shutil.which("soffice") is not None}


@app.post("/convert/to-pdf")
async def to_pdf(background: BackgroundTasks, file: UploadFile = File(...)):
    src_ext = Path(file.filename or "").suffix.lower()
    if src_ext not in TO_PDF_EXTS:
        raise HTTPException(400, f"Unsupported input. Accepted: {sorted(TO_PDF_EXTS)}")
    if shutil.which("soffice") is None:
        raise HTTPException(500, "LibreOffice (soffice) is not installed on the server")

    workdir = Path(tempfile.mkdtemp(prefix="conv_"))
    background.add_task(_cleanup, workdir)

    src = workdir / f"{uuid.uuid4().hex}{src_ext}"
    src.write_bytes(await _read_capped(file))

    result = await asyncio.to_thread(_run_libreoffice, src, workdir)
    if result.returncode != 0:
        raise HTTPException(500, f"LibreOffice failed: {result.stderr}")

    pdf_path = src.with_suffix(".pdf")
    if not pdf_path.exists():
        raise HTTPException(500, "PDF was not produced")

    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=f"{_safe_stem(file.filename)}.pdf",
    )


@app.post("/convert/pdf-to-docx")
async def pdf_to_docx(background: BackgroundTasks, file: UploadFile = File(...)):
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(400, "Expected a .pdf file")

    workdir = Path(tempfile.mkdtemp(prefix="conv_"))
    background.add_task(_cleanup, workdir)

    src = workdir / f"{uuid.uuid4().hex}.pdf"
    src.write_bytes(await _read_capped(file))
    dst = src.with_suffix(".docx")

    try:
        await asyncio.to_thread(_run_pdf2docx, src, dst)
    except Exception as e:
        raise HTTPException(500, f"Conversion failed: {e}")

    if not dst.exists():
        raise HTTPException(500, "DOCX was not produced")

    return FileResponse(
        dst,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=f"{_safe_stem(file.filename)}.docx",
    )
