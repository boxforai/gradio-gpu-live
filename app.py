from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import gradio as gr
from gradio_instant_deploy import (
    ai_base_url,
    cutout_background,
    extract_ocr,
    sqlite_path,
    transcribe_audio,
)

DB_FILE = sqlite_path("gradio_runs.db")


def _record_run(task: str, summary: str) -> int:
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS runs (id INTEGER PRIMARY KEY AUTOINCREMENT, task TEXT, summary TEXT, ts TEXT)"
        )
        conn.execute(
            "INSERT INTO runs (task, summary, ts) VALUES (?, ?, ?)",
            (task, summary[:240], datetime.now(timezone.utc).isoformat()),
        )
        conn.commit()
        return int(conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0])


def run_whisper(audio_path: str | None, prompt_hint: str) -> str:
    if not audio_path:
        return "Upload or record audio to transcribe on Dual-RTX-3070 faster-whisper (large-v3-turbo)."
    res = transcribe_audio(audio_path, prompt=prompt_hint or None)
    text = res.get("text", "")
    total = _record_run("whisper", text)
    return f"{text}\n\n---\n[Persisted runs in {DB_FILE}: {total}]"


def run_ocr(image_path: str | None) -> str:
    if not image_path:
        return "Upload a receipt, screenshot, or document image for PP-OCRv4 EN+ZH extraction."
    res = extract_ocr(image_path)
    text = res.get("text", "")
    _record_run("ocr", text)
    return text


def run_cutout(image_path: str | None) -> str | None:
    if not image_path:
        return None
    png_bytes = cutout_background(image_path)
    out_dir = Path("/data/gradio_tmp") if Path("/data").is_dir() else Path(".")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "cutout_rgba.png"
    out_file.write_bytes(png_bytes)
    _record_run("cutout", out_file.name)
    return str(out_file)


with gr.Blocks(title="Always-On Gradio + RTX 3070 GPU AI Studio") as demo:
    gr.Markdown(
        f"# Always-On Gradio Studio (`Replaces share=True`)\n"
        f"Connected to zero-key Dual-RTX-3070 sidecar: `{ai_base_url()}` · Persistent SQLite: `{DB_FILE}`"
    )
    with gr.Tab("Whisper Turbo STT"):
        gr.Interface(
            fn=run_whisper,
            inputs=[gr.Audio(type="filepath"), gr.Textbox(label="Optional vocabulary prompt")],
            outputs=gr.Textbox(label="Transcription"),
        )
    with gr.Tab("PP-OCRv4 Receipt & Doc OCR"):
        gr.Interface(fn=run_ocr, inputs=gr.Image(type="filepath"), outputs=gr.Textbox(label="Extracted Text"))
    with gr.Tab("CUDA Background Cutout"):
        gr.Interface(fn=run_cutout, inputs=gr.Image(type="filepath"), outputs=gr.Image(label="Transparent RGBA PNG"))

if __name__ == "__main__":
    demo.queue().launch()
