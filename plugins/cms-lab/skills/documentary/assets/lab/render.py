"""Render the edit list in cut.md into a video.

    python render.py                              check cut.md, then render out/cut-<date>-<time>.mp4
    python render.py frames <clip> <time> [...]   pull stills from a clip into frames/
                                                  (--show-hide outlines cut.md's Hide boxes in red)
    python render.py sheet <clip> [--every 3]     one image of stills every few seconds, to check a shot

The edit list is a Markdown table with the columns
Clip | In | Out | Narration | Caption | Hide (Hide is optional).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
import argparse
import json
import re
import subprocess
import sys
import tempfile
import textwrap

HEADERS = ['clip', 'in', 'out', 'narration', 'caption', 'hide']
FRAME = (1920, 1080)
FPS = 30
FONTS = ['/System/Library/Fonts/Supplemental/Arial.ttf',
         '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']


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
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration:stream=duration',
                          '-of', 'json', str(path)], capture_output=True, text=True, check=True)
    info = json.loads(out.stdout)
    for value in [info.get('format', {}).get('duration')] + [st.get('duration') for st in info.get('streams', [])]:
        if value not in (None, 'N/A'):
            return float(value)
    # A WebM streamed by a browser can carry no duration at all: read the packets.
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'packet=pts_time,duration_time',
                          '-of', 'csv=p=0', str(path)], capture_output=True, text=True, check=True)
    end = 0.0
    for line in out.stdout.splitlines():
        parts = [float(x) for x in line.split(',') if x not in ('', 'N/A')]
        if parts:
            end = max(end, sum(parts))
    if end <= 0:
        raise ValueError(f'{path.name} has no duration')
    return end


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
        if s.narration:
            narration = _narration_path(lab, s.narration)
            if not narration.is_file():
                errors.append(f'{r}: narration file {s.narration} is not in narration/')
            else:
                try:
                    probe(narration)
                except (subprocess.CalledProcessError, ValueError, KeyError, OSError):
                    errors.append(f'{r}: narration file {s.narration} could not be read as audio')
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
        try:
            length = probe(path)
        except (subprocess.CalledProcessError, ValueError, KeyError, OSError):
            errors.append(f'{r}: {s.clip} could not be read as a video (a recording cut off part way, '
                          'or a file still copying?)')
            continue
        for name, t in (('In', s.t_in), ('Out', s.t_out)):
            if t is not None and t > length + 0.05:
                errors.append(f'{r}: {name} is {t:g} s but {s.clip} is only {length:.1f} s long')
        if s.hide:
            try:
                w, h = size(path)
            except (subprocess.CalledProcessError, ValueError, KeyError, IndexError, OSError):
                errors.append(f'{r}: {s.clip} has no picture to measure Hide boxes against')
                continue
            for (x, y, bw, bh) in s.hide:
                if bw <= 0 or bh <= 0 or x + bw > w or y + bh > h:
                    errors.append(f'{r}: Hide box {x},{y},{bw},{bh} lies outside the {w}x{h} frame')
    return errors


def find_font(explicit: str | None = None) -> str:
    for candidate in ([explicit] if explicit else []) + FONTS:
        if Path(candidate).is_file():
            return candidate
    raise FileNotFoundError('no font found for captions; looked for ' + ' and '.join(FONTS)
                            + ' (pass --font PATH)')


def _esc(value: str) -> str:
    """Escape a path for use as a filter option value."""
    return value.replace('\\', '\\\\').replace(':', '\\:').replace("'", "\\'")


def _drawtext(font: str, textfile: Path, size: int, y: str) -> str:
    return (f"drawtext=fontfile={_esc(font)}:textfile={_esc(str(textfile))}:expansion=none"
            f":fontsize={size}:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=16"
            f":line_spacing=8:x=(w-text_w)/2:y={y}")


def _span(shot: Shot, lab: Path) -> float:
    if shot.title is not None:
        return shot.t_out or 0.0
    end = shot.t_out if shot.t_out is not None else probe_duration(lab / 'clips' / shot.clip)
    return end - (shot.t_in or 0.0)


def segment_cmd(shot: Shot, lab: Path, work: Path, index: int, font: str,
                narration_s: float | None) -> list[str]:
    """One FFmpeg command that renders this shot to work/seg-NNN.mp4."""
    w, h = FRAME
    span = _span(shot, lab)
    total = max(span, narration_s or 0.0)
    cmd = ['ffmpeg', '-v', 'error', '-y']
    if shot.title is not None:
        title_file = work / f'title-{index:03d}.txt'
        title_file.write_text(textwrap.fill(shot.title, 36), encoding='utf-8')
        cmd += ['-f', 'lavfi', '-i', f'color=c=black:s={w}x{h}:r={FPS}:d={span:g}']
        chain = [f'[0:v]format=yuv420p', _drawtext(font, title_file, 72, '(h-text_h)/2')]
        graph = ''
        current = None
    else:
        if shot.t_in:
            cmd += ['-ss', f'{shot.t_in:g}']
        cmd += ['-t', f'{span:g}', '-i', str(lab / 'clips' / shot.clip)]
        graph, current = '', '[0:v]'
        for i, (x, y, bw, bh) in enumerate(shot.hide):
            # A coarse mosaic: at most two rows of blocks across the box's short side,
            # so even a box drawn tight around one line of text loses its letters.
            block = max(15, min(bw, bh) // 2)
            graph += (f'{current}split[base{i}][tmp{i}];'
                      f'[tmp{i}]crop={bw}:{bh}:{x}:{y},'
                      f'scale={max(1, bw // block)}:{max(1, bh // block)}:flags=area,'
                      f'scale={bw}:{bh}:flags=neighbor[mosaic{i}];'
                      f'[base{i}][mosaic{i}]overlay={x}:{y}[hid{i}];')
            current = f'[hid{i}]'
        chain = [f'{current}scale={w}:{h}:force_original_aspect_ratio=decrease',
                 f'pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black',
                 f'fps={FPS}', 'setsar=1', 'format=yuv420p']
    if total - span > 0.001:
        chain.append(f'tpad=stop_mode=clone:stop_duration={total - span:g}')
    if shot.caption:
        cap_file = work / f'cap-{index:03d}.txt'
        cap_file.write_text(textwrap.fill(shot.caption, 60) if len(shot.caption) > 60 else shot.caption,
                            encoding='utf-8')
        chain.append(_drawtext(font, cap_file, 42, 'h-text_h-60'))
    graph += ','.join(chain) + '[v]'
    if shot.narration:
        cmd += ['-i', str(_narration_path(lab, shot.narration))]
    else:
        cmd += ['-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo']
    graph += ';[1:a]aresample=48000,apad[a]'
    cmd += ['-filter_complex', graph, '-map', '[v]', '-map', '[a]', '-t', f'{total:g}',
            '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-r', str(FPS),
            '-c:a', 'aac', '-ar', '48000', '-ac', '2', str(work / f'seg-{index:03d}.mp4')]
    return cmd


def _stamp(t: float) -> str:
    ms = round(t * 1000)
    return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'


def srt(shots_with_lengths: list[tuple[Shot, float]]) -> str:
    cues, start = [], 0.0
    for shot, length in shots_with_lengths:
        if shot.caption:
            cues.append(f'{len(cues) + 1}\n{_stamp(start)} --> {_stamp(start + length)}\n{shot.caption}\n')
        start += length
    return '\n'.join(cues)


def render(lab: Path, font: str | None = None, now: datetime | None = None) -> Path:
    lab = Path(lab)
    try:
        shots = parse_cut((lab / 'cut.md').read_text(encoding='utf-8'))
    except (OSError, ValueError) as e:
        raise SystemExit(f'cut.md: {e}')
    errors = check_cut(shots, lab)
    if errors:
        raise SystemExit('cut.md has problems; nothing was rendered:\n' + '\n'.join(errors))
    font = find_font(font)
    stamp = (now or datetime.now()).strftime('%Y%m%d-%H%M%S')
    out_dir = lab / 'out'
    out_dir.mkdir(exist_ok=True)
    video = out_dir / f'cut-{stamp}.mp4'
    lengths = []
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        listing = []
        for i, shot in enumerate(shots):
            narr = probe_duration(_narration_path(lab, shot.narration)) if shot.narration else None
            lengths.append((shot, max(_span(shot, lab), narr or 0.0)))
            print(f'shot {shot.row} of {len(shots)}', flush=True)
            subprocess.run(segment_cmd(shot, lab, work, i, font, narr), check=True)
            listing.append(f"file '{work / f'seg-{i:03d}.mp4'}'")
        (work / 'list.txt').write_text('\n'.join(listing) + '\n', encoding='utf-8')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(work / 'list.txt'),
                        '-c', 'copy', '-movflags', '+faststart', str(video)], check=True)
    video.with_suffix('.srt').write_text(srt(lengths), encoding='utf-8')
    share = out_dir / f'cut-{stamp}-share.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-vf', 'scale=1280:720',
                    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '28', '-pix_fmt', 'yuv420p',
                    '-c:a', 'aac', '-b:a', '96k', '-movflags', '+faststart', str(share)], check=True)
    return video


def _source(lab: Path, clip: str) -> Path:
    source = lab / clip if '/' in clip else lab / 'clips' / clip
    if not source.is_file():
        raise SystemExit(f'{clip} is not in clips/' if '/' not in clip else f'{clip} does not exist')
    return source


def _hide_boxes(lab: Path, clip: str) -> list[tuple[int, int, int, int]]:
    try:
        shots = parse_cut((lab / 'cut.md').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    return [box for shot in shots if shot.clip == clip for box in shot.hide]


def extract_frames(lab: Path, clip: str, times: list[str], show_hide: bool = False) -> list[Path]:
    """Stills from a clip in clips/, or from any file under the lab named by its path (out/cut-....mp4).

    With show_hide, every Hide box cut.md gives this clip is outlined in red on the still, so a box
    can be checked before rendering.
    """
    lab = Path(lab)
    source = _source(lab, clip)
    length = probe_duration(source)
    stamps = [(text, parse_time(text) or 0.0) for text in times]
    late = [text for text, t in stamps if t >= length]
    if late:
        raise SystemExit(f'{source.name} is only {length:.1f} s long; no still at {", ".join(late)}')
    boxes = _hide_boxes(lab, clip) if show_hide else []
    if show_hide and not boxes:
        print(f'cut.md has no Hide box for {clip}; the stills are plain.')
    outline = ','.join(f'drawbox=x={x}:y={y}:w={w}:h={h}:color=red:t=6' for x, y, w, h in boxes)
    (lab / 'frames').mkdir(exist_ok=True)
    paths = []
    for text, t in stamps:
        suffix = '-hide' if show_hide else ''
        out = lab / 'frames' / f'{source.stem}-{int(t // 60)}m{int(t % 60):02d}s{suffix}.png'
        cmd = ['ffmpeg', '-v', 'error', '-y', '-ss', f'{t:g}', '-i', str(source), '-frames:v', '1']
        if outline:
            cmd += ['-vf', outline]
        subprocess.run(cmd + [str(out)], check=True)
        if not out.is_file():
            raise SystemExit(f'FFmpeg made no still at {text} from {source.name}')
        paths.append(out)
    return paths


def contact_sheet(lab: Path, clip: str, every: float = 3.0, t_in: float | None = None,
                  t_out: float | None = None, cols: int = 4) -> tuple[Path, list[float]]:
    """One image of stills every few seconds, each labelled with its time, to check a whole shot."""
    lab = Path(lab)
    source = _source(lab, clip)
    end = min(t_out, probe_duration(source)) if t_out is not None else probe_duration(source)
    start = t_in or 0.0
    times, i = [], 0
    while round(start + i * every, 3) < end:
        times.append(round(start + i * every, 3))
        i += 1
    if not times:
        raise SystemExit(f'no stills between {start:g} s and {end:g} s')
    font = find_font()
    (lab / 'frames').mkdir(exist_ok=True)
    out = lab / 'frames' / f'{source.stem}-sheet.png'
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for n, t in enumerate(times):
            label = work / f'label-{n:03d}.txt'
            label.write_text(f'{int(t // 60)}:{t % 60:04.1f}', encoding='utf-8')
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{t:g}', '-i', str(source), '-frames:v', '1',
                            '-vf', f'scale=640:-2,{_drawtext(font, label, 28, "h-text_h-12")}',
                            str(work / f'still-{n:03d}.png')], check=True)
        rows = -(-len(times) // cols)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(work / 'still-%03d.png'),
                        '-vf', f'tile={cols}x{rows}', '-frames:v', '1', str(out)], check=True)
    return out, times


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    lab = Path(__file__).resolve().parent
    if argv[:1] == ['frames']:
        show = '--show-hide' in argv
        rest = [a for a in argv[1:] if a != '--show-hide']
        if len(rest) < 2:
            print('usage: python render.py frames <clip> <time> [<time> ...] [--show-hide]')
            return 2
        for p in extract_frames(lab, rest[0], rest[1:], show_hide=show):
            print(p.relative_to(lab))
        return 0
    if argv[:1] == ['sheet']:
        parser = argparse.ArgumentParser(prog='render.py sheet')
        parser.add_argument('clip')
        parser.add_argument('--every', type=float, default=3.0, help='seconds between stills (default 3)')
        parser.add_argument('--in', dest='t_in', default='', help='start, m:ss')
        parser.add_argument('--out', dest='t_out', default='', help='end, m:ss')
        a = parser.parse_args(argv[1:])
        sheet, times = contact_sheet(lab, a.clip, every=a.every, t_in=parse_time(a.t_in), t_out=parse_time(a.t_out))
        print(f'{sheet.relative_to(lab)}: {len(times)} stills, every {a.every:g} s, each labelled with its time')
        return 0
    font = None
    if argv[:1] == ['--font'] and len(argv) > 1:
        font = argv[1]
    video = render(lab, font=font)
    size_mb = video.with_name(video.stem + '-share.mp4').stat().st_size / 1e6
    print(f'{video.relative_to(lab)}\n{video.with_suffix(".srt").relative_to(lab)}\n'
          f'{video.stem}-share.mp4 ({size_mb:.1f} MB, the one to post)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
