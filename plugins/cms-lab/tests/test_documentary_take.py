"""Run with Playwright installed: python -m unittest plugins/cms-lab/tests/test_documentary_take.py"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ASSETS = Path(__file__).resolve().parents[1] / 'skills/documentary/assets/lab'
sys.path.insert(0, str(ASSETS))
import take


def playwright_ready():
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            p.chromium.launch(headless=True).close()
        return True
    except Exception:
        return False


READY = playwright_ready()
HAS_FFMPEG = shutil.which('ffprobe') is not None

SITE = """<!doctype html><html><body style="font:24px sans-serif">
<h1>Test site</h1><div style="height:2000px"></div>
<button onclick="document.getElementById('out').textContent='clicked'">Go</button>
<button onclick="window.open('second.html')">Open</button>
<a href="#more">More</a><p id="out"></p>
<input type="password" aria-label="Password">
<div style="display:none"><table id="mw_metadata"><tr><th>Camera</th><td>Nikon D90</td></tr>
<tr><th>ISO speed rating</th><td>500</td></tr></table></div>
<div id="mw-normal-catlinks">Categories: <ul><li><a href="#">Dodge Hall</a></li><li><a href="#">2023</a></li></ul></div>
</body></html>"""

TAKE = """from playwright.sync_api import Playwright, sync_playwright


def run(playwright: Playwright) -> None:
    browser = playwright.chromium.launch(headless=False)
    context = browser.new_context()
    page = context.new_page()
    page.goto({url!r})
{body}
    context.close()
    browser.close()


with sync_playwright() as playwright:
    run(playwright)
