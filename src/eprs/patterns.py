"""Editable conventional 4/4 rhythm starters, not finished-song generators."""
from __future__ import annotations

import math
from pathlib import Path
import re

from .beat import Beat, Track, dumps, validate


# Each string is one bar of sixteenths: 1 e & a 2 e & a 3 e & a 4 e & a.
# Main backbeats stay fixed. Extra notes answer them rather than moving them.
PATTERNS = {
    'rock': {
        'tempo': 104, 'description': 'Eighth-note hats; snare on 2 and 4; kick on 1 and 3.',
        'kick': 'X.......X.......', 'answer': 'X.......X.x.....',
        'snare': '....X.......X...', 'hat': 'X.x.X.x.X.x.X.x.',
        'bass_steps': (0, 8), 'backbeat': (4, 12), 'bass_length': '3',
    },
    'boom-bap': {
        'tempo': 92, 'description': 'Firm 2/4 snare, syncopated kick; quieter hats and a late snare.',
        'kick': 'X.....x...X.....', 'answer': 'X.....x...X...x.',
        'snare': '....X.......X...', 'hat': 'x.g.x.g.x.g.x.g.',
        'bass_steps': (0, 6, 10), 'backbeat': (4, 12), 'bass_length': '1.8',
    },
    'four-on-floor': {
        'tempo': 122, 'description': 'Quarter-note kick, 2/4 clap, offbeat hats and bass.',
        'kick': 'X...X...X...X...', 'answer': 'X...X...X...X...',
        'snare': '....X.......X...', 'hat': '..X...X...X...X.',
        'bass_steps': (2, 6, 10, 14), 'backbeat': (4, 12), 'bass_length': '1.5',
    },
    'half-time': {
        'tempo': 140, 'description': 'One strong snare on beat 3; spacious kick and eighth-note hats.',
        'kick': 'X.....x.....x...', 'answer': 'X.....x....x..x.',
        'snare': '........X.......', 'hat': 'X.x.x.x.X.x.x.x.',
        'bass_steps': (0, 6, 12), 'backbeat': (8,), 'bass_length': '3',
    },
    'funk': {
        'tempo': 108, 'description': 'Stable 2/4 snare, ghost notes, accented sixteenths and short bass.',
        'kick': 'X..x......X...x.', 'answer': 'X..x..g...X..x..',
        'snare': '....X..g.g..X...', 'hat': 'XgxgXgxgXgxgXgxg',
        'bass_steps': (0, 3, 10, 14), 'backbeat': (4, 12), 'bass_length': '.9',
    },
}


def catalog() -> list[dict]:
    return [{'name': name, 'tempo': preset['tempo'], 'meter': '4/4',
             'description': preset['description']} for name, preset in PATTERNS.items()]


def make_pattern(name: str, *, bars: int = 8, tempo: float | None = None,
                 bass_note: str = 'E1', drums_only: bool = False) -> Beat:
    if name not in PATTERNS:
        raise ValueError(f'Unknown rhythm {name!r}; choose from {", ".join(PATTERNS)}')
    if type(bars) is not int or not 4 <= bars <= 64 or bars % 4:
        raise ValueError('bars must be a multiple of four between 4 and 64')
    if not isinstance(bass_note, str) or not re.fullmatch(r'(?:C|C#|Db|D|D#|Eb|E|F|F#|Gb|G|G#|Ab|A|A#|Bb|B)[0-3]', bass_note):
        raise ValueError('bass_note must be a note from octave 0 to 3, such as E1 or Bb1')
    preset = PATTERNS[name]
    tempo = preset['tempo'] if tempo is None else tempo
    if isinstance(tempo, bool) or not isinstance(tempo, (int, float)) or not math.isfinite(tempo) or not 20 <= tempo <= 400:
        raise ValueError('tempo must be finite and between 20 and 400 BPM')
    beat = Beat(title=f'{name} — conventional rhythm study', tempo=tempo, bars=bars, seed=7)
    kick, snare, hat, bass, fill = [], [], [], [], []
    for bar in range(1, bars + 1):
        # Small answer at four; fill only at eight or the end, never every bar.
        kick_bar = list(preset['answer'] if bar % 4 == 0 else preset['kick'])
        snare_bar, hat_bar = list(preset['snare']), list(preset['hat'])
        fill_bar = list('.' * 16)
        bass_bar = ['.'] * 16
        if name == 'four-on-floor':
            bass_positions = preset['bass_steps']  # deliberately interlock offbeat
        else:
            bass_positions = [step for step, hit in enumerate(kick_bar) if hit in 'Xx']
        for position in bass_positions:
            bass_bar[position] = bass_note
        if bar % 8 == 0 or bar == bars:
            # Preserve the backbeat and let a two-note tom pickup lead home.
            fill_bar[14] = 'x'
            fill_bar[15] = 'g'
            hat_bar[14:16] = ['.', '.']
        kick.extend(kick_bar)
        snare.extend(snare_bar)
        hat.extend(hat_bar)
        bass.extend(bass_bar)
        fill.extend(fill_bar)
    beat.tracks = [
        Track('kick', 'kick', kick, {'gain': '.8'}),
        Track('backbeat', 'clap' if name == 'four-on-floor' else 'snare', snare,
              {'gain': '.48', 'offset_ms': '9' if name == 'boom-bap' else '0'}),
        Track('hat', 'hat', hat, {'gain': '.12', 'pan': '-.12'}),
        Track('phrase_fill', 'tom', fill, {'gain': '.20', 'pan': '.10'}),
    ]
    if not drums_only:
        beat.tracks.append(Track('bass', 'notes', bass,
                                 {'voice': 'bass', 'gain': '.32', 'length': preset['bass_length']}))
    validate(beat)
    return beat


def write_pattern(name: str, output: str | Path, **kwargs) -> Path:
    beat = make_pattern(name, **kwargs)
    destination = Path(output).expanduser()
    if destination.suffix != '.beat':
        raise ValueError('Rhythm output must use the .beat extension')
    resolved = destination.resolve()
    if 'FINAL' in resolved.parts or any(a == 'recordings' and b == 'raw'
                                      for a, b in zip(resolved.parts, resolved.parts[1:])):
        raise ValueError('Rhythm studies cannot be written into immutable source/release lanes')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open('x', encoding='utf-8') as handle:
        handle.write('# Conventional groove starter: add a hook and author the full song.\n')
        handle.write(dumps(beat))
    return destination


def configure_parser(commands) -> None:
    parser = commands.add_parser('patterns', help='Conventional editable 4/4 drum/bass starters')
    sub = parser.add_subparsers(dest='patterns_command', required=True)
    sub.add_parser('list', help='Show the familiar groove catalog')
    write = sub.add_parser('write', help='Write a new editable BeatScript')
    write.add_argument('name', choices=list(PATTERNS))
    write.add_argument('--out', required=True)
    write.add_argument('--bars', type=int, default=8)
    write.add_argument('--tempo', type=float)
    write.add_argument('--bass-note', default='E1')
    write.add_argument('--drums-only', action='store_true')
