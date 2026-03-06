from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional, Literal, Tuple


STANDARD_TUNING = ["E2", "A2", "D3", "G3", "B3", "E4"]  # low->high


NOTE_TO_PC = {
    "C": 0,
    "B#": 0,
    "C#": 1,
    "Db": 1,
    "D": 2,
    "D#": 3,
    "Eb": 3,
    "E": 4,
    "Fb": 4,
    "E#": 5,
    "F": 5,
    "F#": 6,
    "Gb": 6,
    "G": 7,
    "G#": 8,
    "Ab": 8,
    "A": 9,
    "A#": 10,
    "Bb": 10,
    "B": 11,
    "Cb": 11,
}

PC_TO_NAME_SHARP = {
    0: "C",
    1: "C#",
    2: "D",
    3: "D#",
    4: "E",
    5: "F",
    6: "F#",
    7: "G",
    8: "G#",
    9: "A",
    10: "A#",
    11: "B",
}
PC_TO_NAME_FLAT = {
    0: "C",
    1: "Db",
    2: "D",
    3: "Eb",
    4: "E",
    5: "F",
    6: "Gb",
    7: "G",
    8: "Ab",
    9: "A",
    10: "Bb",
    11: "B",
}


def _pc_name(pc: int, prefer_flats: bool) -> str:
    pc = pc % 12
    return PC_TO_NAME_FLAT[pc] if prefer_flats else PC_TO_NAME_SHARP[pc]


def _strip_octave(note: str) -> str:
    return re.sub(r"\d+$", "", note)


def _note_to_pc(note: str) -> int:
    base = _strip_octave(note)
    if base not in NOTE_TO_PC:
        raise ValueError(f"Unknown note: {note}")
    return NOTE_TO_PC[base]


def _string_open_pc(tuning_note: str) -> int:
    return _note_to_pc(tuning_note)


# ----------------------------
# Parsing (basic chord + slash)
# ----------------------------


@dataclass(frozen=True)
class ParsedChord:
    root_pc: int
    root_name: str
    quality: str
    modifiers: list[str]
    prefer_flats: bool


CHORD_RE = re.compile(r"^\s*(?P<root>[A-Ga-g])(?P<accidental>[#b]?)\s*(?P<body>.*)$")

# Right side of slash can be NOTE or CHORD
SlashKind = Literal["none", "bass_note", "bass_chord"]


@dataclass(frozen=True)
class ParsedSlashChord:
    raw: str
    top: ParsedChord
    kind: SlashKind
    bass_note_pc: Optional[int] = None
    bass_note_name: Optional[str] = None
    bass_chord: Optional[ParsedChord] = None


def parse_chord_name(chord_name: str) -> ParsedChord:
    m = CHORD_RE.match(chord_name)
    if not m:
        raise ValueError("Could not parse chord root.")

    root_letter = m.group("root").upper()
    acc = m.group("accidental") or ""
    root = root_letter + acc
    body = (m.group("body") or "").strip()

    if root not in NOTE_TO_PC:
        raise ValueError(f"Unknown root: {root}")

    prefer_flats = "b" in root

    body = body.replace("Δ", "maj")
    body = body.replace("°", "dim")
    body = body.replace("ø", "m7b5")

    quality = "maj"
    modifiers: list[str] = []

    lowered = body.lower()

    if lowered.startswith(("min", "m", "-")) and not lowered.startswith("maj"):
        quality = "min"
        if lowered.startswith("m"):
            lowered = lowered[1:]
        if lowered.startswith("min"):
            lowered = lowered[3:]
        if lowered.startswith("-"):
            lowered = lowered[1:]

    if lowered.startswith("maj"):
        quality = "maj"
        lowered = lowered[3:]

    if lowered.startswith("dim"):
        quality = "dim"
        lowered = lowered[3:]
    if lowered.startswith(("aug", "+")):
        quality = "aug"
        lowered = lowered[3:] if lowered.startswith("aug") else lowered[1:]

    token_pat = re.compile(
        r"(sus2|sus4|add9|add2|add4|6|7|9|11|13|maj7|m7b5|dim7|b9|#9|b5|#5)"
    )
    for tok in token_pat.findall(lowered):
        modifiers.append(tok)

    root_pc = NOTE_TO_PC[root]
    return ParsedChord(
        root_pc=root_pc,
        root_name=root,
        quality=quality,
        modifiers=modifiers,
        prefer_flats=prefer_flats,
    )


