"""Record the desktop, pointer and clicks included, into clips/.

    python capture.py <name>                       record 60 seconds into clips/<name>.mov
    python capture.py --seconds 20 <name>          record 20 seconds
    python capture.py --screen 1 <name>            record the second screen
    python capture.py --list                       list the screens
    python capture.py --pick                       list the open windows, by number
    python capture.py --windows 11,14              mark the area around those windows on the
                                                   desktop picture, save a still of it, and use it
                                                   for the next recording
    python capture.py --restore-desktop            put the desktop picture back

macOS only. The recording stops by itself after --seconds, so it works when
Claude Code runs it. On Windows, record with Xbox Game Bar or OBS Studio.
"""
from __future__ import annotations

from pathlib import Path
import argparse
import json
import re
import shutil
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


def capture_cmd(index: int, out: Path, seconds: int = 60, fps: int = 30,
                crop: tuple[int, int, int, int] | None = None) -> list[str]:
    cmd = ['ffmpeg', '-hide_banner', '-v', 'error', '-stats', '-y',
           '-f', 'avfoundation', '-capture_cursor', '1', '-capture_mouse_clicks', '1',
           '-pixel_format', 'nv12', '-framerate', str(fps), '-t', str(seconds), '-i', f'{index}:none']
    if crop:
        x, y, w, h = crop
        cmd += ['-vf', f'crop={w}:{h}:{x}:{y}']
    return cmd + ['-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', str(out)]


# Windows and screens, read through macOS's own JavaScript (no install needed).
WINDOWS_JS = """
ObjC.import('CoreGraphics');
var arr = ObjC.castRefToObject($.CGWindowListCopyWindowInfo(
  $.kCGWindowListOptionOnScreenOnly | $.kCGWindowListExcludeDesktopElements, $.kCGNullWindowID));
var out = [];
for (var i = 0; i < arr.count; i++) {
  var w = ObjC.deepUnwrap(arr.objectAtIndex(i)), b = w.kCGWindowBounds;
  out.push({id: w.kCGWindowNumber, pid: w.kCGWindowOwnerPID, app: w.kCGWindowOwnerName || '', title: w.kCGWindowName || '',
            layer: w.kCGWindowLayer, x: b.X, y: b.Y, w: b.Width, h: b.Height});
}
JSON.stringify(out);
"""
SCREENS_JS = """
ObjC.import('AppKit');
var s = $.NSScreen.screens, out = [];
for (var i = 0; i < s.count; i++) {
  var x = s.objectAtIndex(i), f = x.frame;
  out.push({x: f.origin.x, y: f.origin.y, w: f.size.width, h: f.size.height, scale: x.backingScaleFactor});
}
JSON.stringify(out);
"""
SET_WALLPAPER_JS = """
ObjC.import('AppKit');
function run(argv) {
  var screen = $.NSScreen.screens.objectAtIndex(parseInt(argv[1], 10));
  var ok = $.NSWorkspace.sharedWorkspace.setDesktopImageURLForScreenOptionsError(
    $.NSURL.fileURLWithPath(argv[0]), screen, $(), Ref());
  return ok ? 'ok' : 'failed';
}
"""
STORE = Path.home() / 'Library/Application Support/com.apple.wallpaper/Store/Index.plist'
REGION_FILE = '.capture-region.json'


def _jxa(script: str, *args: str) -> str:
    done = subprocess.run(['osascript', '-l', 'JavaScript', '-e', script, *args],
                          capture_output=True, text=True, timeout=20)
    if done.returncode != 0:
        raise RuntimeError(done.stderr.strip())
    return done.stdout.strip()


def parse_windows(raw: str) -> list[dict]:
    """Ordinary app windows (layer 0) big enough to film, front to back."""
    return [w for w in json.loads(raw) if w.get('layer') == 0 and w['w'] >= 80 and w['h'] >= 80]


def list_windows() -> list[dict]:
    return parse_windows(_jxa(WINDOWS_JS))


def list_screen_frames() -> list[dict]:
    return json.loads(_jxa(SCREENS_JS))


