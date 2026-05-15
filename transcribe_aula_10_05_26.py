from __future__ import annotations

import html
import json
import math
import os
import re
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel
from faster_whisper.audio import decode_audio
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


AUDIO_DIR = Path(
    r"C:\Users\alxss\OneDrive\Desktop\PESSOAS\ALEX\Englesh\aulas\aula 10-05-26"
)
OUT_DIR = Path(r"C:\Users\alxss\OneDrive\Desktop\Codex_CT")
PDF_PATH = OUT_DIR / "aula_10-05-26_transcriptions.pdf"
JSON_PATH = OUT_DIR / "aula_10-05-26_transcriptions.json"
LOG_PATH = OUT_DIR / "aula_10-05-26_transcription.log"

MODEL_NAME = os.environ.get("WHISPER_MODEL", "small.en")
TRANSCRIPTION_MODE = "separate_stereo_channels_word_splits"
SAMPLE_RATE = 16000
PROMPT = (
    "English lesson conversation between Alex, a male student, and Minicle, "
    "a female tutor. Transcribe only clear audible English speech."
)
SPEAKER_PROMPTS = {
    "Alex": (
        "This channel contains Alex, a male English learner in an English lesson. "
        "Transcribe only clear audible English speech from Alex."
    ),
    "Minicle": (
        "This channel contains Minicle, a female English tutor in an English lesson. "
        "Transcribe only clear audible English speech from Minicle."
    ),
}


