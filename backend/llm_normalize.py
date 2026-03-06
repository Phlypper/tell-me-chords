from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass
from typing import Optional, TypedDict
import urllib.request


class NormalizeResult(TypedDict):
    normalized: str
    confidence: float
    explanation: str
    used: str  # "symbolic" | "heuristic" | "llm" | "none"


# -------------------------
# Fast checks / auto-detect
# -------------------------

# “Already normalized enough” (symbolic chord label)
# Examples: G#m7b5, Bbmaj9, D7#9, Fsus4, Cdim7, Aaug, Em, G
SYMBOLIC_RE = re.compile(
    r"^[A-G][#b]?(maj|m|min|dim|aug|sus2|sus4)?[0-9A-Za-z#b+\-\/]*$"
)

# English-y input usually contains spaces/words
LIKELY_ENGLISH_RE = re.compile(r"[a-zA-Z]{3,}|\s")


def is_symbolic(text: str) -> bool:
    t = text.strip()
    if not t:
        return False
    return bool(SYMBOLIC_RE.match(t))


# -------------------------
# Heuristic normalization
# -------------------------

_WORD_MAP = {
    " sharp ": "#",
    " flat ": "b",
    " major ": "maj",
    " minor ": "m",
    " diminished ": "dim",
    " augmented ": "aug",
    " dominant ": "7",
}


def heuristic_normalize(text: str) -> Optional[str]:
    t = text.strip().lower()
    if not t:
        return None

    # If it already looks symbolic, keep it as-is
    if is_symbolic(text.strip()):
        return text.strip()

    # Basic root parsing: "g sharp ..." / "b flat ..." / "f# ..." / "bb" not supported here
    m = re.match(r"^\s*([a-g])\s*(sharp|flat)?\s*(.*)$", t)
    if not m:
        return None

    root = m.group(1).upper()
    acc = m.group(2)
    rest = (m.group(3) or "").strip()

    if acc == "sharp":
        root += "#"
    elif acc == "flat":
        root += "b"

    # Common phrases first (helps jazz chords a lot)
    rest = rest.replace("minor seven flat five", "m7b5")
    rest = rest.replace("seven flat five", "m7b5")
    rest = rest.replace("half diminished", "m7b5")
    rest = rest.replace("half-diminished", "m7b5")

    # Normalize spacing so replacements work
    rest = " " + re.sub(r"\s+", " ", rest) + " "

    # Word replacements
    for k, v in _WORD_MAP.items():
        rest = rest.replace(k, v)

    # Some extra common bits
    rest = rest.replace(" major seven ", " maj7 ")
    rest = rest.replace(" minor seven ", " m7 ")
    rest = rest.replace(" minor nine ", " m9 ")
    rest = rest.replace(" major nine ", " maj9 ")
    rest = rest.replace(" eleven ", " 11 ")
    rest = rest.replace(" thirteen ", " 13 ")
    rest = rest.replace(" nine ", " 9 ")
    rest = rest.replace(" seven ", " 7 ")
    rest = rest.replace(" six ", " 6 ")
    rest = rest.replace(" sus 2 ", " sus2 ")
    rest = rest.replace(" sus 4 ", " sus4 ")
    rest = rest.replace(" add nine ", " add9 ")
    rest = rest.replace(" flat five ", " b5 ")
    rest = rest.replace(" sharp five ", " #5 ")
    rest = rest.replace(" flat nine ", " b9 ")
    rest = rest.replace(" sharp nine ", " #9 ")

    rest = rest.strip().replace(" ", "")

    out = f"{root}{rest}"
    if is_symbolic(out):
        return out

    return None


# -------------------------
# LLM client (OpenAI-compatible)
# -------------------------


@dataclass(frozen=True)
class LLMConfig:
    base_url: str  # e.g. http://127.0.0.1:8080/v1
    api_key: Optional[str]
    model: str
    timeout_s: int = 30


def _post_json(url: str, payload: dict, headers: dict, timeout_s: int) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        return json.loads(resp.read().decode("utf-8"))