def _canonical_note_name(s: str) -> Optional[str]:
    """
    Returns canonical NOTE name if s is a valid note name (case-insensitive),
    otherwise None.
    """
    t = s.strip()
    if not t:
        return None
    # Normalize "g#" -> "G#", "bb" not supported (by design)
    root = t[0].upper()
    acc = t[1:] if len(t) > 1 else ""
    acc = acc.replace("♯", "#").replace("♭", "b")
    cand = root + acc
    return cand if cand in NOTE_TO_PC else None


def _is_bare_note(s: str) -> bool:
    return _canonical_note_name(s) is not None


def parse_slash_chord(chord_name: str) -> ParsedSlashChord:
    raw = chord_name.strip()
    if "/" not in raw:
        top = parse_chord_name(raw)
        return ParsedSlashChord(raw=raw, top=top, kind="none")

    left, right = [p.strip() for p in raw.split("/", 1)]
    if not left:
        raise ValueError("Missing chord before '/'")
    if not right:
        raise ValueError("Missing bass after '/'")

    top = parse_chord_name(left)

    note_name = _canonical_note_name(right)
    if note_name is not None:
        pc = NOTE_TO_PC[note_name]
        return ParsedSlashChord(
            raw=raw,
            top=top,
            kind="bass_note",
            bass_note_pc=pc,
            bass_note_name=note_name,
        )

    # Otherwise treat as bass chord (polychord)
    bass_chord = parse_chord_name(right)
    return ParsedSlashChord(raw=raw, top=top, kind="bass_chord", bass_chord=bass_chord)


# ----------------------------
# Pitch-class sets for chords
# ----------------------------


def chord_pcs(parsed: ParsedChord) -> list[int]:
    r = parsed.root_pc

    if parsed.quality == "maj":
        pcs = [r, (r + 4) % 12, (r + 7) % 12]
    elif parsed.quality == "min":
        pcs = [r, (r + 3) % 12, (r + 7) % 12]
    elif parsed.quality == "dim":
        pcs = [r, (r + 3) % 12, (r + 6) % 12]
    elif parsed.quality == "aug":
        pcs = [r, (r + 4) % 12, (r + 8) % 12]
    else:
        pcs = [r, (r + 4) % 12, (r + 7) % 12]

    # Sus replaces 3rd
    if "sus2" in parsed.modifiers:
        pcs = [r, (r + 2) % 12, pcs[-1]]
    if "sus4" in parsed.modifiers:
        pcs = [r, (r + 5) % 12, pcs[-1]]

    # Adds
    if "add9" in parsed.modifiers or "add2" in parsed.modifiers:
        pcs.append((r + 2) % 12)
    if "add4" in parsed.modifiers:
        pcs.append((r + 5) % 12)

    # Extensions
    if "6" in parsed.modifiers:
        pcs.append((r + 9) % 12)

    if "maj7" in parsed.modifiers:
        pcs.append((r + 11) % 12)
    elif (
        ("7" in parsed.modifiers)
        or ("9" in parsed.modifiers)
        or ("11" in parsed.modifiers)
        or ("13" in parsed.modifiers)
    ):
        pcs.append((r + 10) % 12)

    if "9" in parsed.modifiers:
        pcs.append((r + 2) % 12)
    if "11" in parsed.modifiers:
        pcs.append((r + 5) % 12)
    if "13" in parsed.modifiers:
        pcs.append((r + 9) % 12)

    if "m7b5" in parsed.modifiers:
        pcs = [r, (r + 3) % 12, (r + 6) % 12, (r + 10) % 12]

    if "dim7" in parsed.modifiers:
        pcs = [r, (r + 3) % 12, (r + 6) % 12, (r + 9) % 12]

    # Alterations
    if "b5" in parsed.modifiers:
        pcs = [((r + 6) % 12) if pc == (r + 7) % 12 else pc for pc in pcs]
    if "#5" in parsed.modifiers:
        pcs = [((r + 8) % 12) if pc == (r + 7) % 12 else pc for pc in pcs]

    if "b9" in parsed.modifiers:
        pcs.append((r + 1) % 12)
    if "#9" in parsed.modifiers:
        pcs.append((r + 3) % 12)

    # Unique preserve order
    unique: list[int] = []
    for pc in pcs:
        if pc not in unique:
            unique.append(pc)
    return unique


