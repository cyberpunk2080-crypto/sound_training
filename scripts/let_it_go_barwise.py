#!/usr/bin/env python3
"""
Let It Go (Disney's Frozen) — 逐小節程式版歌譜  v2.0
Bar-by-bar programmatic piano score in chord+melody notation.

Key: Ab Major (4 flats)  ·  Time: 4/4  ·  Tempo: ♩ ≈ 69

══ Bar string format ══════════════════════════════════════════════════════
  "[LH] RH_A | RH_B"

  [LH]   Left-hand chord (whole bar), comma-separated pitches.
         e.g. [Ab2,Eb3,Ab3]
  RH_A   Right-hand notes for the first 2 beats (space-separated).
  |      Half-bar separator (beat 3 boundary in 4/4).
  RH_B   Right-hand notes for the last 2 beats.
  -      Sustain / rest slot — beat is silent (previous pitch sustained).
  r      Explicit rest.

  Notes within each half-bar are distributed evenly in time:
    2 notes in 2 beats → quarter notes
    3 notes in 2 beats → triplet quarters   (e.g. the intro runs)
    4 notes in 2 beats → eighth notes
    etc.

Pitch notation: letter [b/#] octave  e.g.  Ab3  Eb4  C5  Bb4

  Ab3 = Ab below middle C (= MIDI 68 − 12 = 56)
  C4  = middle C           (= MIDI 60)
  Eb5 = Eb above middle C  (= MIDI 75)

═══════════════════════════════════════════════════════════════════════════

Usage
─────
  python let_it_go_barwise.py                    # → let_it_go_bars.mid
  python let_it_go_barwise.py --midi out.mid     # custom path
  python let_it_go_barwise.py --summary          # print section table
  python let_it_go_barwise.py --dump             # print all bar strings
"""

from __future__ import annotations
import argparse, re, sys
from typing import Optional

try:
    from mido import MidiFile, MidiTrack, Message, MetaMessage  # type: ignore
    HAS_MIDO = True
except ImportError:
    HAS_MIDO = False

# ── Constants ──────────────────────────────────────────────────────────────
TICKS_PER_BEAT  = 480
BPM             = 69
MICROS_PER_BEAT = int(60_000_000 / BPM)
BEATS_PER_BAR   = 4
BAR_TICKS       = TICKS_PER_BEAT * BEATS_PER_BAR   # 1920
HALF_BAR_TICKS  = BAR_TICKS // 2                    # 960

CHROMATIC = ['C', 'Db', 'D', 'Eb', 'E', 'F', 'Gb', 'G', 'Ab', 'A', 'Bb', 'B']
_ENHARMONIC: dict[str, str] = {
    'C#': 'Db', 'D#': 'Eb', 'F#': 'Gb', 'G#': 'Ab', 'A#': 'Bb',
    'Cb': 'B',  'Fb': 'E',
}

def to_midi(name: str, octave: int) -> int:
    """Return MIDI note number. e.g. ('Ab', 4) → 68"""
    pc = _ENHARMONIC.get(name, name)
    return CHROMATIC.index(pc) + 12 * (octave + 1)


# ── Parser ─────────────────────────────────────────────────────────────────

_PITCH_RE = re.compile(r'^([A-G][b#]?)(-?\d+)$', re.IGNORECASE)

def _parse_token(tok: str) -> Optional[tuple[str, int]]:
    """Return (name, octave) or None for rest/sustain tokens."""
    tok = tok.strip()
    if tok in ('', '-', 'r', 'R'):
        return None
    m = _PITCH_RE.match(tok)
    if not m:
        raise ValueError(f'Bad pitch token: {tok!r}')
    raw = m.group(1)
    # Normalise capitalisation: Ab, Eb, Bb …
    name = raw[0].upper() + (raw[1].lower() if len(raw) > 1 else '')
    return name, int(m.group(2))