"""


def lab_dir():
    lab = Path(tempfile.mkdtemp())
    for sub in ('takes', 'clips', 'frames'):
        (lab / sub).mkdir()
    (lab / 'site.html').write_text(SITE)
    (lab / 'second.html').write_text('<!doctype html><p>second page</p>')
    return lab


def duration(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                          '-of', 'default=nw=1:nk=1', str(path)], capture_output=True, text=True)
    return float(out.stdout.strip() or 0)


class CommandTest(unittest.TestCase):
    def test_record_cmd(self):
        lab = Path(tempfile.mkdtemp())
        self.assertEqual(take.record_cmd('commons', 'https://commons.wikimedia.org', lab), [
            sys.executable, '-m', 'playwright', 'codegen', '--target', 'python',
            '-o', str(lab / 'takes' / 'commons.py'), '--viewport-size', '1280,800',
            'https://commons.wikimedia.org'])
        (lab / '.auth').mkdir()
        (lab / '.auth/state.json').write_text('{}')
        cmd = take.record_cmd('commons', 'https://commons.wikimedia.org', lab)
        self.assertIn('--load-storage', cmd)
        self.assertEqual(cmd[-1], 'https://commons.wikimedia.org')

    def test_login_cmd(self):
        lab = Path(tempfile.mkdtemp())
        cmd = take.login_cmd('https://example.org', lab)
        self.assertIn('--save-storage', cmd)
        self.assertIn(str(lab / '.auth' / 'state.json'), cmd)


@unittest.skipUnless(READY and HAS_FFMPEG, 'needs Playwright with Chromium, and ffprobe')
class PlayTest(unittest.TestCase):
    def write_take(self, lab, name, body):
        url = (lab / 'site.html').as_uri()
        (lab / 'takes' / f'{name}.py').write_text(TAKE.format(url=url, body=body))

    def test_play_records_video_with_pointer(self):
        lab = lab_dir()
        self.write_take(lab, 't', '\n'.join([
            '    page.get_by_role("button", name="Go").click()',
            '    page.get_by_role("link", name="More").click()',
            '    from pathlib import Path',
            f'    Path({str(lab / "pointer.txt")!r}).write_text(str(page.locator("#cms-pointer").count()))',
            '    bottom = page.evaluate("parseInt(getComputedStyle(document.getElementById(\'cms-label\')).bottom)")',
            f'    Path({str(lab / "label.txt")!r}).write_text(str(bottom))',
        ]))
        clip = take.play('t', lab, labels=True, headless=True)
        self.assertEqual(clip, lab / 'clips' / 't.webm')
        self.assertTrue(clip.is_file())
        self.assertGreater(duration(clip), 1.0)
        self.assertEqual((lab / 'pointer.txt').read_text(), '1')
        # the label sits above the band render.py uses for captions (60 px margin, about 90 px tall)
        self.assertGreaterEqual(int((lab / 'label.txt').read_text()), 150)

    def test_play_keeps_longest_video_with_popup(self):
        lab = lab_dir()
        self.write_take(lab, 'pop', '\n'.join([
            '    with page.expect_popup() as info:',
            '        page.get_by_role("button", name="Open").click()',
            '    info.value.wait_for_load_state()',
        ]))
        clip = take.play('pop', lab, headless=True)
        self.assertTrue(clip.is_file())
        self.assertEqual(sorted(p.name for p in (lab / 'clips').iterdir()), ['pop.webm'])

    def test_password_label_is_hidden(self):
        lab = lab_dir()
        self.write_take(lab, 'pw', '\n'.join([
            '    page.get_by_label("Password").fill("hunter2-secret")',
            '    from pathlib import Path',
            f'    Path({str(lab / "labels.txt")!r}).write_text(page.locator("#cms-label").text_content())',
        ]))
        take.play('pw', lab, labels=True, headless=True)
        text = (lab / 'labels.txt').read_text()
        self.assertIn('type: (hidden)', text)
        self.assertNotIn('hunter2', text)

    def test_failed_take_keeps_partial_clip(self):
        lab = lab_dir()
        self.write_take(lab, 'bad', '\n'.join([
            '    page.set_default_timeout(1500)',
            '    page.get_by_role("button", name="Go").click()',
            '    page.get_by_role("button", name="Nowhere").click()',
        ]))
        with self.assertRaises(SystemExit) as cm:
            take.play('bad', lab, headless=True)
        message = str(cm.exception.code)
        self.assertIn('Nowhere', message)
        self.assertIn('bad.failed.webm', message)
        self.assertTrue((lab / 'clips/bad.failed.webm').is_file())
        self.assertFalse((lab / 'clips/bad.webm').exists())

    def test_save_three(self):
        from playwright.sync_api import sync_playwright
        lab = lab_dir()
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto((lab / 'site.html').as_uri())
            paths = take.save_three(page, 'x', lab)
            browser.close()
        self.assertEqual([q.name for q in paths], ['x-screen.png', 'x-aria.txt', 'x-record.md'])
        for q in paths:
            self.assertTrue(q.is_file())
        record = (lab / 'frames/x-record.md').read_text()
        self.assertIn('- Camera: Nikon D90\n- ISO speed rating: 500', record)
        self.assertIn('- Dodge Hall\n- 2023', record)
        depicts = record[record.index('Depicts'):]
        self.assertIn('(not on this page)', depicts)
        self.assertIn('button', (lab / 'frames/x-aria.txt').read_text())
        png = (lab / 'frames/x-screen.png').read_bytes()
        width, height = int.from_bytes(png[16:20], 'big'), int.from_bytes(png[20:24], 'big')
        self.assertEqual((width, height), (1280, 720))  # the viewport: a full-page shot resizes the filmed page

    def test_save_three_reads_commons_depicts(self):
        from playwright.sync_api import sync_playwright
        lab = lab_dir()
        page_html = SITE.replace('</body>', '<div class="wbmi-entityview-statementsGroup-P180">'
                                 '<h4 class="wbmi-entity-label">depicts</h4>'
                                 '<div class="wbmi-item"><span class="wbmi-entity-label">portico</span></div>'
                                 '<div class="wbmi-item"><span class="wbmi-entity-label">Dodge Hall</span></div>'
                                 '</div></body>')
        (lab / 'site.html').write_text(page_html)
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto((lab / 'site.html').as_uri())
            take.save_three(page, 'y', lab)
            browser.close()
        record = (lab / 'frames/y-record.md').read_text()
        self.assertIn('## Depicts\n\n- portico\n- Dodge Hall\n', record)


if __name__ == '__main__':
    unittest.main()
