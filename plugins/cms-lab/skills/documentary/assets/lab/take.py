"""Record and replay browser takes with Playwright.

    python take.py record <name> <url>         click through a site; the clicks become takes/<name>.py
    python take.py play <name> [--labels]      replay the take with video on, into clips/<name>.webm
    python take.py login <url>                 sign in once; the session is kept in .auth/ (never shared)

A take is an ordinary Playwright script. Edit it as text (a different search
word, page.wait_for_timeout(3000) to hold a shot) and play it again.
"""
from __future__ import annotations

from pathlib import Path
import argparse
import runpy
import shutil
import subprocess
import sys
import tempfile

LAB = Path(__file__).resolve().parent
SIZE = (1920, 1080)
ACTIONS = ('click', 'dblclick', 'fill', 'press', 'check', 'uncheck', 'select_option')


# Recording happens in a visible window, which must fit a 13-inch laptop
# screen; replay always films at SIZE.
RECORD_SIZE = (1280, 800)


def record_cmd(name: str, url: str, lab: Path, size=RECORD_SIZE) -> list[str]:
    cmd = [sys.executable, '-m', 'playwright', 'codegen', '--target', 'python',
           '-o', str(Path(lab) / 'takes' / f'{name}.py'), '--viewport-size', f'{size[0]},{size[1]}']
    state = Path(lab) / '.auth' / 'state.json'
    if state.is_file():
        cmd += ['--load-storage', str(state)]
    return cmd + [url]


def login_cmd(url: str, lab: Path) -> list[str]:
    return [sys.executable, '-m', 'playwright', 'codegen', '--target', 'python',
            '--save-storage', str(Path(lab) / '.auth' / 'state.json'), url]


def _describe(locator, action: str, args: tuple) -> str:
    if action == 'fill' and args:
        try:
            secret = locator.evaluate(
                "el => el.type === 'password' || /password|one-time-code/i.test(el.autocomplete || '')",
                timeout=2000)
        except Exception:
            secret = True  # when in doubt, never put typed text on screen
        return 'type: (hidden)' if secret else f'type: {args[0]}'[:60]
    if action == 'press' and args:
        return f'press: {args[0]}'
    try:
        name = locator.evaluate(
            "el => (el.getAttribute('aria-label') || el.innerText || el.value || "
            "el.getAttribute('placeholder') || el.getAttribute('title') || el.tagName.toLowerCase())"
            ".trim().split('\\n')[0]", timeout=2000)
    except Exception:
        name = ''
    return f'{action.replace("_", " ")}: {name}'[:60]


def _patches(video_dir: Path, labels: bool, headless: bool, pause_ms: int):
    """Return (install, undo) for the Playwright patches used during a replay."""
    from playwright.sync_api import Browser, BrowserType, Locator
    from playwright.sync_api._context_manager import PlaywrightContextManager

    pointer = str(LAB / 'pointer.js')
    saved = {}
    opened = []

    def exit_(self, exc_type, exc, tb):
        # A take that fails part way: close its contexts while Playwright is still
        # running, so the video up to the failure is written out.
        if exc_type is not None:
            for context in opened:
                try:
                    context.close()
                except Exception:
                    pass
        return saved['exit'](self, exc_type, exc, tb)

    def launch(self, *args, **kwargs):
        if headless:
            kwargs['headless'] = True
        kwargs.setdefault('slow_mo', pause_ms)
        return saved['launch'](self, *args, **kwargs)

    def video_kwargs(kwargs):
        kwargs['record_video_dir'] = str(video_dir)
        kwargs['record_video_size'] = {'width': SIZE[0], 'height': SIZE[1]}
        kwargs['viewport'] = {'width': SIZE[0], 'height': SIZE[1]}
        return kwargs

    def new_context(self, *args, **kwargs):
        context = saved['new_context'](self, *args, **video_kwargs(kwargs))
        context.add_init_script(path=pointer)
        opened.append(context)
        return context

    def new_page(self, *args, **kwargs):
        context = new_context(self, *args, **kwargs)
        page = context.new_page()
        page._owned_context = context
        return page

    def wrap(action):
        original = getattr(Locator, action)

        def wrapped(self, *args, **kwargs):
            try:
                self.scroll_into_view_if_needed(timeout=5000)
                box = self.bounding_box(timeout=5000)
                if box:
                    self.page.mouse.move(box['x'] + box['width'] / 2, box['y'] + box['height'] / 2, steps=25)
                if labels:
                    self.page.evaluate('t => window.__cmsLabel && window.__cmsLabel(t)',
                                       _describe(self, action, args))
            except Exception:
                pass  # the drawing is decoration; the action itself still runs and reports its own errors
            return original(self, *args, **kwargs)

        return original, wrapped

    def install():
        saved['launch'] = BrowserType.launch
        saved['new_context'] = Browser.new_context
        saved['new_page'] = Browser.new_page
        saved['exit'] = PlaywrightContextManager.__exit__
        PlaywrightContextManager.__exit__ = exit_
        BrowserType.launch = launch
        Browser.new_context = new_context
        Browser.new_page = new_page
        for action in ACTIONS:
            original, wrapped = wrap(action)
            saved[action] = original
            setattr(Locator, action, wrapped)

    def undo():
        BrowserType.launch = saved['launch']
        Browser.new_context = saved['new_context']
        Browser.new_page = saved['new_page']
        PlaywrightContextManager.__exit__ = saved['exit']
        for action in ACTIONS:
            setattr(Locator, action, saved[action])

    return install, undo