def parse_bar(s: str) -> dict:
    """
    Parse one bar string.
    Returns {'lh': [(name,oct), …], 'rh': [[token|None, …], …]}
    """
    s = s.strip()
    # Strip trailing inline comment
    if '#' in s:
        s = s[:s.index('#')].strip()

    lh: list[tuple[str, int]] = []
    m = re.match(r'^\[([^\]]*)\]\s*', s)
    if m:
        for tok in m.group(1).split(','):
            p = _parse_token(tok)
            if p:
                lh.append(p)
        s = s[m.end():]

    rh: list[list[Optional[tuple[str, int]]]] = [
        [_parse_token(tok) for tok in grp.split()]
        for grp in s.split('|')
    ]
    return {'lh': lh, 'rh': rh}


# ── MIDI export ─────────────────────────────────────────────────────────────

MidiEv = tuple[int, str, int, int]  # (abs_tick, 'on'|'off', note, velocity)


def _ev(events: list[MidiEv], tick: int, dur: int, note: int, vel: int) -> None:
    events.append((tick,       'on',  note, vel))
    events.append((tick + dur, 'off', note, 0))


def _flush(track: 'MidiTrack', events: list[MidiEv], ch: int) -> None:
    events.sort(key=lambda e: (e[0], 0 if e[1] == 'off' else 1))
    prev = 0
    for tick, kind, note, vel in events:
        delta = tick - prev
        track.append(Message(
            'note_on' if kind == 'on' else 'note_off',
            note=note, velocity=vel, channel=ch, time=delta))
        prev = tick


def export_midi(bars: list[str], path: str = 'let_it_go_bars.mid') -> None:
    if not HAS_MIDO:
        sys.exit('[ERROR] mido not installed — run: pip install mido')

    mid    = MidiFile(ticks_per_beat=TICKS_PER_BEAT, type=1)
    meta   = MidiTrack(); mid.tracks.append(meta)
    rh_trk = MidiTrack(); mid.tracks.append(rh_trk)
    lh_trk = MidiTrack(); mid.tracks.append(lh_trk)

    meta.append(MetaMessage('set_tempo',      tempo=MICROS_PER_BEAT, time=0))
    meta.append(MetaMessage('time_signature', numerator=BEATS_PER_BAR,
                            denominator=4, clocks_per_click=24,
                            notated_32nd_notes_per_beat=8, time=0))
    meta.append(MetaMessage('key_signature',  key='Ab', time=0))

    rh_trk.append(MetaMessage('track_name', name='RH Melody', time=0))
    rh_trk.append(Message('program_change', program=0, channel=0, time=0))
    lh_trk.append(MetaMessage('track_name', name='LH Chords', time=0))
    lh_trk.append(Message('program_change', program=0, channel=1, time=0))

    rh_evs: list[MidiEv] = []
    lh_evs: list[MidiEv] = []
    abs_tick = 0

    for raw in bars:
        s = raw.strip()
        if not s or s.startswith('#'):
            abs_tick += BAR_TICKS
            continue

        parsed   = parse_bar(s)
        bar_start = abs_tick

        # LH chord — sustain the full bar
        for name, oct in parsed['lh']:
            _ev(lh_evs, bar_start, BAR_TICKS - 1, to_midi(name, oct), vel=60)

        # RH melody — each half-bar group distributed evenly
        n_groups = max(len(parsed['rh']), 1)
        grp_ticks = BAR_TICKS // n_groups  # normally = HALF_BAR_TICKS

        for g_idx, group in enumerate(parsed['rh']):
            g_start = bar_start + g_idx * grp_ticks
            n_slots = len(group) if group else 0
            if n_slots == 0:
                continue
            slot_dur = grp_ticks // n_slots
            for slot, p in enumerate(group):
                if p is None:
                    continue
                name, oct = p
                t = g_start + slot * slot_dur
                _ev(rh_evs, t, slot_dur - 10, to_midi(name, oct), vel=82)

        abs_tick += BAR_TICKS

    _flush(rh_trk, rh_evs, ch=0)
    _flush(lh_trk, lh_evs, ch=1)
    mid.save(path)
    n = sum(1 for b in bars if b.strip() and not b.strip().startswith('#'))
    print(f'✓  Saved → {path}   ({n} bars, BPM={BPM})')


# ══════════════════════════════════════════════════════════════════════════
# SCORE DATA
# Key: Ab Major (4 flats)  ·  4/4  ·  ♩ = 69
# Transcribed from sheet music (bars 1–103).
# ~ = bar reconstructed from harmonic / melodic context
# ══════════════════════════════════════════════════════════════════════════

