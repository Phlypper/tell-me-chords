from __future__ import annotations

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from llm_normalize import normalize_chord_name
from chords import find_voicings

app = FastAPI(title="tell-me-chords")

# In dev, allow Vite + Tauri webview
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class Voicing(BaseModel):
    name: str
    tuning: list[str]
    frets: list[int | None]  # low->high; None=muted
    notes: list[str]  # low->high; "x" for muted
    inversion: str
    difficulty: int
    span: int
    start_fret: int


class ChordResponse(BaseModel):
    query: str
    normalized: str
    chord_tones: list[str]
    voicings: list[Voicing]


class NormalizeResponse(BaseModel):
    input: str
    normalized: str
    confidence: float
    explanation: str
    used: str


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/normalize", response_model=NormalizeResponse)
def normalize(
    name: str = Query(..., min_length=1, max_length=128)
) -> NormalizeResponse:
    r = normalize_chord_name(name)
    return NormalizeResponse(
        input=name,
        normalized=r["normalized"],
        confidence=r["confidence"],
        explanation=r["explanation"],
        used=r.get("used", "none"),
    )


@app.get("/chords", response_model=ChordResponse)
def get_chord(
    name: str = Query(..., min_length=1, max_length=64),
    max_results: int = Query(10, ge=1, le=30),
    max_fret: int = Query(12, ge=5, le=20),
    max_span: int = Query(5, ge=3, le=8),
    min_start_fret: int = Query(0, ge=0, le=20),
    max_start_fret: int = Query(20, ge=0, le=20),
    strict: bool = Query(False),
) -> ChordResponse:
    norm = normalize_chord_name(name)
    query = norm["normalized"] if norm["normalized"] else name

    result = find_voicings(
        chord_name=query,
        max_results=max_results,
        max_fret=max_fret,
        max_span=max_span,
        min_start_fret=min_start_fret,
        max_start_fret=max_start_fret,
        strict=strict,
    )

    result["query"] = name
    result["normalized"] = result.get("normalized", query)
    return ChordResponse(**result)
