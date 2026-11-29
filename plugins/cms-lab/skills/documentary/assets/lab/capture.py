"""Record the desktop, pointer and clicks included, into clips/.

    python capture.py <name>                       record 60 seconds into clips/<name>.mov
    python capture.py --seconds 20 <name>          record 20 seconds
    python capture.py --screen 1 <name>            record the second screen
    python capture.py --list                       list the screens

macOS only. The recording stops by itself after --seconds, so it works when
Claude Code runs it. On Windows, record with Xbox Game Bar or OBS Studio.
"""
from __future__ import annotations

from pathlib import Path
import argparse
import re
import subprocess
import sys

LAB = Path(__file__).resolve().parent

WINDOWS_STEPS = """FFmpeg inside WSL cannot see the Windows desktop, so record on the Windows side:

  Xbox Game Bar: press Win+Alt+R to start, and Win+Alt+R again to stop.
    The file lands in Videos\\Captures. Game Bar records one app window, not the desktop.
  OBS Studio (obsproject.com): add a Display Capture source, then Start Recording.
    It records the whole screen and shows the pointer.

Then move the file into clips/ in the lab. From WSL:
  cp "/mnt/c/Users/<you>/Videos/Captures/<file>.mp4" ~/cms-lab/documentary/clips/
"""

PERMISSION_STEPS = """macOS has not let this terminal record the screen.

  1. Open System Settings, Privacy & Security, Screen & System Audio Recording
     (on older macOS: Screen Recording).
  2. Turn on the app you run Claude Code in (Terminal, iTerm, VS Code, or Claude).
  3. Quit that app completely and open it again, then rerun capture.py.

Or use macOS's own recorder: Cmd-Shift-5, Options, Show Mouse Clicks, and move
the file into clips/.
"""


def platform_kind() -> str:
    if sys.platform == 'darwin':
        return 'macos'
    try:
        if 'microsoft' in Path('/proc/version').read_text().lower():
            return 'wsl'
    except OSError:
        pass
    return 'linux'


def parse_screens(listing: str) -> list[tuple[int, str]]:
    """The screens in `ffmpeg -f avfoundation -list_devices true -i ""` output, as (device index, name)."""
    screens, in_video = [], False
    for line in listing.splitlines():
        if 'AVFoundation video devices' in line:
            in_video = True
            continue
        if 'AVFoundation audio devices' in line:
            in_video = False
            continue
        m = re.search(r'\[(\d+)\] (Capture screen \d+)', line)
        if in_video and m:
            screens.append((int(m.group(1)), m.group(2)))
    return screens


def list_screens() -> list[tuple[int, str]]:
    done = subprocess.run(['ffmpeg', '-hide_banner', '-f', 'avfoundation', '-list_devices', 'true', '-i', ''],
                          capture_output=True, text=True)
    return parse_screens(done.stderr)


def capture_cmd(index: int, out: Path, seconds: int = 60, fps: int = 30) -> list[str]:
    return ['ffmpeg', '-hide_banner', '-v', 'error', '-stats', '-y',
            '-f', 'avfoundation', '-capture_cursor', '1', '-capture_mouse_clicks', '1',
            '-pixel_format', 'nv12', '-framerate', str(fps), '-t', str(seconds), '-i', f'{index}:none',
            '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', str(out)]


def _duration(path: Path) -> float:
    done = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                           '-of', 'default=nw=1:nk=1', str(path)], capture_output=True, text=True)
    try:
        return float(done.stdout.strip())
    except ValueError:
        return 0.0


def all_black(path: Path) -> bool:
    """True when black frames cover at least 95 percent of the recording."""
    done = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(path), '-vf', 'blackdetect=d=0.5:pix_th=0.05',
                           '-an', '-f', 'null', '-'], capture_output=True, text=True)
    black = sum(float(x) for x in re.findall(r'black_duration:([\d.]+)', done.stderr))
    total = _duration(path)
    return total > 0 and black >= 0.95 * total


def _set_aside(out: Path) -> None:
    """Rename a broken recording so it does not sit in clips/ looking like a take."""
    if out.is_file():
        out.rename(out.with_name(f'{out.stem}.failed.mov'))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog='capture.py', description='Record the desktop into clips/.')
    parser.add_argument('name', nargs='?', help='the clip name, saved as clips/<name>.mov')
    parser.add_argument('--seconds', type=int, default=60, help='how long to record (default 60)')
    parser.add_argument('--screen', type=int, help='which screen, by its number in --list')
    parser.add_argument('--list', action='store_true', help='list the screens and stop')
    args = parser.parse_args(argv)

    if platform_kind() != 'macos':
        print(WINDOWS_STEPS if platform_kind() == 'wsl' else
              'capture.py records the macOS desktop. On Linux use OBS Studio, or on Windows:\n\n' + WINDOWS_STEPS)
        return 2
    screens = list_screens()
    if not screens:
        print('FFmpeg found no screen to record. Run /cms-lab:init, or record with Cmd-Shift-5.')
        return 1
    if args.list or not args.name:
        for number, (_, name) in enumerate(screens):
            print(f'--screen {number}: {name}')
        return 0 if args.list else 2
    if args.screen is None and len(screens) > 1:
        print('There is more than one screen. Pick one and run again with --screen:')
        for number, (_, name) in enumerate(screens):
            print(f'  --screen {number}: {name}')
        return 2
    number = args.screen or 0
    if number >= len(screens):
        print(f'There is no screen {number}; run python capture.py --list')
        return 2
    index, name = screens[number]
    out = LAB / 'clips' / f'{args.name}.mov'
    out.parent.mkdir(exist_ok=True)
    print(f'Recording {name} for {args.seconds} seconds into clips/{out.name}. It stops by itself.', flush=True)
    try:
        done = subprocess.run(capture_cmd(index, out, seconds=args.seconds), timeout=args.seconds + 30)
    except subprocess.TimeoutExpired:
        _set_aside(out)
        print(f'FFmpeg did not stop after {args.seconds} seconds and received no picture, so it was stopped. '
              'On macOS this usually means the same thing as a black recording:\n\n' + PERMISSION_STEPS)
        return 1
    if done.returncode != 0 or not out.is_file():
        _set_aside(out)
        print('The recording failed. ' + PERMISSION_STEPS)
        return 1
    if all_black(out):
        black = out.with_name(f'{args.name}.black.mov')
        out.rename(black)
        print('The recording is black. ' + PERMISSION_STEPS + f'\nThe black file was kept as clips/{black.name}.')
        return 1
    print(f'Saved clips/{out.name}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