SECTIONS: dict[str, tuple[int, int]] = {
    # name: (first_bar_index, last_bar_index)  — 0-based into BARS list
    'Intro'         : ( 0,   7),
    'Verse 1'       : ( 8,  15),
    'Pre-Chorus'    : (16,  17),
    'Chorus 1'      : (18,  27),
    'Verse 2 Intro' : (28,  33),
    'Verse 2'       : (34,  43),
    'Chorus 2'      : (44,  53),
    'Bridge'        : (54,  61),
    'Build'         : (62,  69),
    'Final Chorus'  : (70,  83),
    'Climax / Coda' : (84, 102),
}

# Chord palette (Ab Major)
#   I   Ab  → [Ab2,Eb3,Ab3]
#   II  Bb  → [Bb2,F3,Bb3]
#   IV  Db  → [Db2,Ab2,Db3]
#   V   Eb  → [Eb2,Bb2,Eb3]
#   vi  Fm  → [F2,C3,F3]
#   vii Gdim→ [G2,Db3,G3]
# Db Major (key change, final chorus):
#   I   Db  → [Db2,Ab2,Db3]
#   IV  Gb  → [Gb2,Db3,Gb3]
#   V   Ab  → [Ab2,Eb3,Ab3]

BARS: list[str] = [

    # ══ INTRO  bars 1–8 ══════════════════════════════════════════════════
    # Piano intro — triplet-eighth runs over sustained Ab-major chord
    "[Ab2,Eb3,Ab3] C4 Eb4 F4 | Eb4 C4 Ab3",          # 1   (source example)
    "[Ab2,Eb3,Ab3] Ab3 C4 Eb4 | F4 Eb4 Db4",          # 2   ~
    "[Ab2,Eb3,Ab3] C4 Eb4 Ab4 | Eb4 C4 Ab3",          # 3   ~
    "[Ab2,Eb3,Ab3] Ab3 Eb4 Ab4 | G4 F4 Eb4",          # 4   ~
    "[Db2,Ab2,Db3] Db4 F4 Ab4 | F4 Eb4 Db4",          # 5   ~
    "[Eb2,Bb2,Eb3] Eb4 G4 Bb4 | G4 Eb4 Bb3",          # 6   ~
    "[Ab2,Eb3,Ab3] Ab3 C4 Eb4 | Ab4 G4 F4",           # 7   ~
    "[Eb2,Bb2,Eb3] Eb4 G4 Bb4 | Eb5 Bb4 G4",          # 8   ~

    # ══ VERSE 1  bars 9–16 ═══════════════════════════════════════════════
    "[Ab2,Eb3,Ab3] Eb5 Eb5 Eb5 | Db5 Eb5 -",          # 9
    "[Ab2,Eb3,Ab3] Ab4 - - | - - -",                  # 10
    "[Ab2,Eb3,Ab3] Eb5 Eb5 Eb5 | Db5 C5 -",           # 11
    "[Eb2,Bb2,Eb3] Bb4 - - | - - -",                  # 12
    "[Ab2,Eb3,Ab3] Eb5 Eb5 Eb5 | Db5 Eb5 -",          # 13
    "[Ab2,Eb3,Ab3] F5 - Eb5 | Db5 C5 -",              # 14
    "[Db2,Ab2,Db3] Db5 C5 Bb4 | Ab4 Bb4 -",           # 15
    "[Eb2,Bb2,Eb3] C5 - - | - - -",                   # 16

    # ══ PRE-CHORUS  bars 17–18 ═══════════════════════════════════════════
    "[Db2,Ab2,Db3] Eb5 Db5 C5 | Db5 -",               # 17
    "[Db2,Ab2,Db3] Eb5 Db5 C5 | Bb4 -",               # 18

    # ══ CHORUS 1  bars 19–28 ═════════════════════════════════════════════
    # "Let it go, let it go"
    "[Ab2,Eb3,Ab3] Eb5 Eb5 Eb5 | Db5 Eb5 Ab4",        # 19
    "[Ab2,Eb3,Ab3] Eb5 Eb5 Eb5 | Db5 C5 -",           # 20
    "[Db2,Ab2,Db3] C5 - - | - - -",                   # 21
    "[Ab2,Eb3,Ab3] Eb5 Eb5 Eb5 | Db5 Eb5 -",          # 22
    "[Ab2,Eb3,Ab3] Eb5 - Eb5 | F5 -",                 # 23
    # "Turn away and slam the door"
    "[Db2,Ab2,Db3] Ab5 Gb5 Eb5 | Db5 -",              # 24
    "[Eb2,Bb2,Eb3] Eb5 - - | - - -",                  # 25
    # Post-chorus (vi → IV → V)
    "[F2,C3,F3] Eb5 C5 Eb5 | C5 Bb4 Ab4",             # 26   ~
    "[Db2,Ab2,Db3] Ab4 - Db5 | Eb5 F5 -",             # 27   ~
    "[Eb2,Bb2,Eb3] Eb5 Db5 C5 | Bb4 Ab4 -",           # 28   ~

    # ══ VERSE 2 INTRO  bars 29–34 ════════════════════════════════════════
    "[Ab2,Eb3,Ab3] Ab4 C5 Eb5 | Ab5 Eb5 C5",          # 29   ~
    "[Ab2,Eb3,Ab3] Ab4 - - | - - -",                  # 30   ~
    "[Eb2,Bb2,Eb3] Eb5 Eb5 Eb5 | Db5 Eb5 -",          # 31   ~
    "[Ab2,Eb3,Ab3] Ab4 - - | - - -",                  # 32   ~
    "[Db2,Ab2,Db3] Db5 C5 Bb4 | Ab4 Bb4 C5",          # 33   ~
    "[Eb2,Bb2,Eb3] Eb5 - - | - - -",                  # 34   ~

    # ══ VERSE 2  bars 35–44 ══════════════════════════════════════════════
    "[Ab2,Eb3,Ab3] Eb5 Eb5 Eb5 | Db5 Eb5 -",          # 35   ~
    "[Ab2,Eb3,Ab3] Ab4 - - | - - -",                  # 36   ~
    "[Ab2,Eb3,Ab3] Eb5 Eb5 Eb5 | Db5 C5 -",           # 37   ~
    "[Eb2,Bb2,Eb3] Bb4 - - | - - -",                  # 38   ~
    "[Ab2,Eb3,Ab3] Eb5 Eb5 Eb5 | Db5 Eb5 -",          # 39   ~
    "[Ab2,Eb3,Ab3] F5 - Eb5 | Db5 C5 -",              # 40   ~
    "[Db2,Ab2,Db3] Db5 C5 Bb4 | Ab4 Bb4 -",           # 41   ~
    "[Eb2,Bb2,Eb3] C5 - - | - - -",                   # 42   ~
    "[Db2,Ab2,Db3] Eb5 Db5 C5 | Db5 -",               # 43   ~
    "[Db2,Ab2,Db3] Eb5 Db5 C5 | Bb4 -",               # 44   ~

    # ══ CHORUS 2  bars 45–54 ═════════════════════════════════════════════
    "[Ab2,Eb3,Ab3] Eb5 Eb5 Eb5 | Db5 Eb5 Ab4",        # 45
    "[Ab2,Eb3,Ab3] Eb5 Eb5 Eb5 | Db5 C5 -",           # 46
    "[Db2,Ab2,Db3] C5 - - | - - -",                   # 47
    "[Ab2,Eb3,Ab3] Eb5 Eb5 Eb5 | Db5 Eb5 -",          # 48
    "[Ab2,Eb3,Ab3] Eb5 - Eb5 | F5 -",                 # 49
    "[Db2,Ab2,Db3] Ab5 Gb5 Eb5 | Db5 -",              # 50
    "[Eb2,Bb2,Eb3] Eb5 - - | - - -",                  # 51
    "[F2,C3,F3] Eb5 C5 Eb5 | C5 Bb4 Ab4",             # 52   ~
    "[Db2,Ab2,Db3] Ab4 - Db5 | Eb5 F5 -",             # 53   ~
    "[Eb2,Bb2,Eb3] Eb5 Db5 C5 | Bb4 Ab4 -",           # 54   ~

    # ══ BRIDGE — "Let the storm rage on"  bars 55–62 ═════════════════════
    "[Ab2,Eb3,Ab3] Eb5 F5 Gb5 | Eb5 Db5 C5",          # 55   ~
    "[Ab2,Eb3,Ab3] Ab4 - - | - - -",                  # 56   ~
    "[Db2,Ab2,Db3] Ab4 Bb4 Db5 | Eb5 F5 -",           # 57   ~
    "[Eb2,Bb2,Eb3] Eb5 - - | - - -",                  # 58   ~
    # "The cold never bothered me anyway"
    "[Ab2,Eb3,Ab3] Eb5 Eb5 Eb5 | Db5 Eb5 F5",         # 59   ~
    "[Ab2,Eb3,Ab3] Eb5 - - | Db5 C5 Bb4",             # 60   ~
    "[Db2,Ab2,Db3] Ab4 - - | - - -",                  # 61   ~
    "[Ab2,Eb3,Ab3] Ab4 - - | - - -",                  # 62   ~

    # ══ BUILD / INTERLUDE  bars 63–70 ════════════════════════════════════
    "[Ab2,Eb3,Ab3] Ab4 C5 Eb5 | Ab5 Eb5 C5",          # 63   ~
    "[Eb2,Bb2,Eb3] Bb4 Eb5 G5 | Bb5 G5 Eb5",          # 64   ~
    "[Db2,Ab2,Db3] Ab4 Db5 F5 | Ab5 F5 Db5",          # 65   ~
    "[Eb2,Bb2,Eb3] Bb4 Eb5 G5 | Bb5 G5 Eb5",          # 66   ~
    "[Ab2,Eb3,Ab3] C5 Eb5 Ab5 | Eb5 C5 Ab4",          # 67   ~
    "[Db2,Ab2,Db3] F4 Ab4 Db5 | F5 Db5 Ab4",          # 68   ~
    "[Eb2,Bb2,Eb3] G4 Bb4 Eb5 | G5 Eb5 Bb4",          # 69   ~
    "[Ab2,Eb3,Ab3] Ab4 - Eb5 | Ab5 - -",              # 70   ~

    # ══ FINAL CHORUS  bars 71–84  (Db Major — key change) ════════════════
    # "Let it go, let it go"  (one step up)
    "[Db2,Ab2,Db3] F5 F5 F5 | Eb5 F5 Bb4",            # 71
    "[Db2,Ab2,Db3] F5 F5 F5 | Eb5 Db5 -",             # 72
    "[Gb2,Db3,Gb3] Db5 - - | - - -",                  # 73
    "[Db2,Ab2,Db3] F5 F5 F5 | Eb5 F5 -",              # 74
    "[Db2,Ab2,Db3] F5 - F5 | G5 -",                   # 75
    "[Gb2,Db3,Gb3] Bb5 Ab5 F5 | Eb5 -",               # 76
    "[Ab2,Eb3,Ab3] F5 - - | - - -",                   # 77
    "[Db2,Ab2,Db3] F5 Eb5 Db5 | C5 Bb4 Ab4",          # 78   ~
    "[Gb2,Db3,Gb3] Ab4 - Db5 | F5 Ab5 -",             # 79   ~
    "[Ab2,Eb3,Ab3] Ab5 Gb5 F5 | Eb5 Db5 -",           # 80   ~
    "[Db2,Ab2,Db3] F5 F5 F5 | Eb5 F5 Bb4",            # 81   ~
    "[Db2,Ab2,Db3] F5 F5 F5 | Eb5 Db5 -",             # 82   ~
    "[Gb2,Db3,Gb3] Db5 - - | - - -",                  # 83   ~
    "[Db2,Ab2,Db3] F5 F5 F5 | Eb5 F5 -",              # 84   ~

    # ══ CLIMAX / CODA  bars 85–103 ═══════════════════════════════════════
    "[Db2,Ab2,Db3] F5 - F5 | G5 -",                   # 85   ~
    "[Gb2,Db3,Gb3] Bb5 - Ab5 | F5 Eb5 -",             # 86   ~
    "[Ab2,Eb3,Ab3] Eb5 - - | Ab5 - -",                # 87   ~
    "[Db2,Ab2,Db3] Db5 Eb5 F5 | Ab5 - -",             # 88   ~
    "[Eb2,Bb2,Eb3] Bb5 Ab5 G5 | F5 Eb5 Db5",          # 89   ~
    "[Ab2,Eb3,Ab3] Eb5 - Ab5 | - - -",                # 90   ~
    "[Db2,Ab2,Db3] Db5 - Eb5 | F5 - -",               # 91   ~
    "[Eb2,Bb2,Eb3] Eb5 - Db5 | C5 - -",               # 92   ~
    "[Ab2,Eb3,Ab3] Ab4 - - | - - -",                  # 93   ~
    "[Ab2,Eb3,Ab3] Eb5 Ab5 Eb5 | Ab5 Eb5 C5",         # 94   ~
    "[Db2,Ab2,Db3] Ab4 Db5 F5 | Ab5 - -",             # 95   ~
    "[Eb2,Bb2,Eb3] Eb4 Bb4 Eb5 | Bb5 G5 Eb5",         # 96   ~
    "[Ab2,Eb3,Ab3] Ab4 Eb5 Ab5 | - - -",              # 97   ~
    "[Db2,Ab2,Db3] Db5 Eb5 F5 | Ab5 - -",             # 98   ~
    "[Eb2,Bb2,Eb3] Bb5 Ab5 G5 | F5 Eb5 Db5",          # 99   ~
    "[Ab2,Eb3,Ab3] Eb5 C5 Ab4 | Eb5 - -",             # 100  ~
    "[Eb2,Bb2,Eb3] Eb4 Bb4 Eb5 | G5 - -",             # 101  ~
    "[Db2,Ab2,Db3] Db4 Ab4 Db5 | F5 - -",             # 102  ~
    "[Ab2,Eb3,Ab3] Ab3 Eb4 Ab4 | - - -",              # 103  ~
]