def _required_extension_pcs(parsed: ParsedChord) -> set[int]:
    """
    For strict mode:
    - If chord explicitly includes 9, require 9 (root+2)
    - If includes 11, require 11 (root+5)
    - If includes 13, require 13 (root+9)
    Note: we do NOT treat add9/add2 as "9 chord".
    """
    r = parsed.root_pc
    req: set[int] = set()
    if "9" in parsed.modifiers:
        req.add((r + 2) % 12)
    if "11" in parsed.modifiers:
        req.add((r + 5) % 12)
    if "13" in parsed.modifiers:
        req.add((r + 9) % 12)
    return req


def _is_dominant_family(parsed: ParsedChord) -> bool:
    """
    Treat as dominant-family if it has 7/9/11/13 (or b9/#9) but NOT maj7 and NOT minor quality.
    """
    if parsed.quality == "min":
        return False
    if "maj7" in parsed.modifiers:
        return False
    return any(x in parsed.modifiers for x in ("7", "9", "11", "13", "b9", "#9"))


# ----------------------------
# Voicing search + validation
# ----------------------------


@dataclass
class Voicing:
    frets: list[Optional[int]]  # low->high, None muted
    notes: list[str]  # "x" for muted
    start_fret: int
    span: int
    difficulty: int
    inversion: str


def _compute_inversion(root_pc: int, bass_pc: int) -> str:
    if bass_pc == root_pc:
        return "root position"
    interval = (bass_pc - root_pc) % 12
    if interval in (3, 4):
        return "1st inversion"
    if interval in (6, 7, 8):
        return "2nd inversion"
    if interval in (9, 10, 11):
        return "3rd inversion"
    return "inversion"


def _candidate_frets_for_string(
    open_pc: int, chord_set: set[int], max_fret: int
) -> list[Optional[int]]:
    out: list[Optional[int]] = [None]
    for f in range(0, max_fret + 1):
        pc = (open_pc + f) % 12
        if pc in chord_set:
            out.append(f)
    return out


def _voicing_metrics(frets: list[Optional[int]]) -> tuple[int, int, int]:
    played = [f for f in frets if f is not None]
    if not played:
        return (0, 0, 999)

    non_open = [f for f in played if f > 0]
    start_fret = min(non_open) if non_open else 0

    span = max(played) - min(played)

    mutes = sum(1 for f in frets if f is None)
    opens = sum(1 for f in frets if f == 0)

    difficulty = (mutes * 3) + (span * 2) + max(0, start_fret - 1) - opens
    return (start_fret, span, difficulty)


def _sounded_pcs_for_frets(
    frets: list[Optional[int]], tuning: list[str], prefer_flats: bool
) -> tuple[list[int], list[str], list[Optional[int]]]:
    pcs: list[int] = []
    notes: list[str] = []
    pcs_by_string: list[Optional[int]] = []
    for i, f in enumerate(frets):
        if f is None:
            notes.append("x")
            pcs_by_string.append(None)
            continue
        pc = (_string_open_pc(tuning[i]) + f) % 12
        pcs.append(pc)
        pcs_by_string.append(pc)
        notes.append(_pc_name(pc, prefer_flats))
    return pcs, notes, pcs_by_string