def log(message: str) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {message}"
    print(line, flush=True)
    with LOG_PATH.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def mmss(seconds: float) -> str:
    seconds = max(0, float(seconds))
    whole = int(round(seconds))
    hours, rem = divmod(whole, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def clean_text(text: str) -> str:
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    text = re.sub(r"\s+", " ", text).strip()
    return text


def segment_speaker(left: np.ndarray, right: np.ndarray, start: float, end: float) -> tuple[str, float]:
    start_i = max(0, min(len(left), int((start - 0.05) * SAMPLE_RATE)))
    end_i = max(0, min(len(left), int((end + 0.05) * SAMPLE_RATE)))
    if end_i <= start_i:
        return "Alex", 0.0

    left_slice = left[start_i:end_i]
    right_slice = right[start_i:end_i]
    left_rms = float(np.sqrt(np.mean(left_slice * left_slice) + 1e-12))
    right_rms = float(np.sqrt(np.mean(right_slice * right_slice) + 1e-12))
    balance_db = 20.0 * math.log10((left_rms + 1e-9) / (right_rms + 1e-9))
    return ("Alex" if balance_db >= 0 else "Minicle"), balance_db


def should_keep(segment, text: str) -> bool:
    if not text:
        return False
    if not re.search(r"[A-Za-z]", text):
        return False

    avg_logprob = getattr(segment, "avg_logprob", 0.0)
    no_speech_prob = getattr(segment, "no_speech_prob", 0.0)
    if avg_logprob is not None and no_speech_prob is not None:
        if no_speech_prob > 0.82 and avg_logprob < -0.65:
            return False
        if avg_logprob < -1.25:
            return False

    lowered = text.lower().strip(" .,!?:;")
    common_hallucinations = {
        "thank you for watching",
        "thanks for watching",
        "you",
    }
    if lowered in common_hallucinations:
        return False

    return True


def segment_to_entries(segment, speaker: str, left: np.ndarray, right: np.ndarray) -> list[dict]:
    words = list(getattr(segment, "words", None) or [])
    if not words:
        text = clean_text(segment.text)
        if not should_keep(segment, text):
            return []
        _, balance_db = segment_speaker(left, right, segment.start, segment.end)
        return [
            {
                "start": round(float(segment.start), 2),
                "end": round(float(segment.end), 2),
                "speaker": speaker,
                "text": text,
                "channel_balance_db": round(balance_db, 2),
                "avg_logprob": round(float(getattr(segment, "avg_logprob", 0.0) or 0.0), 3),
                "no_speech_prob": round(float(getattr(segment, "no_speech_prob", 0.0) or 0.0), 3),
            }
        ]

    entries = []
    current = []
    previous_end = None

    def flush() -> None:
        if not current:
            return
        text = clean_text(" ".join((word.word or "").strip() for word in current))
        if should_keep(segment, text):
            start = current[0].start if current[0].start is not None else segment.start
            end = current[-1].end if current[-1].end is not None else segment.end
            _, balance_db = segment_speaker(left, right, start, end)
            entries.append(
                {
                    "start": round(float(start), 2),
                    "end": round(float(end), 2),
                    "speaker": speaker,
                    "text": text,
                    "channel_balance_db": round(balance_db, 2),
                    "avg_logprob": round(float(getattr(segment, "avg_logprob", 0.0) or 0.0), 3),
                    "no_speech_prob": round(float(getattr(segment, "no_speech_prob", 0.0) or 0.0), 3),
                }
            )
        current.clear()

    for word in words:
        token = clean_text(word.word or "")
        if not token:
            continue
        start = word.start if word.start is not None else previous_end
        gap = 0.0 if start is None or previous_end is None else start - previous_end
        previous_text = clean_text(current[-1].word or "") if current else ""
        punctuation_break = bool(current and previous_text.endswith((".", "?", "!")) and gap > 0.2)
        length_break = bool(current and len(current) >= 18 and previous_text.endswith((",", ".", "?", "!")))
        if current and (gap > 0.85 or punctuation_break or length_break):
            flush()
        current.append(word)
        if word.end is not None:
            previous_end = word.end

    flush()
    return entries


def load_existing() -> dict:
    if JSON_PATH.exists():
        try:
            with JSON_PATH.open("r", encoding="utf-8") as handle:
                return json.load(handle)
        except Exception:
            backup = JSON_PATH.with_suffix(".json.bak")
            JSON_PATH.replace(backup)
            log(f"Existing JSON was unreadable; moved it to {backup}")
    return {
        "source_folder": str(AUDIO_DIR),
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "model": MODEL_NAME,
        "mode": TRANSCRIPTION_MODE,
        "speaker_mapping": {
            "left_channel": "Alex",
            "right_channel": "Minicle",
        },
        "files": [],
    }


def save_result(result: dict) -> None:
    tmp = JSON_PATH.with_suffix(".json.tmp")
    with tmp.open("w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
    tmp.replace(JSON_PATH)


def audio_files() -> list[Path]:
    files = sorted(AUDIO_DIR.glob("*.webm"), key=lambda p: p.name.lower())
    if not files:
        raise FileNotFoundError(f"No .webm files found in {AUDIO_DIR}")
    return files


def transcribe_file(model: WhisperModel, path: Path) -> dict:
    log(f"Decoding {path.name}")
    left, right = decode_audio(str(path), sampling_rate=SAMPLE_RATE, split_stereo=True)
    duration = max(len(left), len(right)) / SAMPLE_RATE

    entries = []
    info_language = "en"
    info_probability = 0.0

    for speaker, audio in (("Alex", left), ("Minicle", right)):
        log(f"Transcribing {path.name} / {speaker} ({duration:.1f}s)")
        segments_iter, info = model.transcribe(
            audio,
            language="en",
            task="transcribe",
            beam_size=1,
            best_of=1,
            patience=1,
            temperature=[0.0, 0.2, 0.4],
            compression_ratio_threshold=2.4,
            log_prob_threshold=-1.0,
            no_speech_threshold=0.68,
            condition_on_previous_text=False,
            vad_filter=True,
            vad_parameters={
                "threshold": 0.45,
                "min_speech_duration_ms": 150,
                "min_silence_duration_ms": 450,
                "speech_pad_ms": 200,
            },
            no_repeat_ngram_size=5,
            repetition_penalty=1.05,
            initial_prompt=SPEAKER_PROMPTS.get(speaker, PROMPT),
            word_timestamps=True,
            chunk_length=15,
            max_new_tokens=64,
            prepend_punctuations='"\'“¿([{-',
            append_punctuations='"\'.,!?:;)]}',
        )

        info_language = getattr(info, "language", "en")
        info_probability = max(
            info_probability,
            float(getattr(info, "language_probability", 0.0) or 0.0),
        )
        for segment in segments_iter:
            entries.extend(segment_to_entries(segment, speaker, left, right))

    entries.sort(key=lambda item: (item["start"], item["end"], item["speaker"]))
    log(f"Finished {path.name}: {len(entries)} transcript lines")
    return {
        "file": path.name,
        "duration": round(duration, 2),
        "language": info_language,
        "language_probability": round(info_probability, 3),
        "entries": entries,
    }


def build_pdf(result: dict) -> None:
    log(f"Building PDF: {PDF_PATH}")
    doc = SimpleDocTemplate(
        str(PDF_PATH),
        pagesize=A4,
        leftMargin=1.65 * cm,
        rightMargin=1.65 * cm,
        topMargin=1.35 * cm,
        bottomMargin=1.35 * cm,
        title="English Transcriptions - Aula 10-05-26",
        author="Codex",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TitleCentered",
        parent=styles["Title"],
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
        spaceAfter=10,
    )
    subtitle_style = ParagraphStyle(
        "Subtitle",
        parent=styles["Normal"],
        alignment=TA_CENTER,
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#555555"),
        spaceAfter=14,
    )
    file_style = ParagraphStyle(
        "FileHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=15,
        spaceBefore=8,
        spaceAfter=6,
    )
    normal_style = ParagraphStyle(
        "TranscriptLine",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9.3,
        leading=12.4,
    )
    note_style = ParagraphStyle(
        "Note",
        parent=styles["BodyText"],
        fontName="Helvetica-Oblique",
        fontSize=8.2,
        leading=10.5,
        textColor=colors.HexColor("#666666"),
    )

    story = [
        Paragraph("English Transcriptions - Aula 10-05-26", title_style),
        Paragraph(
            "Speaker labels: Alex = male voice / left channel. Minicle = female voice / right channel. "
            "Only speech that the model could understand with reasonable confidence is included.",
            subtitle_style,
        ),
    ]

    summary_data = [
        ["Source folder", html.escape(str(AUDIO_DIR))],
        ["Audio files", str(len(result.get("files", [])))],
        ["Model", html.escape(result.get("model", MODEL_NAME))],
        ["Mode", "Separate stereo channels"],
        ["Generated", html.escape(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))],
    ]
    table = Table(summary_data, colWidths=[3.2 * cm, 13.0 * cm], hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("FONT", (0, 0), (-1, -1), "Helvetica", 8),
                ("FONT", (0, 0), (0, -1), "Helvetica-Bold", 8),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#333333")),
                ("TEXTCOLOR", (1, 0), (1, -1), colors.HexColor("#555555")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.extend([table, Spacer(1, 10)])

    for index, item in enumerate(result.get("files", []), start=1):
        if index > 1:
            story.append(Spacer(1, 8))
        duration = mmss(item.get("duration", 0))
        story.append(Paragraph(f"{html.escape(item.get('file', 'audio'))} ({duration})", file_style))
        entries = item.get("entries", [])
        if not entries:
            story.append(Paragraph("No clear English speech detected in this audio.", note_style))
            continue
        for entry in entries:
            ts = f"{mmss(entry['start'])}-{mmss(entry['end'])}"
            speaker = html.escape(entry["speaker"])
            text = html.escape(entry["text"])
            story.append(
                Paragraph(
                    f'<font color="#777777">[{ts}]</font> <b>{speaker}:</b> {text}',
                    normal_style,
                )
            )

        if index in {9, 18} and index != len(result.get("files", [])):
            story.append(PageBreak())

    doc.build(story)
    log("PDF created")


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    log("Starting transcription job")
    log(f"Audio folder: {AUDIO_DIR}")
    log(f"Output PDF: {PDF_PATH}")
    files = audio_files()

    result = load_existing()
    if result.get("model") != MODEL_NAME or result.get("mode") != TRANSCRIPTION_MODE:
        log(f"JSON settings differ from requested run; starting fresh with {MODEL_NAME}")
        result = {
            "source_folder": str(AUDIO_DIR),
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "model": MODEL_NAME,
            "mode": TRANSCRIPTION_MODE,
            "speaker_mapping": {
                "left_channel": "Alex",
                "right_channel": "Minicle",
            },
            "files": [],
        }

    completed = {item.get("file") for item in result.get("files", [])}
    pending = [path for path in files if path.name not in completed]
    log(f"Files total: {len(files)}; completed: {len(completed)}; pending: {len(pending)}")

    log(f"Loading Whisper model: {MODEL_NAME}")
    start = time.time()
    model = WhisperModel(MODEL_NAME, device="cpu", compute_type="int8", cpu_threads=8)
    log(f"Model loaded in {time.time() - start:.1f}s")

    for number, path in enumerate(pending, start=1):
        started = time.time()
        try:
            item = transcribe_file(model, path)
            result.setdefault("files", []).append(item)
            result["updated_at"] = datetime.now().isoformat(timespec="seconds")
            save_result(result)
            log(f"Saved checkpoint after {path.name} ({time.time() - started:.1f}s)")
        except Exception as exc:
            log(f"ERROR while processing {path.name}: {exc}")
            log(traceback.format_exc())
            save_result(result)
            return 1

    order = {path.name: idx for idx, path in enumerate(files)}
    result["files"] = sorted(result.get("files", []), key=lambda item: order.get(item.get("file"), 9999))
    result["updated_at"] = datetime.now().isoformat(timespec="seconds")
    save_result(result)
    build_pdf(result)
    log("Job complete")
    return 0


if __name__ == "__main__":
    sys.exit(main())