assert len(BARS) == 103, f'Expected 103 bars, got {len(BARS)}'


# ── Summary printer ─────────────────────────────────────────────────────────

def print_summary() -> None:
    total_valid = sum(1 for b in BARS if b.strip() and not b.strip().startswith('#'))
    total_secs  = total_valid * BEATS_PER_BAR * (60.0 / BPM)
    mins, secs  = divmod(int(total_secs), 60)
    W = 55
    print(f'┌{"─"*W}┐')
    print(f'│  Let It Go — Barwise Piano Score{" "*(W-33)}│')
    print(f'├{"─"*W}┤')
    print(f'│  Key      : Ab Major → Db Major (bar 71){" "*(W-42)}│')
    print(f'│  Tempo    : ♩ = {BPM} BPM{" "*(W-18)}│')
    print(f'│  Bars     : {total_valid}{" "*(W-14)}│')
    print(f'│  Duration : ~{mins}:{secs:02d}{" "*(W-15)}│')
    print(f'├{"─"*W}┤')
    for sec_name, (lo, hi) in SECTIONS.items():
        n_bars = hi - lo + 1
        detail = f'  bars {lo+1:>3}–{hi+1:<3}  {sec_name}'
        print(f'│{detail}{" "*(W-len(detail))}│')
    print(f'└{"─"*W}┘')


# ── Bar dump ────────────────────────────────────────────────────────────────

def dump_bars() -> None:
    sec_bounds = {lo: name for name, (lo, _) in SECTIONS.items()}
    for i, bar in enumerate(BARS):
        if i in sec_bounds:
            print(f'\n# ══ {sec_bounds[i].upper()} ══')
        print(f'# bar {i+1:>3}  {bar}')


# ── CLI ──────────────────────────────────────────────────────────────────────

def main() -> None:
    ap = argparse.ArgumentParser(
        description='Let It Go — Barwise Programmatic Sheet Music')
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--midi', metavar='PATH', nargs='?', const='let_it_go_bars.mid',
                   help='Export MIDI (default: let_it_go_bars.mid)')
    g.add_argument('--summary', action='store_true', help='Print section table')
    g.add_argument('--dump',    action='store_true', help='Print all bar strings')
    args = ap.parse_args()

    if args.summary:
        print_summary()
    elif args.dump:
        dump_bars()
    else:
        print_summary()
        export_midi(BARS, args.midi or 'let_it_go_bars.mid')


if __name__ == '__main__':
    main()
