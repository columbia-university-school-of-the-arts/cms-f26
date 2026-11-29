"""Render the edit list in cut.md into a video.

    python render.py                              check cut.md, then render out/cut-<date>-<time>.mp4
    python render.py frames <clip> <time> [...]   pull stills from a clip into frames/

The edit list is a Markdown table with the columns
Clip | In | Out | Narration | Caption | Hide (Hide is optional).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import json
import re
import subprocess

HEADERS = ['clip', 'in', 'out', 'narration', 'caption', 'hide']
FRAME = (1920, 1080)


@dataclass
class Shot:
    row: int
    clip: str | None
    title: str | None
    t_in: float | None
    t_out: float | None
    narration: str | None
    caption: str
    hide: list[tuple[int, int, int, int]] = field(default_factory=list)


def parse_time(text: str) -> float | None:
    """'' -> None; 'm:ss', 'm:ss.s', 'h:mm:ss' -> seconds."""
    text = text.strip()
    if not text:
        return None
    if not re.fullmatch(r'\d+(:\d{1,2}){1,2}(\.\d+)?', text):
        raise ValueError(f'not a time: {text!r} (use m:ss, m:ss.s, or h:mm:ss)')
    seconds = 0.0
    for part in text.split(':'):
        seconds = seconds * 60 + float(part)
    return seconds


def _cells(line: str) -> list[str]:
    line = line.strip()
    if line.startswith('|'):
        line = line[1:]
    if line.endswith('|'):
        line = line[:-1]
    return [c.strip() for c in line.split('|')]


def _parse_hide(text: str) -> list[tuple[int, int, int, int]]:
    boxes = []
    for part in text.split(';'):
        part = part.strip()
        if not part:
            continue
        nums = [n.strip() for n in part.split(',')]
        if len(nums) != 4 or not all(n.isdigit() for n in nums):
            raise ValueError(f'a Hide box is x,y,w,h in whole pixels, got {part!r}')
        boxes.append(tuple(int(n) for n in nums))
    return boxes


def parse_cut(text: str) -> list[Shot]:
    """Read the first table whose header is Clip | In | Out | Narration | Caption [| Hide]."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        head = [c.lower() for c in _cells(line)] if line.strip().startswith('|') else []
        if head[:5] == HEADERS[:5]:
            break
    else:
        raise ValueError('cut.md has no table with the columns Clip | In | Out | Narration | Caption | Hide')
    shots = []
    for line in lines[i + 2:]:
        if not line.strip().startswith('|'):
            break
        cells = _cells(line) + [''] * 6
        clip, t_in, t_out, narration, caption, hide = cells[:6]
        row = len(shots) + 1
        title = None
        if clip.lower().startswith('title:'):
            title, clip = clip[len('title:'):].strip(), None
        try:
            shots.append(Shot(row, clip or None, title, parse_time(t_in), parse_time(t_out),
                              narration or None, caption, _parse_hide(hide)))
        except ValueError as e:
            raise ValueError(f'row {row}: {e}') from None
    return shots


def probe_duration(path: Path) -> float:
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                          '-of', 'json', str(path)], capture_output=True, text=True, check=True)
    return float(json.loads(out.stdout)['format']['duration'])


def probe_size(path: Path) -> tuple[int, int]:
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                          '-show_entries', 'stream=width,height', '-of', 'json', str(path)],
                         capture_output=True, text=True, check=True)
    s = json.loads(out.stdout)['streams'][0]
    return int(s['width']), int(s['height'])


def _narration_path(lab: Path, name: str) -> Path:
    p = Path(name)
    return lab / p if p.parts[0] == 'narration' else lab / 'narration' / p


def check_cut(shots: list[Shot], lab: Path, probe=probe_duration, size=probe_size) -> list[str]:
    """Every problem with the edit list, one line each, 'row N: ...'."""
    errors = []
    if not shots:
        errors.append('cut.md has no rows')
    for s in shots:
        r = f'row {s.row}'
        if s.narration and not _narration_path(lab, s.narration).is_file():
            errors.append(f'{r}: narration file {s.narration} is not in narration/')
        if s.title is not None:
            if not s.t_out:
                errors.append(f'{r}: a title card needs its length in Out, for example 0:03')
            continue
        if not s.clip:
            errors.append(f'{r}: Clip is empty; name a file in clips/ or write title: and the text')
            continue
        path = lab / 'clips' / s.clip
        if not path.is_file():
            errors.append(f'{r}: {s.clip} is not in clips/')
            continue
        if s.t_in is not None and s.t_out is not None and s.t_in >= s.t_out:
            errors.append(f'{r}: In ({s.t_in:g} s) must be before Out ({s.t_out:g} s)')
        length = probe(path)
        for name, t in (('In', s.t_in), ('Out', s.t_out)):
            if t is not None and t > length + 0.05:
                errors.append(f'{r}: {name} is {t:g} s but {s.clip} is only {length:.1f} s long')
        if s.hide:
            w, h = size(path)
            for (x, y, bw, bh) in s.hide:
                if bw <= 0 or bh <= 0 or x + bw > w or y + bh > h:
                    errors.append(f'{r}: Hide box {x},{y},{bw},{bh} lies outside the {w}x{h} frame')
    return errors
