#!/usr/bin/env python3
"""
Let It Go — Programmatic Sheet Music
Music: Robert Lopez & Kristen Anderson-Lopez (Disney's Frozen, 2013)
Key  : Ab Major → Db Major (key change at final chorus)
Time : 4/4  |  Tempo: ♩ = 69

This module encodes the song's main melody sections as structured Python
data (notes + durations) and can:

  • Export a MIDI file          (requires: pip install mido)
  • Print ABC notation          (plain-text, no deps)
  • Print a score summary

Usage
-----
    python let_it_go_sheet_music.py                   # → let_it_go.mid + summary
    python let_it_go_sheet_music.py --abc              # → ABC notation on stdout
    python let_it_go_sheet_music.py --midi out.mid     # → custom path
    python let_it_go_sheet_music.py --summary          # → summary only
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass

# ── optional MIDI backend ──────────────────────────────────────────────────
try:
    from mido import MidiFile, MidiTrack, Message, MetaMessage  # type: ignore
    HAS_MIDO = True
except ImportError:
    HAS_MIDO = False


# ══════════════════════════════════════════════════════════════════════════
# 1. MUSIC PRIMITIVES
# ══════════════════════════════════════════════════════════════════════════

#: Chromatic pitch classes (flat spellings)
CHROMATIC = ['C', 'Db', 'D', 'Eb', 'E', 'F', 'Gb', 'G', 'Ab', 'A', 'Bb', 'B']

#: Enharmonic equivalences → canonical flat spelling
_ENHARMONIC: dict[str, str] = {
    'C#': 'Db', 'D#': 'Eb', 'F#': 'Gb', 'G#': 'Ab', 'A#': 'Bb',
    'Cb': 'B',  'Fb': 'E',
}

TICKS_PER_BEAT  = 480
BPM             = 69
MICROS_PER_BEAT = int(60_000_000 / BPM)

# ── Duration constants (ticks, 4/4 metre) ─────────────────────────────────
W   = TICKS_PER_BEAT * 4          # whole
DH  = TICKS_PER_BEAT * 3          # dotted half
H   = TICKS_PER_BEAT * 2          # half
DQ  = int(TICKS_PER_BEAT * 1.5)   # dotted quarter
Q   = TICKS_PER_BEAT               # quarter
DE  = int(TICKS_PER_BEAT * 0.75)  # dotted eighth
E   = TICKS_PER_BEAT // 2         # eighth
S   = TICKS_PER_BEAT // 4         # sixteenth

BAR_TICKS = W  # one bar in 4/4


# ── Event types ────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Note:
    """A single pitched note."""
    name: str       # pitch class, e.g. 'Eb', 'Ab'
    octave: int     # scientific octave (middle C = C4 = MIDI 60)
    duration: int   # ticks
    velocity: int = 80

    @property
    def midi_number(self) -> int:
        pc = _ENHARMONIC.get(self.name, self.name)
        return CHROMATIC.index(pc) + 12 * (self.octave + 1)


@dataclass(frozen=True)
class Rest:
    """Silence."""
    duration: int


Event = Note | Rest


# ── Builders ───────────────────────────────────────────────────────────────

def N(name: str, oct: int, dur: int, vel: int = 80) -> Note:  # noqa: N802
    return Note(name, oct, dur, vel)


def R(dur: int) -> Rest:  # noqa: N802
    return Rest(dur)


# ══════════════════════════════════════════════════════════════════════════
# 2. SCORE DATA  (Ab Major concert pitch throughout)
#
#  MIDI reference (middle C = C4 = 60):
#    Ab4=68  Bb4=70  C5=72  Db5=73  Eb5=75  F5=77  Gb5=78  Ab5=80
# ══════════════════════════════════════════════════════════════════════════

# ── Intro  (bars 1–4) — arpeggiated Ab-major feel ──────────────────────────
INTRO: list[Event] = [
    # bar 1
    N('Ab', 4, Q), N('Eb', 5, Q), N('Ab', 5, Q), N('Eb', 5, Q),
    # bar 2
    N('Db', 5, DQ), N('C',  5, E), N('Bb', 4, H),
    # bar 3
    N('Ab', 4, Q), N('Eb', 5, Q), N('Ab', 5, Q), N('Eb', 5, Q),
    # bar 4
    N('Db', 5, W),
]

# ── Verse 1  (bars 5–12) ───────────────────────────────────────────────────
VERSE_1: list[Event] = [
    # bars 5–6
    N('Eb', 5, E), N('Eb', 5, E), N('Eb', 5, Q), N('Db', 5, Q), N('Eb', 5, Q),
    N('Ab', 4, DH), R(Q),
    # bars 7–8
    N('Eb', 5, E), N('Eb', 5, E), N('Eb', 5, Q), N('Db', 5, Q), N('C',  5, Q),
    N('Bb', 4, DH), R(Q),
    # bars 9–10
    N('Eb', 5, E), N('Eb', 5, E), N('Eb', 5, Q), N('Db', 5, Q), N('Eb', 5, Q),
    N('F',  5, H),  N('Eb', 5, E), N('Db', 5, E), N('C', 5, Q),
    # bars 11–12
    N('Db', 5, E), N('C',  5, E), N('Bb', 4, Q), N('Ab', 4, Q), N('Bb', 4, Q),
    N('C',  5, W),
]

# ── Pre-Chorus  (bars 13–16) ───────────────────────────────────────────────
PRE_CHORUS: list[Event] = [
    # bar 13
    N('Eb', 5, Q), N('Db', 5, Q), N('C',  5, Q), N('Db', 5, Q),
    # bar 14
    N('Eb', 5, Q), N('Db', 5, Q), N('C',  5, Q), N('Bb', 4, Q),
    # bar 15
    N('C',  5, Q), N('Bb', 4, Q), N('Ab', 4, Q), N('Bb', 4, Q),
    # bar 16
    N('C',  5, H), N('Db', 5, H),
]

# ── Chorus  (bars 17–24) — the famous hook ────────────────────────────────
CHORUS: list[Event] = [
    # bar 17  "Let it go, let it go"
    N('Eb', 5, Q), N('Eb', 5, Q), N('Eb', 5, Q), N('Db', 5, Q),
    # bar 18
    N('Eb', 5, H), N('Ab', 4, H),
    # bar 19  "Can't hold it back anymore"
    N('Eb', 5, Q), N('Eb', 5, Q), N('Eb', 5, Q), N('Db', 5, Q),
    # bar 20
    N('C',  5, DH), R(Q),
    # bar 21  "Let it go, let it go"
    N('Eb', 5, Q), N('Eb', 5, Q), N('Eb', 5, Q), N('Db', 5, Q),
    # bar 22
    N('Eb', 5, H), N('Eb', 5, Q), N('F',  5, Q),
    # bar 23  "Turn away and slam the door"
    N('Ab', 5, Q), N('Gb', 5, Q), N('Eb', 5, Q), N('Db', 5, Q),
    # bar 24
    N('Eb', 5, W),
]

# ── Verse 2  (bars 25–32, same contour as Verse 1) ────────────────────────
VERSE_2: list[Event] = [
    N('Eb', 5, E), N('Eb', 5, E), N('Eb', 5, Q), N('Db', 5, Q), N('Eb', 5, Q),
    N('Ab', 4, DH), R(Q),
    N('Eb', 5, E), N('Eb', 5, E), N('Eb', 5, Q), N('Db', 5, Q), N('C',  5, Q),
    N('Bb', 4, DH), R(Q),
    N('Eb', 5, E), N('Eb', 5, E), N('Eb', 5, Q), N('Db', 5, Q), N('Eb', 5, Q),
    N('F',  5, H),  N('Eb', 5, E), N('Db', 5, E), N('C', 5, Q),
    N('Db', 5, E), N('C',  5, E), N('Bb', 4, Q), N('Ab', 4, Q), N('Bb', 4, Q),
    N('C',  5, W),
]

# ── Bridge  (bars 41–48)  "Let the storm rage on…" ─────────────────────────
BRIDGE: list[Event] = [
    # bars 41–42
    N('Eb', 5, Q), N('Eb', 5, Q), N('F',  5, H),
    N('Gb', 5, H), N('Eb', 5, H),
    # bars 43–44
    N('Db', 5, Q), N('Eb', 5, Q), N('Db', 5, H),
    N('Ab', 4, W),
    # bars 45–46
    N('Eb', 5, E), N('Eb', 5, E), N('Eb', 5, Q), N('Db', 5, Q), N('Eb', 5, Q),
    N('F',  5, H), N('Eb', 5, H),
    # bars 47–48
    N('Db', 5, Q), N('C',  5, Q), N('Bb', 4, Q), N('Ab', 4, Q),
    N('Ab', 4, W),
]

# ── Final Chorus  (bars 49–56) — key change to Db Major ───────────────────
#    One whole step up: Ab→Bb, Bb→C, Db→Eb, Eb→F, F→G, Gb→Ab, Ab→Bb
FINAL_CHORUS: list[Event] = [
    # bar 49  "Let it go, let it go"  (Db major)
    N('F',  5, Q), N('F',  5, Q), N('F',  5, Q), N('Eb', 5, Q),
    # bar 50
    N('F',  5, H), N('Bb', 4, H),
    # bar 51  "I am one with the wind and sky"
    N('F',  5, Q), N('F',  5, Q), N('F',  5, Q), N('Eb', 5, Q),
    # bar 52
    N('Db', 5, DH), R(Q),
    # bar 53  "Let it go, let it go"
    N('F',  5, Q), N('F',  5, Q), N('F',  5, Q), N('Eb', 5, Q),
    # bar 54
    N('F',  5, H), N('F',  5, Q), N('G',  5, Q),
    # bar 55  "You'll never see me cry"
    N('Bb', 5, Q), N('Ab', 5, Q), N('F',  5, Q), N('Eb', 5, Q),
    # bar 56
    N('F',  5, W),
]

# ── Outro  (bars 57–60) ────────────────────────────────────────────────────
OUTRO: list[Event] = [
    N('Bb', 4, Q), N('Db', 5, Q), N('Eb', 5, Q), N('F',  5, Q),
    N('Gb', 5, H), N('Eb', 5, H),
    N('Db', 5, H), N('Bb', 4, H),
    N('Db', 5, W),
]


# ══════════════════════════════════════════════════════════════════════════
# 3. SONG ARRANGEMENT
# ══════════════════════════════════════════════════════════════════════════

SECTIONS: dict[str, list[Event]] = {
    'intro':          INTRO,
    'verse_1':        VERSE_1,
    'pre_chorus':     PRE_CHORUS,
    'chorus_1':       CHORUS,
    'verse_2':        VERSE_2,
    'pre_chorus_2':   PRE_CHORUS,
    'chorus_2':       CHORUS,
    'bridge':         BRIDGE,
    'final_chorus':   FINAL_CHORUS,
    'outro':          OUTRO,
}

ARRANGEMENT: list[str] = [
    'intro', 'verse_1', 'pre_chorus', 'chorus_1',
    'verse_2', 'pre_chorus_2', 'chorus_2',
    'bridge', 'final_chorus', 'outro',
]


def full_melody() -> list[Event]:
    """Return all melody events in playback order."""
    events: list[Event] = []
    for sec in ARRANGEMENT:
        events.extend(SECTIONS[sec])
    return events


# ══════════════════════════════════════════════════════════════════════════
# 4. MIDI EXPORT
# ══════════════════════════════════════════════════════════════════════════

def export_midi(path: str = 'let_it_go.mid') -> None:
    """Write a Type-0 MIDI file with the melody on channel 0 (piano)."""
    if not HAS_MIDO:
        sys.exit('[ERROR] mido not installed.  Run:  pip install mido')

    mid = MidiFile(ticks_per_beat=TICKS_PER_BEAT, type=0)
    trk = MidiTrack()
    mid.tracks.append(trk)

    trk.append(MetaMessage('set_tempo',
                           tempo=MICROS_PER_BEAT, time=0))
    trk.append(MetaMessage('time_signature',
                           numerator=4, denominator=4,
                           clocks_per_click=24,
                           notated_32nd_notes_per_beat=8, time=0))
    trk.append(MetaMessage('key_signature', key='Ab', time=0))
    trk.append(MetaMessage('track_name',   name='Let It Go', time=0))

    # GM program 0 = Acoustic Grand Piano
    trk.append(Message('program_change', program=0, channel=0, time=0))

    for ev in full_melody():
        if isinstance(ev, Rest):
            # Rest: zero-velocity note-on + note-off for timing
            trk.append(Message('note_on',  note=60, velocity=0, channel=0, time=0))
            trk.append(Message('note_off', note=60, velocity=0, channel=0,
                               time=ev.duration))
        else:
            trk.append(Message('note_on',  note=ev.midi_number,
                               velocity=ev.velocity, channel=0, time=0))
            trk.append(Message('note_off', note=ev.midi_number,
                               velocity=0, channel=0, time=ev.duration))

    mid.save(path)
    n_ev = len(full_melody())
    print(f'✓  MIDI saved → {path}  ({n_ev} events, BPM={BPM})')


# ══════════════════════════════════════════════════════════════════════════
# 5. ABC NOTATION EXPORT
# ══════════════════════════════════════════════════════════════════════════

_ABC_FLAT: dict[str, str] = {
    'Db': '_D', 'Eb': '_E', 'Gb': '_G', 'Ab': '_A', 'Bb': '_B',
}

_ABC_DUR: dict[int, str] = {
    W: '4', DH: '3', H: '2', DQ: '3/2', Q: '', E: '/2', S: '/4', DE: '3/4',
}


def _note_to_abc(note: Note) -> str:
    base = _ABC_FLAT.get(note.name, note.name)
    # ABC default reference octave aligned to K:Ab middle range
    if note.octave == 5:
        base = base.lower()   # lowercase = one octave above default
    elif note.octave == 3:
        base = base + ','     # comma = one octave below default
    dur = _ABC_DUR.get(note.duration, '')
    return base + dur


def export_abc() -> str:
    """Return the full score as ABC notation (a common plain-text format)."""
    header = '\n'.join([
        'X:1',
        'T:Let It Go',
        'C:Robert Lopez & Kristen Anderson-Lopez',
        'M:4/4',
        'L:1/4',
        f'Q:1/4={BPM}',
        'K:Ab',
        '%%MIDI program 0',
    ])

    body_lines: list[str] = []
    bar_tokens: list[str] = []
    bar_ticks  = 0
    cur_sec: str | None = None

    for sec in ARRANGEMENT:
        for ev in SECTIONS[sec]:
            if sec != cur_sec:
                if bar_tokens:
                    body_lines.append(' '.join(bar_tokens) + ' |')
                    bar_tokens, bar_ticks = [], 0
                body_lines.append(f'\n%% --- {sec.upper().replace("_", " ")} ---')
                cur_sec = sec

            if isinstance(ev, Rest):
                token = 'z' + _ABC_DUR.get(ev.duration, '')
            else:
                token = _note_to_abc(ev)

            bar_tokens.append(token)
            bar_ticks += ev.duration

            if bar_ticks >= BAR_TICKS:
                body_lines.append(' '.join(bar_tokens) + ' |')
                bar_tokens, bar_ticks = [], 0

    if bar_tokens:
        body_lines.append(' '.join(bar_tokens) + ' |]')

    return header + '\n' + '\n'.join(body_lines) + '\n'


# ══════════════════════════════════════════════════════════════════════════
# 6. SCORE SUMMARY
# ══════════════════════════════════════════════════════════════════════════

def print_summary() -> None:
    events = full_melody()
    total_ticks = sum(ev.duration for ev in events)
    total_bars  = total_ticks / BAR_TICKS
    total_secs  = (total_ticks / TICKS_PER_BEAT) * (60.0 / BPM)
    mins, secs  = divmod(int(total_secs), 60)

    W_COL = 57
    border = '─' * W_COL
    print(f'┌{border}┐')
    print(f'│  Let It Go — Programmatic Sheet Music{" " * (W_COL - 39)}│')
    print(f'├{border}┤')
    print(f'│  Key      : Ab Major → Db Major (final chorus){" " * (W_COL - 49)}│')
    print(f'│  Tempo    : ♩ = {BPM} BPM{" " * (W_COL - 18)}│')
    print(f'│  Events   : {len(events)} notes + rests{" " * (W_COL - 26)}│')
    print(f'│  Bars     : ~{int(total_bars)}{" " * (W_COL - 14)}│')
    print(f'│  Duration : ~{mins}:{secs:02d}{" " * (W_COL - 15)}│')
    print(f'├{border}┤')
    for name in ARRANGEMENT:
        n_ev   = len(SECTIONS[name])
        label  = name.replace('_', ' ').title()
        detail = f'  {label:<18}  {n_ev:>3} events'
        print(f'│{detail}{" " * (W_COL - len(detail))}│')
    print(f'└{border}┘')


# ══════════════════════════════════════════════════════════════════════════
# 7. ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════

def main() -> None:
    parser = argparse.ArgumentParser(
        description='Let It Go — Programmatic Sheet Music Generator')
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        '--midi', metavar='PATH', nargs='?', const='let_it_go.mid',
        help='Export MIDI file (default: let_it_go.mid)')
    group.add_argument(
        '--abc', action='store_true',
        help='Print ABC notation to stdout')
    group.add_argument(
        '--summary', action='store_true',
        help='Print score summary only (no file output)')
    args = parser.parse_args()

    if args.abc:
        print(export_abc())
    elif args.summary:
        print_summary()
    else:
        print_summary()
        out = args.midi or 'let_it_go.mid'
        export_midi(out)


if __name__ == '__main__':
    main()