def normalize_chord_label(parsed: ParsedChord) -> str:
    # Keep your existing convention (it’s fine)
    root = parsed.root_name.upper().replace("B", "b").replace("#", "#")

    qual = ""
    if parsed.quality == "min":
        qual = "m"
    elif parsed.quality == "dim":
        qual = "dim"
    elif parsed.quality == "aug":
        qual = "aug"

    mods = []
    order = [
        "maj7",
        "7",
        "6",
        "9",
        "11",
        "13",
        "sus2",
        "sus4",
        "add9",
        "add2",
        "add4",
        "m7b5",
        "dim7",
        "b5",
        "#5",
        "b9",
        "#9",
    ]
    for m in order:
        if m in parsed.modifiers:
            mods.append(m)

    if "m7b5" in mods:
        qual = "m7b5"
        mods = [x for x in mods if x != "m7b5"]

    return f"{root}{qual}{''.join(mods)}"


def _dominant_required_pcs(parsed: ParsedChord) -> Tuple[int, int]:
    """
    For dom-family: require 3rd + b7.
    """
    r = parsed.root_pc
    third = (r + 4) % 12
    b7 = (r + 10) % 12
    return third, b7


def find_voicings(
    chord_name: str,
    max_results: int = 10,
    max_fret: int = 12,
    max_span: int = 5,
    tuning: list[str] = STANDARD_TUNING,
    min_start_fret: int = 0,
    max_start_fret: int = 20,
    strict: bool = False,
    *,
    jazz_mode: bool = False,
    allow_root_omit: bool = False,
    require_dom_3rd_7th: bool = True,
    max_mutes: int = 3,
    min_sounding: int = 4,
) -> dict:
    """
    Upgrades:
    - Supports slash bass note: "G/C" (forces lowest sounding note to be C)
    - Supports polychord: "F#/Am" (requires Am tones in low strings and F# chord tones overall)
    - Constraints:
        - max_mutes caps muted strings
        - min_sounding requires a minimum number of played strings
          (shell grips are allowed only if caller lowers this intentionally)
    - Jazz behavior:
        - allow_root_omit=True lets valid rootless voicings pass (esp. 7th chords)
        - require_dom_3rd_7th=True prevents E9 degrading into no-3rd/no-7 shapes
    """
    parsed_slash = parse_slash_chord(chord_name)
    top = parsed_slash.top

    top_pcs = chord_pcs(top)
    top_set = set(top_pcs)

    required_ext = _required_extension_pcs(top) if strict else set()

    # Candidate pitch set for generating frets:
    # - normal or bass-note slash: just top chord tones
    # - polychord: union tones (so search space includes both)
    union_set = set(top_set)
    bass_set: set[int] = set()
    if parsed_slash.kind == "bass_chord" and parsed_slash.bass_chord is not None:
        bass_pcs = chord_pcs(parsed_slash.bass_chord)
        bass_set = set(bass_pcs)
        union_set |= bass_set

    string_opens = [_string_open_pc(n) for n in tuning]
    candidates = [
        _candidate_frets_for_string(open_pc, union_set, max_fret)
        for open_pc in string_opens
    ]

    best: list[Voicing] = []

    def backtrack(idx: int, current: list[Optional[int]]) -> None:
        nonlocal best

        if idx == 6:
            played = [f for f in current if f is not None]
            if len(played) < min_sounding:
                return

            mutes = sum(1 for f in current if f is None)
            if mutes > max_mutes:
                return

            sounded_pcs, notes, pcs_by_string = _sounded_pcs_for_frets(
                current, tuning, top.prefer_flats
            )
            distinct = set(sounded_pcs)

            # basic validity
            if len(distinct) < 3:
                return

            # Root requirement (unless root omission allowed in jazz mode)
            if not (jazz_mode and allow_root_omit):
                if top.root_pc not in distinct:
                    return

            # strict mode: require explicit extensions for TOP chord
            if required_ext and not required_ext.issubset(distinct):
                return

            # Dominant-family: require 3rd + b7 (guide tones), regardless of root omission
            if require_dom_3rd_7th and _is_dominant_family(top):
                third, b7 = _dominant_required_pcs(top)
                if third not in distinct or b7 not in distinct:
                    return

            # Slash handling
            if parsed_slash.kind == "bass_note":
                # Lowest sounding string (first non-muted) must equal that pitch class
                target_bass = parsed_slash.bass_note_pc
                if target_bass is None:
                    return
                lowest_pc: Optional[int] = None
                for pc in pcs_by_string:  # low->high
                    if pc is not None:
                        lowest_pc = pc
                        break
                if lowest_pc is None or lowest_pc != target_bass:
                    return

            elif parsed_slash.kind == "bass_chord":
                # Polychord rule of thumb:
                # - Low register (E,A,D) should contain >=2 distinct tones from bass chord
                # - Overall voicing must contain >=3 tones from TOP chord
                if not bass_set:
                    return

                low_pcs = {p for p in pcs_by_string[:3] if p is not None}
                hi_pcs = {p for p in pcs_by_string[3:] if p is not None}

                if len(low_pcs.intersection(bass_set)) < 2:
                    return

                if len(distinct.intersection(top_set)) < 3:
                    return

                # Encourage separation, but don't hard-fail if the voicing is otherwise excellent.
                # (Some usable polychord grips bunch tones.)
                if len(hi_pcs.intersection(top_set)) < 1 and len(hi_pcs) >= 2:
                    return

            start_fret, span, difficulty = _voicing_metrics(current)
            if span > max_span:
                return

            # position filter
            if start_fret < min_start_fret or start_fret > max_start_fret:
                return

            bass_pc: Optional[int] = None
            for i, f in enumerate(current):
                if f is not None:
                    bass_pc = (_string_open_pc(tuning[i]) + f) % 12
                    break

            inversion = _compute_inversion(
                top.root_pc, bass_pc if bass_pc is not None else top.root_pc
            )

            best.append(
                Voicing(
                    frets=current[:],
                    notes=notes,
                    start_fret=start_fret,
                    span=span,
                    difficulty=difficulty,
                    inversion=inversion,
                )
            )
            return

        for f in candidates[idx]:
            current.append(f)

            played_now = [x for x in current if x is not None]
            if played_now:
                if (max(played_now) - min(played_now)) > max_span:
                    current.pop()
                    continue

            # Early prune: if already too many mutes, stop exploring
            mutes_now = sum(1 for x in current if x is None)
            if mutes_now > max_mutes:
                current.pop()
                continue

            backtrack(idx + 1, current)
            current.pop()

    backtrack(0, [])

    # cluster results toward requested min_start_fret
    best.sort(
        key=lambda v: (
            v.difficulty,
            abs(v.start_fret - min_start_fret),
            v.start_fret,
            v.span,
        )
    )

    seen = set()
    out: list[dict] = []

    label_top = normalize_chord_label(top)
    label = label_top
    if parsed_slash.kind == "bass_note" and parsed_slash.bass_note_name:
        label = f"{label_top}/{parsed_slash.bass_note_name}"
    elif parsed_slash.kind == "bass_chord" and parsed_slash.bass_chord:
        label = f"{label_top}/{normalize_chord_label(parsed_slash.bass_chord)}"

    for v in best:
        key = tuple(-1 if f is None else f for f in v.frets)
        if key in seen:
            continue
        seen.add(key)

        out.append(
            {
                "name": f"{label} ({v.inversion})",
                "tuning": tuning,
                "frets": v.frets,
                "notes": v.notes,
                "inversion": v.inversion,
                "difficulty": v.difficulty,
                "span": v.span,
                "start_fret": v.start_fret,
            }
        )
        if len(out) >= max_results:
            break

    # chord tones reporting:
    chord_tones = [_pc_name(pc, top.prefer_flats) for pc in top_pcs]
    if parsed_slash.kind == "bass_chord" and parsed_slash.bass_chord is not None:
        chord_tones = chord_tones + [
            _pc_name(pc, parsed_slash.bass_chord.prefer_flats)
            for pc in chord_pcs(parsed_slash.bass_chord)
        ]

    return {
        "query": chord_name,
        "normalized": label,
        "chord_tones": chord_tones,
        "voicings": out,
        "meta": {
            "slash_kind": parsed_slash.kind,
            "jazz_mode": jazz_mode,
            "allow_root_omit": allow_root_omit,
            "require_dom_3rd_7th": require_dom_3rd_7th,
            "strict_ext": strict,
            "max_mutes": max_mutes,
            "min_sounding": min_sounding,
        },
    }