def _keep_longest(video_dir: Path, dest: Path, required: bool = True) -> Path | None:
    videos = sorted(video_dir.glob('*.webm'), key=lambda p: p.stat().st_size, reverse=True)
    videos = [v for v in videos if v.stat().st_size > 0]
    if not videos:
        if not required:
            return None
        raise SystemExit('the take ran but recorded no video; does it open a page with context.new_page()?')
    dest.parent.mkdir(parents=True, exist_ok=True)
    # Playwright's WebM has no duration in its header; a copy through FFmpeg writes one.
    if shutil.which('ffmpeg'):
        done = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(videos[0]), '-c', 'copy', str(dest)])
        if done.returncode == 0:
            return dest
    shutil.move(str(videos[0]), dest)
    return dest


def play(name: str, lab: Path, labels: bool = False, headless: bool = False, pause_ms: int = 400) -> Path:
    lab = Path(lab)
    script = lab / 'takes' / f'{name}.py'
    if not script.is_file():
        raise SystemExit(f'no take called {name}: takes/{name}.py does not exist')
    with tempfile.TemporaryDirectory() as tmp:
        install, undo = _patches(Path(tmp), labels, headless, pause_ms)
        install()
        sys.path.insert(0, str(LAB))
        try:
            runpy.run_path(str(script), run_name='__main__')
        except Exception as error:
            failed = _keep_longest(Path(tmp), lab / 'clips' / f'{name}.failed.webm', required=False)
            raise SystemExit(_failure(error, script, failed, lab)) from None
        finally:
            sys.path.remove(str(LAB))
            undo()
        return _keep_longest(Path(tmp), lab / 'clips' / f'{name}.webm')


def _failure(error: Exception, script: Path, failed: Path | None, lab: Path) -> str:
    line = None
    tb = error.__traceback__
    while tb is not None:
        if Path(tb.tb_frame.f_code.co_filename).resolve() == script.resolve():
            line = tb.tb_lineno
        tb = tb.tb_next
    where = f'line {line} of takes/{script.name}' if line else f'takes/{script.name}'
    text = '\n'.join(str(error).strip().splitlines()[:3])
    lines = [f'The take stopped at {where}: {text}']
    if failed:
        lines.append(f'The video up to that point is clips/{failed.name}.')
    return '\n'.join(lines)


# Read from the page's markup rather than what is drawn, so a section under a
# closed tab (Commons hides the metadata when "Structured data" is open) still reads.
RECORD_JS = """() => {
  const clean = (t) => (t || '').replace(/\\s+/g, ' ').trim();
  const table = document.querySelector('table#mw_metadata');
  const metadata = table ? [...table.querySelectorAll('tr')]
    .map((r) => [clean(r.querySelector('th')?.textContent), clean(r.querySelector('td')?.textContent)])
    .filter(([k, v]) => k && v).map(([k, v]) => k + ': ' + v) : [];
  const categories = [...document.querySelectorAll('#mw-normal-catlinks ul li a')].map((a) => clean(a.textContent));
  const group = document.querySelector('.wbmi-entityview-statementsGroup-P180');
  const depicts = group ? [...group.querySelectorAll('.wbmi-item')]
    .map((i) => clean(i.querySelector('.wbmi-entity-label')?.textContent)).filter(Boolean) : [];
  return { metadata, categories, depicts };
}"""


def save_three(page, stem: str, lab: Path | None = None) -> list[Path]:
    """Three images of one page: what a person sees, what a screen reader gets, what the archive records."""
    frames = Path(lab or LAB) / 'frames'
    frames.mkdir(parents=True, exist_ok=True)
    screen = frames / f'{stem}-screen.png'
    page.screenshot(path=str(screen))
    aria = frames / f'{stem}-aria.txt'
    aria.write_text(page.locator('body').aria_snapshot(), encoding='utf-8')
    found = page.evaluate(RECORD_JS)
    sections = [('Metadata', found['metadata']), ('Categories', found['categories']),
                ('Depicts', found['depicts'])]
    record = frames / f'{stem}-record.md'
    lines = [f'# {page.title()}', '', page.url, '']
    for heading, items in sections:
        body = '\n'.join(f'- {item}' for item in items) if items else '(not on this page)'
        lines += [f'## {heading}', '', body, '']
    record.write_text('\n'.join(lines), encoding='utf-8')
    return [screen, aria, record]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog='take.py', description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest='command', required=True)
    rec = sub.add_parser('record', help='record a take by clicking')
    rec.add_argument('name')
    rec.add_argument('url')
    ply = sub.add_parser('play', help='replay a take with video on')
    ply.add_argument('name')
    ply.add_argument('--labels', action='store_true', help='show a label for each action')
    ply.add_argument('--headless', action='store_true', help='run without a visible window')
    ply.add_argument('--pause', type=int, default=400, help='milliseconds after each action (default 400)')
    log = sub.add_parser('login', help='sign in once and keep the session in .auth/')
    log.add_argument('url')
    args = parser.parse_args(argv)

    if args.command == 'record':
        (LAB / 'takes').mkdir(exist_ok=True)
        print(f'Recording takes/{args.name}.py. Click through the site, then close the browser window.')
        code = subprocess.run(record_cmd(args.name, args.url, LAB)).returncode
        if code == 0 and (LAB / 'takes' / f'{args.name}.py').is_file():
            print(f'Saved takes/{args.name}.py. Play it with: python take.py play {args.name} --labels')
        return code
    if args.command == 'login':
        (LAB / '.auth').mkdir(exist_ok=True)
        return subprocess.run(login_cmd(args.url, LAB)).returncode
    clip = play(args.name, LAB, labels=args.labels, headless=args.headless, pause_ms=args.pause)
    print(f'Saved {clip.relative_to(LAB)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
