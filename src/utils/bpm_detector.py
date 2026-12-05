"""
RhythiaFinder - BPM Detector
Heuristic and mathematical BPM estimator from rhythm game note timestamps.
Supports both SSPM tuples (x, y, ms) and Rhythia .rhm dicts ({"Time": ms, "X": x, "Y": y}).
"""

from __future__ import annotations

import re
from collections import Counter
from typing import List, Tuple, Optional, Any


def extract_bpm_from_text(text: str) -> Optional[float]:
    """
    Attempts to extract explicit BPM from song titles, tags or descriptions.
    Examples:
      - "Camellia - GHOST (220 BPM)" -> 220.0
      - "Freedom Dive [222.22 bpm]" -> 222.22
      - "USAO - Cthulhu [BPM 200]" -> 200.0
    """
    if not text:
        return None
    patterns = [
        r'(?:\[|\(|\s)BPM[:\s]*([0-9]{2,3}(?:\.[0-9]+)?)(?:\]|\)|\s|$)',
        r'(?:\[|\()([0-9]{2,3}(?:\.[0-9]+)?)\s*BPM(?:\]|\))',
        r'\b([0-9]{2,3})\s*bpm\b',
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            try:
                val = float(match.group(1))
                if 40.0 <= val <= 450.0:
                    return round(val, 2)
            except ValueError:
                pass
    return None


def _extract_note_timestamp(note: Any) -> Optional[int]:
    try:
        if isinstance(note, dict):
            for k in ("Time", "time", "ms", "t"):
                if k in note:
                    return int(float(note[k]))
            return None
        if isinstance(note, (list, tuple)):
            return int(note[2]) if len(note) >= 3 else int(note[-1])
        if hasattr(note, "time"):
            return int(getattr(note, "time"))
        if hasattr(note, "Time"):
            return int(getattr(note, "Time"))
    except (ValueError, TypeError, IndexError):
        return None
    return None


def calculate_bpm_from_notes(notes: List[Any]) -> float:
    """
    Calculates the most probable musical tempo (BPM) from note timestamps.
    """
    if not notes or len(notes) < 4:
        return 0.0

    timestamps = []
    for n in notes:
        ts = _extract_note_timestamp(n)
        if ts is not None:
            timestamps.append(ts)

    if len(timestamps) < 4:
        return 0.0

    timestamps.sort()

    # Calculate time deltas between adjacent notes
    deltas = []
    for i in range(len(timestamps) - 1):
        dt = timestamps[i + 1] - timestamps[i]
        # Ignore simultaneous chords (dt < 20ms) and very long breaks (> 2500ms)
        if 20 <= dt <= 2500:
            deltas.append(dt)

    if not deltas:
        return 0.0

    # Quantize deltas to nearest 2ms to smooth minor snapping jitter
    quantized = [round(dt / 2.0) * 2 for dt in deltas]
    counts = Counter(quantized)
    common_intervals = [dt for dt, _ in counts.most_common(12)]

    candidate_bpms: List[float] = []
    for dt in common_intervals:
        for mult in [1.0, 2.0, 4.0, 0.5, 3.0, 6.0]:
            beat_ms = dt * mult
            if 150 <= beat_ms <= 1200:
                bpm = 60000.0 / beat_ms
                while bpm < 90.0:
                    bpm *= 2.0
                while bpm > 280.0:
                    bpm /= 2.0
                candidate_bpms.append(round(bpm))

    if not candidate_bpms:
        return 0.0

    bpm_counts = Counter(candidate_bpms)
    best_bpm, _ = bpm_counts.most_common(1)[0]
    return float(best_bpm)
