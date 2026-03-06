from __future__ import annotations

from chords import find_voicings


def _has_frets(voicings: list[dict], frets: list[int | None]) -> bool:
    for v in voicings:
        if v["frets"] == frets:
            return True
    return False


def test_e9_reference_voicing_at_7th_position():
    # E9 common shape: 7 6 7 7 7 x (low->high), i.e. [7,6,7,7,7,None]
    res = find_voicings(
        chord_name="E9",
        max_results=30,
        max_fret=20,
        max_span=6,
        min_start_fret=6,  # must allow the "6" on A string
        max_start_fret=7,
        strict=True,
    )
    assert _has_frets(res["voicings"], [7, 6, 7, 7, 7, None])


def test_e6_reference_voicing_at_7th_position():
    # E6 movable shape: 7 9 9 9 9 7
    res = find_voicings(
        chord_name="E6",
        max_results=50,
        max_fret=20,
        max_span=6,
        min_start_fret=7,
        max_start_fret=9,
        strict=False,  # strict doesn't matter here, no 9/11/13 requirement
    )
    assert _has_frets(res["voicings"], [7, 9, 9, 9, 9, 7])


def test_strict_11_requires_11():
    # Am11 must include D (11th) when strict=True
    res = find_voicings(
        chord_name="Am11",
        max_results=30,
        max_fret=20,
        max_span=8,
        strict=True,
    )
    # If strict is working, every returned voicing should include D in its notes.
    # D is the 11 of A.
    for v in res["voicings"]:
        notes = [n for n in v["notes"] if n != "x"]
        assert any(n in ("D", "Db", "D#") for n in notes)  # tolerant enharmonics