def llm_normalize(text: str, cfg: LLMConfig) -> NormalizeResult:
    system = (
        "You convert English guitar chord names into a compact symbolic chord label.\n"
        "Return ONLY valid JSON.\n\n"
        "Rules:\n"
        "- Root note must be A–G with optional # or b (e.g., G#, Bb).\n"
        "- Use: maj, m, dim, aug, sus2, sus4, add9.\n"
        "- Use extensions: 6, 7, maj7, 9, 11, 13.\n"
        "- Use alterations like: b5, #5, b9, #9.\n"
        "- For half-diminished seventh: m7b5.\n\n"
        "Output JSON schema:\n"
        '{ "normalized": string, "confidence": number, "explanation": string }\n'
    )

    user = f"Normalize this chord name:\n{text}"

    payload = {
        "model": cfg.model,
        "temperature": 0.0,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "response_format": {"type": "json_object"},
    }

    headers = {"Content-Type": "application/json"}
    if cfg.api_key:
        headers["Authorization"] = f"Bearer {cfg.api_key}"

    url = cfg.base_url.rstrip("/") + "/chat/completions"
    raw = _post_json(url, payload, headers, cfg.timeout_s)

    content = raw["choices"][0]["message"]["content"]
    obj = json.loads(content)

    normalized = str(obj.get("normalized", "")).strip()
    confidence = float(obj.get("confidence", 0.0))
    explanation = str(obj.get("explanation", "")).strip()

    if not is_symbolic(normalized):
        return {
            "normalized": "",
            "confidence": 0.0,
            "explanation": "LLM returned invalid format.",
            "used": "llm",
        }

    return {
        "normalized": normalized,
        "confidence": confidence,
        "explanation": explanation,
        "used": "llm",
    }


# -------------------------
# Caching (in-memory TTL)
# -------------------------

_CACHE: dict[str, tuple[float, NormalizeResult]] = {}
CACHE_TTL_SECONDS = int(os.getenv("CHORD_NORM_CACHE_TTL", "86400"))  # 1 day default


def _cache_get(key: str) -> Optional[NormalizeResult]:
    v = _CACHE.get(key)
    if not v:
        return None
    ts, res = v
    if (time.time() - ts) > CACHE_TTL_SECONDS:
        _CACHE.pop(key, None)
        return None
    return res


def _cache_set(key: str, res: NormalizeResult) -> None:
    _CACHE[key] = (time.time(), res)


def normalize_chord_name(text: str) -> NormalizeResult:
    """
    Strategy:
    1) If already symbolic -> return immediately.
    2) Try heuristic.
    3) If heuristic fails AND LLM is configured -> call LLM.
    4) Cache results for repeated queries.
    """
    raw = text.strip()
    if not raw:
        return {
            "normalized": "",
            "confidence": 0.0,
            "explanation": "Empty input.",
            "used": "none",
        }

    cache_key = raw.lower()
    cached = _cache_get(cache_key)
    if cached:
        return cached

    if is_symbolic(raw):
        res = {
            "normalized": raw,
            "confidence": 1.0,
            "explanation": "Already symbolic.",
            "used": "symbolic",
        }
        _cache_set(cache_key, res)
        return res

    h = heuristic_normalize(raw)
    if h:
        res = {
            "normalized": h,
            "confidence": 0.85,
            "explanation": "Heuristic normalization.",
            "used": "heuristic",
        }
        _cache_set(cache_key, res)
        return res

    # Only try LLM if it looks like English AND env vars are set
    if not LIKELY_ENGLISH_RE.search(raw):
        res = {
            "normalized": "",
            "confidence": 0.0,
            "explanation": "Not symbolic and not English-like.",
            "used": "none",
        }
        _cache_set(cache_key, res)
        return res

    base_url = os.getenv("CHORD_LLM_BASE_URL", "").strip()
    model = os.getenv("CHORD_LLM_MODEL", "").strip()
    api_key = os.getenv("CHORD_LLM_API_KEY", "").strip() or None

    if not base_url or not model:
        res = {
            "normalized": "",
            "confidence": 0.0,
            "explanation": "LLM not configured.",
            "used": "none",
        }
        _cache_set(cache_key, res)
        return res

    cfg = LLMConfig(base_url=base_url, api_key=api_key, model=model)
    res = llm_normalize(raw, cfg)
    _cache_set(cache_key, res)
    return res