def grab_size(device: int) -> tuple[int, int] | None:
    """The pixel size of one frame from an FFmpeg screen, or None when no frame comes."""
    try:
        done = subprocess.run(['ffmpeg', '-hide_banner', '-f', 'avfoundation',
                               '-pixel_format', 'nv12', '-i', f'{device}:none', '-frames:v', '1',
                               '-f', 'null', '-'], capture_output=True, text=True, timeout=15)
    except subprocess.TimeoutExpired:
        return None
    m = re.search(r'Video:.*?(\d{3,5})x(\d{3,5})', done.stderr)
    return (int(m.group(1)), int(m.group(2))) if m else None


def device_for(screen: int, size: tuple[int, int], devices: list, measure=grab_size):
    """The FFmpeg screen showing macOS's screen number `screen`, matched by pixel size.

    FFmpeg's "Capture screen N" usually follows macOS's order; on a machine where it does not,
    the size finds the right one. None when frames come but no screen has that size.
    """
    order = ([devices[screen]] if screen < len(devices) else []) + \
            [d for i, d in enumerate(devices) if i != screen]
    seen = False
    for device in order:
        got = measure(device[0])
        if got is None:
            continue
        seen = True
        if tuple(got) == tuple(size):
            return device
    if not seen and screen < len(devices):
        return devices[screen]
    return None


def overlaps(a: dict, b: dict) -> bool:
    return a['x'] < b['x'] + b['w'] and b['x'] < a['x'] + a['w'] and a['y'] < b['y'] + b['h'] and b['y'] < a['y'] + a['h']


def area_points(windows: list[dict], margin: int = 16) -> dict:
    left = min(w['x'] for w in windows) - margin
    top = min(w['y'] for w in windows) - margin
    return {'x': left, 'y': top,
            'w': max(w['x'] + w['w'] for w in windows) + margin - left,
            'h': max(w['y'] + w['h'] for w in windows) + margin - top}


def covering(windows: list[dict], chosen_ids: list[int], area: dict) -> list[dict]:
    """Windows in front of a chosen one that reach into the area (the list runs front to back)."""
    order = [w['id'] for w in windows]
    last = max(order.index(i) for i in chosen_ids if i in order)
    return [w for w in windows[:last] if w['id'] not in chosen_ids and overlaps(w, area)]


