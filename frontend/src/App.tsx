import { useState, useRef, DragEvent, ChangeEvent } from "react";

const API = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

type Mode = "to-pdf" | "pdf-to-docx";

const ACCEPT: Record<Mode, string> = {
  "to-pdf": ".doc,.docx,.odt,.rtf,.txt,.html,.htm",
  "pdf-to-docx": ".pdf",
};

const LABEL: Record<Mode, string> = {
  "to-pdf": "Anything → PDF",
  "pdf-to-docx": "PDF → DOCX",
};

const OUT_EXT: Record<Mode, string> = {
  "to-pdf": "pdf",
  "pdf-to-docx": "docx",
};

function uploadWithProgress(
  url: string,
  file: File,
  onProgress: (pct: number) => void
): Promise<Blob> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", url);
    xhr.responseType = "blob";

    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress(Math.round((e.loaded / e.total) * 100));
    };
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(xhr.response);
      } else {
        const reader = new FileReader();
        reader.onload = () => reject(new Error(String(reader.result) || `HTTP ${xhr.status}`));
        reader.readAsText(xhr.response);
      }
    };
    xhr.onerror = () => reject(new Error("Network error"));

    const fd = new FormData();
    fd.append("file", file);
    xhr.send(fd);
  });
}

export default function App() {
  const [mode, setMode] = useState<Mode>("to-pdf");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  function pickFile(f: File | null) {
    setError(null);
    setFile(f);
    setProgress(0);
  }

  function onDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    pickFile(e.dataTransfer.files?.[0] ?? null);
  }

  function onSelect(e: ChangeEvent<HTMLInputElement>) {
    pickFile(e.target.files?.[0] ?? null);
  }

  async function convert() {
    if (!file) return;
    setBusy(true);
    setError(null);
    setProgress(0);
    try {
      const blob = await uploadWithProgress(`${API}/convert/${mode}`, file, setProgress);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = file.name.replace(/\.[^.]+$/, "") + "." + OUT_EXT[mode];
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (e: any) {
      setError(e.message || "Conversion failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="app">
      <h1>Doc ↔ PDF Converter</h1>

      <div className="tabs">
        {(Object.keys(LABEL) as Mode[]).map((m) => (
          <button
            key={m}
            className={mode === m ? "active" : ""}
            onClick={() => { setMode(m); setFile(null); setProgress(0); }}
          >
            {LABEL[m]}
          </button>
        ))}
      </div>

      <div
        className="drop"
        onDrop={onDrop}
        onDragOver={(e) => e.preventDefault()}
        onClick={() => inputRef.current?.click()}
      >
        <input
          ref={inputRef}
          type="file"
          accept={ACCEPT[mode]}
          onChange={onSelect}
          hidden
        />
        {file ? <p><strong>{file.name}</strong> ({(file.size / 1024).toFixed(1)} KB)</p>
              : <p>Drop a file here or click to choose ({ACCEPT[mode]})</p>}
      </div>

      <button className="convert" disabled={!file || busy} onClick={convert}>
        {busy ? (progress < 100 ? `Uploading… ${progress}%` : "Converting…") : "Convert & Download"}
      </button>

      {busy && (
        <div className="progress">
          <div className="progress-bar" style={{ width: `${progress}%` }} />
        </div>
      )}

      {error && <p className="error">{error}</p>}
    </div>
  );
}
