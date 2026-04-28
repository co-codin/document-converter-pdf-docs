# Doc ↔ PDF Converter

A small web app that converts documents to PDF and PDFs back to DOCX.

- **Frontend**: React + TypeScript (Vite)
- **Backend**: FastAPI (Python)
- **→ PDF**: LibreOffice headless (`soffice`) — accepts `.doc`, `.docx`, `.odt`, `.rtf`, `.txt`, `.html`
- **PDF → DOCX**: [`pdf2docx`](https://github.com/ArtifexSoftware/pdf2docx)

## Project layout

```
converter/
├── Makefile               one-command dev workflow
├── docker-compose.yml     production-style: nginx + backend in containers
├── backend/
│   ├── main.py            FastAPI app: /convert/to-pdf, /convert/pdf-to-docx, /health
│   ├── requirements.txt
│   └── Dockerfile         python:3.12-slim + libreoffice
└── frontend/
    ├── src/
    │   ├── App.tsx        drag-drop UI, mode tabs, upload progress
    │   └── App.css
    ├── package.json
    ├── nginx.conf         serves built app, proxies /api/* to backend
    └── Dockerfile         multi-stage: vite build → nginx
```

## Prerequisites

- Python 3.10+ and [`uv`](https://github.com/astral-sh/uv) (`snap install astral-uv` or `pipx install uv`)
- Node.js 18+
- LibreOffice on PATH as `soffice` (Ubuntu/Debian: `sudo apt install libreoffice`)
- Optional: Docker + Docker Compose

## Run locally (one command)

First time:

```bash
make setup
```

Every other time:

```bash
make dev
```

This starts the FastAPI backend on `:8000` and the Vite frontend on `:5173` together. Open <http://localhost:5173>. Ctrl+C kills both.

Backend health: <http://localhost:8000/health> — `libreoffice` should report `true`.

### All Makefile targets

| Target              | What it does                                       |
| ------------------- | -------------------------------------------------- |
| `make setup`        | Backend venv + Python deps + frontend `npm install`|
| `make dev`          | Start backend and frontend together                |
| `make dev-backend`  | Backend only (`uvicorn --reload`)                  |
| `make dev-frontend` | Frontend only (`vite dev`)                         |
| `make docker`       | `docker compose up --build`                        |
| `make clean`        | Remove `.venv`, `node_modules`, `dist`             |

## Run with Docker

No local Python, Node, or LibreOffice required:

```bash
docker compose up --build
```

Open <http://localhost:8080>. Frontend nginx serves the built React app and proxies `/api/*` to the backend container. The backend has a healthcheck so the frontend won't start handling traffic until `/health` reports OK.

## API

All endpoints accept `multipart/form-data` with a single `file` field. Responses stream the converted file back with the appropriate `Content-Type` and a sanitized download filename.

| Method | Path                       | Accepts                                      | Returns |
| ------ | -------------------------- | -------------------------------------------- | ------- |
| GET    | `/health`                  | —                                            | `{ status, libreoffice }` |
| POST   | `/convert/to-pdf`          | `.doc .docx .odt .rtf .txt .html .htm`       | PDF     |
| POST   | `/convert/pdf-to-docx`     | `.pdf`                                       | DOCX    |

Limits: uploads are capped at **25 MB** (`MAX_UPLOAD_BYTES` in `backend/main.py`); requests beyond that return `413`. Conversion has a 120s timeout for LibreOffice.

Example:

```bash
curl -F "file=@example.docx" http://localhost:8000/convert/to-pdf -o example.pdf
curl -F "file=@example.pdf"  http://localhost:8000/convert/pdf-to-docx -o example.docx
```

## How it works

```
[browser] ──file──▶ POST /convert/to-pdf       ──▶ soffice --convert-to pdf  ──▶ returns PDF
[browser] ──file──▶ POST /convert/pdf-to-docx  ──▶ pdf2docx Converter        ──▶ returns DOCX
```

- Each request gets its own temp directory; it's wiped via FastAPI `BackgroundTasks` after the response finishes streaming.
- Uploaded files are stored under a UUID — the user-supplied filename is never written to disk. Only the sanitized stem is reused for the download filename.
- The synchronous LibreOffice subprocess and `pdf2docx` calls run in `asyncio.to_thread` so the event loop isn't blocked.

## Configuration

| Setting             | Where                       | Default                  |
| ------------------- | --------------------------- | ------------------------ |
| Max upload size     | `backend/main.py`           | 25 MB                    |
| LibreOffice timeout | `backend/main.py`           | 120 s                    |
| CORS allow-list     | `backend/main.py`           | `http://localhost:5173`  |
| API base URL (FE)   | env `VITE_API_URL` at build | `http://localhost:8000`  |
| Backend port        | `make dev` / Dockerfile     | `8000`                   |
| Frontend port       | dev / docker                | `5173` / `8080`          |

## Known limits

- DOCX → PDF fidelity is whatever LibreOffice produces — fonts, complex layouts, and embedded objects can render differently than Word.
- PDF → DOCX is best-effort. Scanned PDFs (image-only) will not produce useful text without OCR.
- Single-process backend; for high concurrency, run multiple `uvicorn` workers behind a real reverse proxy and consider an async job queue.