def region_for(windows: list[dict], screens: list[dict], margin: int = 16):
    """(screen index, (x, y, w, h) in that screen's own pixels) around the windows.

    Window bounds use top-left coordinates from the main screen's corner; NSScreen
    frames use Cocoa's bottom-left ones, so each screen's top is flipped first.
    """
    main_h = screens[0]['h']
    left = min(w['x'] for w in windows) - margin
    top = min(w['y'] for w in windows) - margin
    right = max(w['x'] + w['w'] for w in windows) + margin
    bottom = max(w['y'] + w['h'] for w in windows) + margin
    cx, cy = (left + right) / 2, (top + bottom) / 2
    tops = [main_h - (s['y'] + s['h']) for s in screens]
    index = next((i for i, s in enumerate(screens)
                  if s['x'] <= cx < s['x'] + s['w'] and tops[i] <= cy < tops[i] + s['h']), 0)
    s, stop = screens[index], tops[index]
    left, right = max(left, s['x']), min(right, s['x'] + s['w'])
    top, bottom = max(top, stop), min(bottom, stop + s['h'])
    k = s['scale']
    x, y = int((left - s['x']) * k) // 2 * 2, int((top - stop) * k) // 2 * 2
    w = int((right - s['x']) * k) - x
    h = int((bottom - stop) * k) - y
    return index, (x, y, w // 2 * 2, h // 2 * 2)


GUIDE_COLOUR = '0xE8A317'


def guide_cmd(size: tuple[int, int], crop, out: Path) -> list[str]:
    """A desktop picture: amber, lettered 'not recorded', with the recorded area in black."""
    w, h = size
    font = '/System/Library/Fonts/Supplemental/Arial.ttf'
    step_x, step_y = max(w // 4, 400), max(h // 6, 200)
    words = [f"drawtext=fontfile={font}:text='not recorded':fontsize={max(h // 36, 24)}"
             f":fontcolor=black@0.35:x={x}:y={y}"
             for y in range(step_y // 2, h, step_y) for x in range(step_x // 4, w, step_x)]
    graph = ','.join(words)
    if crop:
        x, y, cw, ch = crop
        graph += f',drawbox=x={x}:y={y}:w={cw}:h={ch}:color=black:t=fill'
    return ['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color=c={GUIDE_COLOUR}:s={w}x{h}:d=1',
            '-vf', graph, '-frames:v', '1', str(out)]


def backup_path(lab: Path) -> Path:
    return Path(lab) / '.wallpaper-backup.plist'


def backup_wallpaper(lab: Path, store: Path | None = None) -> bool:
    """Save macOS's wallpaper settings once; an earlier backup is the original and is kept."""
    store = store or STORE
    if backup_path(lab).exists():
        return True
    if not store.is_file():
        return False
    shutil.copy2(store, backup_path(lab))
    return True


def restore_wallpaper(lab: Path, store: Path | None = None, run=None) -> bool:
    store = store or STORE
    backup = backup_path(lab)
    if not backup.is_file():
        return False
    shutil.copy2(backup, store)
    backup.unlink()
    try:  # the settings are back; restarting the agent only makes macOS show them now
        (run or (lambda cmd: subprocess.run(cmd, capture_output=True, timeout=10)))(['killall', 'WallpaperAgent'])
    except Exception:
        print('The desktop picture settings are restored; it may take a log out to show.')
    return True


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


def set_wallpaper(image: Path, screen: int) -> None:
    if _jxa(SET_WALLPAPER_JS, str(image), str(screen)) != 'ok':
        raise RuntimeError(f'macOS did not accept {image.name} as the desktop picture')


def _window_label(w: dict) -> str:
    return f"{w['app']}: {w['title']}" if w['title'] else w['app']


def mark_area(ids: list[int]) -> int:
    """Put the guide on the desktop picture, save a still of the area, and keep the area for recording."""
    windows = {w['id']: w for w in list_windows()}
    missing = [i for i in ids if i not in windows]
    if missing:
        print(f"No open window numbered {', '.join(map(str, missing))}. Run python capture.py --pick again; "
              'numbers change when windows close.')
        return 2
    chosen = [windows[i] for i in ids]
    in_front = covering(list(windows.values()), ids, area_points(chosen))
    frames = list_screen_frames()
    screen, crop = region_for(chosen, frames)
    f = frames[screen]
    device = device_for(screen, (int(f['w'] * f['scale']), int(f['h'] * f['scale'])), list_screens())
    if device is None:
        print('FFmpeg cannot find the screen those windows are on. Record with Cmd-Shift-5 instead.')
        return 1
    if not backup_wallpaper(LAB):
        print('This macOS keeps its desktop picture where capture.py cannot save it, so the desktop is left '
              'as it is. The area is still saved for the recording.')
    else:
        guides = LAB / 'frames'
        guides.mkdir(exist_ok=True)
        for i, f in enumerate(frames):
            size = (int(f['w'] * f['scale']), int(f['h'] * f['scale']))
            image = guides / f'.guide-screen{i}-{len(list(guides.glob(".guide-*")))}.png'
            subprocess.run(guide_cmd(size, crop if i == screen else None, image), check=True)
            set_wallpaper(image, i)
    (LAB / REGION_FILE).write_text(json.dumps({'screen': screen, 'device': device[0], 'crop': list(crop),
                                               'windows': [_window_label(w) for w in chosen]}))
    preview = LAB / 'frames' / 'region-preview.png'
    preview.parent.mkdir(exist_ok=True)
    x, y, w, h = crop
    try:
        subprocess.run(['ffmpeg', '-hide_banner', '-v', 'error', '-y', '-f', 'avfoundation',
                        '-pixel_format', 'nv12', '-i', f'{device[0]}:none', '-frames:v', '1',
                        '-vf', f'crop={w}:{h}:{x}:{y}', str(preview)], timeout=20, capture_output=True)
    except subprocess.TimeoutExpired:
        pass
    print(f"Marked the area around {', '.join(_window_label(w) for w in chosen)}: {w}x{h} pixels on "
          f'{device[1]}.')
    print('On the desktop, black is what will be recorded and amber is not. Keep what you film inside the '
          'black, and anything private out of it; the area stays fixed while recording.')
    for w in in_front:
        print(f'In front of the area: {_window_label(w)}. Move it out of the black or minimise it, '
              'or it will be recorded.')
    if preview.is_file():
        print(f'A still of exactly that area: frames/{preview.name}')
    else:
        print('No still could be taken. ' + PERMISSION_STEPS)
    print('Record with: python capture.py --seconds 60 <name>. Put the desktop back without recording: '
          'python capture.py --restore-desktop')
    return 0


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
    parser.add_argument('--pick', action='store_true', help='list the open windows and stop')
    parser.add_argument('--windows', help='window numbers from --pick, such as 11,14: mark the area around them')
    parser.add_argument('--restore-desktop', action='store_true', help='put the desktop picture back')
    args = parser.parse_args(argv)

    if platform_kind() != 'macos':
        print(WINDOWS_STEPS if platform_kind() == 'wsl' else
              'capture.py records the macOS desktop. On Linux use OBS Studio, or on Windows:\n\n' + WINDOWS_STEPS)
        return 2
    if args.restore_desktop:
        print('The desktop picture is back.' if restore_wallpaper(LAB) else 'Nothing to put back.')
        (LAB / REGION_FILE).unlink(missing_ok=True)
        return 0
    if args.pick:
        for w in list_windows():
            print(f"{w['id']:>6}  {_window_label(w)}  ({int(w['w'])}x{int(w['h'])})")
        print('Choose by number: python capture.py --windows <number>[,<number>]')
        return 0
    if args.windows:
        try:
            ids = [int(x) for x in args.windows.split(',') if x.strip()]
        except ValueError:
            print('Give window numbers from --pick, separated by commas, such as --windows 11,14')
            return 2
        return mark_area(ids)
    screens = list_screens()
    if not screens:
        print('FFmpeg found no screen to record. Run /cms-lab:init, or record with Cmd-Shift-5.')
        return 1
    if args.list or not args.name:
        for number, (_, name) in enumerate(screens):
            print(f'--screen {number}: {name}')
        return 0 if args.list else 2
    region_file = LAB / REGION_FILE
    crop = None
    if region_file.is_file():
        region = json.loads(region_file.read_text())
        number, crop = region['screen'], tuple(region['crop'])
        by_index = {d[0]: n for n, d in enumerate(screens)}
        number = by_index.get(region.get('device'), number)
        print(f"Recording only the marked area ({', '.join(region.get('windows', [])) or 'saved'}).")
    else:
        if args.screen is None and len(screens) > 1:
            print('There is more than one screen. Pick one and run again with --screen, '
                  'or mark windows with --pick and --windows:')
            for n, (_, name) in enumerate(screens):
                print(f'  --screen {n}: {name}')
            return 2
        number = args.screen or 0
    if not 0 <= number < len(screens):
        print(f'There is no screen {number}; run python capture.py --list')
        return 2
    try:
        return _record(screens[number], args, crop)
    finally:
        if restore_wallpaper(LAB):
            print('The desktop picture is back.')
        region_file.unlink(missing_ok=True)


def _record(device, args, crop) -> int:
    index, name = device
    out = LAB / 'clips' / f'{args.name}.mov'
    out.parent.mkdir(exist_ok=True)
    print(f'Recording {name} for {args.seconds} seconds into clips/{out.name}. It stops by itself.', flush=True)
    try:
        done = subprocess.run(capture_cmd(index, out, seconds=args.seconds, crop=crop),
                              timeout=args.seconds + 30)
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
