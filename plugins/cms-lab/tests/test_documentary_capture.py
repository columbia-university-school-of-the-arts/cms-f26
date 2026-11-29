"""Run: python3 -m unittest plugins/cms-lab/tests/test_documentary_capture.py"""
import contextlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ASSETS = Path(__file__).resolve().parents[1] / 'skills/documentary/assets/lab'
sys.path.insert(0, str(ASSETS))
import capture

LISTING = """[AVFoundation indev @ 0x1] AVFoundation video devices:
[AVFoundation indev @ 0x1] [0] FaceTime HD Camera
[AVFoundation indev @ 0x1] [1] Capture screen 0
[AVFoundation indev @ 0x1] [2] Capture screen 1
[AVFoundation indev @ 0x1] AVFoundation audio devices:
[AVFoundation indev @ 0x1] [0] MacBook Pro Microphone
[AVFoundation indev @ 0x1] [1] Capture screen 9 (an audio device with an odd name)
"""


class CaptureTest(unittest.TestCase):
    def test_parse_screens(self):
        self.assertEqual(capture.parse_screens(LISTING), [(1, 'Capture screen 0'), (2, 'Capture screen 1')])

    def test_capture_cmd(self):
        cmd = capture.capture_cmd(1, Path('clips/demo.mov'))
        for item in ('-f', 'avfoundation', '-capture_cursor', '1', '-capture_mouse_clicks', '-t', '60', '1:none'):
            self.assertIn(item, cmd)
        self.assertEqual(cmd[cmd.index('-t') + 1], '60')
        self.assertEqual(cmd[-1], 'clips/demo.mov')
        # FFmpeg 9's screen input refuses its default yuv420p and then waits forever
        self.assertLess(cmd.index('-pixel_format'), cmd.index('-i'))
        self.assertEqual(cmd[cmd.index('-pixel_format') + 1], 'nv12')

    def test_stuck_capture_is_stopped(self):
        out = io.StringIO()
        tmp = Path(tempfile.mkdtemp())
        stuck = subprocess.TimeoutExpired(cmd='ffmpeg', timeout=50)

        def hang(*args, **kwargs):
            (tmp / 'clips' / 'demo.mov').write_bytes(b'truncated')
            raise stuck
        with mock.patch.object(capture, 'platform_kind', return_value='macos'), \
                mock.patch.object(capture, 'list_screens', return_value=[(1, 'Capture screen 0')]), \
                mock.patch.object(capture, 'LAB', tmp), \
                mock.patch.object(capture.subprocess, 'run', side_effect=hang) as run, \
                contextlib.redirect_stdout(out):
            code = capture.main(['--seconds', '20', 'demo'])
        self.assertEqual(code, 1)
        self.assertEqual(run.call_args.kwargs['timeout'], 50)
        self.assertIn('did not stop', out.getvalue())
        self.assertIn('Screen & System Audio Recording', out.getvalue())
        # the broken file must not sit in clips/ looking like a take
        self.assertFalse((tmp / 'clips' / 'demo.mov').exists())
        self.assertTrue((tmp / 'clips' / 'demo.failed.mov').exists())

    @unittest.skipUnless(shutil.which('ffmpeg'), 'needs ffmpeg')
    def test_all_black(self):
        tmp = Path(tempfile.mkdtemp())
        for name, src in (('black.mp4', 'color=c=black:s=320x240:d=2'), ('bars.mp4', 'testsrc=s=320x240:d=2')):
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', src, '-pix_fmt', 'yuv420p',
                            str(tmp / name)], check=True)
        self.assertTrue(capture.all_black(tmp / 'black.mp4'))
        self.assertFalse(capture.all_black(tmp / 'bars.mp4'))

    def test_wsl_message(self):
        out = io.StringIO()
        with mock.patch.object(capture, 'platform_kind', return_value='wsl'), contextlib.redirect_stdout(out):
            code = capture.main(['demo'])
        self.assertEqual(code, 2)
        self.assertIn('Win+Alt+R', out.getvalue())
        self.assertIn('OBS', out.getvalue())


if __name__ == '__main__':
    unittest.main()


# Two screens as NSScreen reports them (Cocoa: origin at the bottom left of the main screen),
# like the instructor's: a Retina laptop and a 2560x1440 monitor to its right.
SCREENS = [
    {'x': 0, 'y': 0, 'w': 1800, 'h': 1169, 'scale': 2},
    {'x': 1800, 'y': 0, 'w': 2560, 'h': 1440, 'scale': 1},
]


class WindowRegionTest(unittest.TestCase):
    def test_parse_windows_keeps_ordinary_windows(self):
        raw = json.dumps([
            {'id': 11, 'app': 'Safari', 'title': 'Wikimedia Commons', 'layer': 0, 'x': 75, 'y': 55, 'w': 1306, 'h': 1031},
            {'id': 12, 'app': 'Dock', 'title': '', 'layer': 20, 'x': 0, 'y': 0, 'w': 1800, 'h': 80},
            {'id': 13, 'app': 'Safari', 'title': '', 'layer': 0, 'x': 10, 'y': 10, 'w': 20, 'h': 20},
            {'id': 14, 'app': 'iTerm2', 'title': 'claude', 'layer': 0, 'x': 900, 'y': 100, 'w': 800, 'h': 900},
        ])
        wins = capture.parse_windows(raw)
        self.assertEqual([w['id'] for w in wins], [11, 14])

    def test_region_on_a_retina_screen_in_its_own_pixels(self):
        wins = [{'id': 11, 'x': 75, 'y': 55, 'w': 1306, 'h': 1031}]
        screen, crop = capture.region_for(wins, SCREENS, margin=0)
        self.assertEqual(screen, 0)
        self.assertEqual(crop, (150, 110, 2612, 2062))

    def test_region_joins_windows_adds_margin_and_clips_to_the_screen(self):
        wins = [{'id': 1, 'x': 0, 'y': 30, 'w': 600, 'h': 400},
                {'id': 2, 'x': 700, 'y': 500, 'w': 1200, 'h': 800}]  # runs past the right edge
        screen, (x, y, w, h) = capture.region_for(wins, SCREENS, margin=16)
        self.assertEqual(screen, 0)
        self.assertEqual((x, y), (0, 28))           # margin clipped at the left edge
        self.assertEqual(x + w, 3600)               # clipped at the right edge, in pixels
        self.assertEqual(y + h, 2338)               # clipped at the bottom
        self.assertEqual((w % 2, h % 2), (0, 0))    # even sizes for H.264

    def test_region_on_the_second_screen(self):
        wins = [{'id': 5, 'x': 2000, 'y': 100, 'w': 1000, 'h': 700}]
        screen, crop = capture.region_for(wins, SCREENS, margin=0)
        self.assertEqual(screen, 1)
        # Cocoa y=0 aligns the monitor's bottom with the laptop's, so its top is 271 points higher
        self.assertEqual(crop, (200, 370, 1000, 700))

    def test_region_converts_cocoa_y_for_a_screen_above(self):
        screens = SCREENS + [{'x': 0, 'y': 1169, 'w': 1800, 'h': 1169, 'scale': 1}]  # stacked above the main
        wins = [{'id': 6, 'x': 100, 'y': -1000, 'w': 400, 'h': 300}]  # top-left coordinates: above the main
        screen, crop = capture.region_for(wins, screens, margin=0)
        self.assertEqual(screen, 2)
        self.assertEqual(crop, (100, 168, 400, 300))  # 169 rounded down to even

    def test_capture_cmd_crops(self):
        cmd = capture.capture_cmd(1, Path('clips/demo.mov'), crop=(150, 110, 2612, 2062))
        self.assertIn('crop=2612:2062:150:110', cmd[cmd.index('-vf') + 1])

    def test_guide_images(self):
        cmd = capture.guide_cmd((3600, 2338), (150, 110, 2612, 2062), Path('g.png'))
        graph = cmd[cmd.index('-vf') + 1]
        self.assertIn('drawbox=x=150:y=110:w=2612:h=2062:color=black:t=fill', graph)
        self.assertIn('not recorded', ' '.join(cmd) + Path(cmd[cmd.index('-vf') + 1]).name)
        other = capture.guide_cmd((2560, 1440), None, Path('o.png'))
        self.assertNotIn('drawbox', other[other.index('-vf') + 1])


class WallpaperTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.store = self.tmp / 'Index.plist'
        self.store.write_bytes(b'original settings')
        self.lab = self.tmp / 'lab'
        self.lab.mkdir()
        self.calls = []

    def test_backup_then_restore_puts_the_settings_back(self):
        capture.backup_wallpaper(self.lab, store=self.store)
        self.store.write_bytes(b'guide settings')
        capture.restore_wallpaper(self.lab, store=self.store, run=self.calls.append)
        self.assertEqual(self.store.read_bytes(), b'original settings')
        self.assertEqual(self.calls, [['killall', 'WallpaperAgent']])
        self.assertFalse(capture.backup_path(self.lab).exists())

    def test_backup_never_overwrites_an_earlier_backup(self):
        # a capture that crashed left its backup: the guide is still up, so the store now holds the guide
        capture.backup_wallpaper(self.lab, store=self.store)
        self.store.write_bytes(b'guide settings')
        capture.backup_wallpaper(self.lab, store=self.store)
        capture.restore_wallpaper(self.lab, store=self.store, run=self.calls.append)
        self.assertEqual(self.store.read_bytes(), b'original settings')

    def test_restore_without_a_backup_does_nothing(self):
        self.assertFalse(capture.restore_wallpaper(self.lab, store=self.store, run=self.calls.append))
        self.assertEqual(self.store.read_bytes(), b'original settings')
        self.assertEqual(self.calls, [])


WINDOWS = [{'id': 11, 'pid': 501, 'app': 'Safari', 'title': 'Wikimedia Commons', 'layer': 0, 'x': 75, 'y': 55, 'w': 1306, 'h': 1031},
           {'id': 14, 'pid': 502, 'app': 'iTerm2', 'title': 'claude', 'layer': 0, 'x': 900, 'y': 100, 'w': 800, 'h': 900}]


class FlowTest(unittest.TestCase):
    def setUp(self):
        self.lab = Path(tempfile.mkdtemp())
        (self.lab / 'clips').mkdir()
        self.store = self.lab / 'store.plist'
        self.store.write_bytes(b'original')
        self.patches = [
            mock.patch.object(capture, 'platform_kind', return_value='macos'),
            mock.patch.object(capture, 'LAB', self.lab),
            mock.patch.object(capture, 'STORE', self.store),
            mock.patch.object(capture, 'list_windows', return_value=WINDOWS),
            mock.patch.object(capture, 'list_screen_frames', return_value=SCREENS),
            mock.patch.object(capture, 'list_screens', return_value=[(3, 'Capture screen 0'), (4, 'Capture screen 1')]),
        ]
        for p in self.patches:
            p.start()
        self.addCleanup(lambda: [p.stop() for p in self.patches])

    def main(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = capture.main(list(argv))
        return code, out.getvalue()

    def test_pick_lists_windows_by_id(self):
        code, out = self.main('--pick')
        self.assertEqual(code, 0)
        self.assertIn('11  Safari: Wikimedia Commons', out)
        self.assertIn('14  iTerm2: claude', out)

    def test_windows_marks_the_area_and_saves_it(self):
        made = []

        def run(cmd, **kw):
            made.append(cmd)
            if cmd[0] == 'ffmpeg':
                Path(cmd[-1]).write_bytes(b'png')
            return subprocess.CompletedProcess(cmd, 0, '', '')
        with mock.patch.object(capture.subprocess, 'run', side_effect=run), \
                mock.patch.object(capture, 'set_wallpaper') as setw:
            code, out = self.main('--windows', '11,14')
        self.assertEqual(code, 0, out)
        region = json.loads((self.lab / capture.REGION_FILE).read_text())
        self.assertEqual(region['screen'], 0)
        self.assertEqual(region['crop'], list(capture.region_for(WINDOWS, SCREENS)[1]))
        self.assertEqual(sorted(c.args[1] for c in setw.call_args_list), [0, 1])  # both screens get a guide
        self.assertTrue(capture.backup_path(self.lab).exists())
        self.assertIn('region-preview.png', out)
        self.assertTrue(any('crop=' in ' '.join(c) and '-frames:v' in c for c in made))  # the preview still

    def test_windows_names_what_covers_the_area_and_moves_nothing(self):
        # Activating the chosen app switched a monitor to another Space in a live test, so nothing is raised.
        teams = {'id': 20, 'pid': 600, 'app': 'Microsoft Teams', 'title': 'Chat', 'layer': 0,
                 'x': 400, 'y': 300, 'w': 600, 'h': 500}
        far = {'id': 21, 'pid': 601, 'app': 'Mail', 'title': 'Inbox', 'layer': 0,
               'x': 2000, 'y': 100, 'w': 600, 'h': 500}   # on the other screen
        behind = {'id': 22, 'pid': 602, 'app': 'Notes', 'title': 'Private', 'layer': 0,
                  'x': 100, 'y': 100, 'w': 300, 'h': 300}  # behind Safari
        with mock.patch.object(capture, 'list_windows', return_value=[teams, far, WINDOWS[0], behind]), \
                mock.patch.object(capture, 'set_wallpaper'), \
                mock.patch.object(capture, '_jxa', side_effect=AssertionError('no app is activated')), \
                mock.patch.object(capture.subprocess, 'run',
                                  side_effect=lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, '', '')):
            code, out = self.main('--windows', '11')
        self.assertEqual(code, 0, out)
        self.assertIn('In front of the area: Microsoft Teams: Chat', out)
        self.assertNotIn('Mail', out)
        self.assertNotIn('Notes', out)

    def test_overlapping_windows(self):
        region = {'x': 0, 'y': 0, 'w': 100, 'h': 100}
        self.assertTrue(capture.overlaps({'x': 50, 'y': 50, 'w': 100, 'h': 100}, region))
        self.assertFalse(capture.overlaps({'x': 100, 'y': 0, 'w': 50, 'h': 50}, region))

    def test_unknown_window_id(self):
        code, out = self.main('--windows', '99')
        self.assertEqual(code, 2)
        self.assertIn('--pick', out)

    def test_recording_uses_the_area_then_restores_the_desktop(self):
        capture.backup_wallpaper(self.lab, store=self.store)
        self.store.write_bytes(b'guide')
        (self.lab / capture.REGION_FILE).write_text(json.dumps({'screen': 1, 'crop': [200, 370, 1000, 700]}))
        seen = []

        def run(cmd, **kw):
            seen.append(cmd)
            if cmd[0] == 'ffmpeg' and '-i' in cmd:
                Path(cmd[-1]).write_bytes(b'mov')
            return subprocess.CompletedProcess(cmd, 0, '', '')
        with mock.patch.object(capture.subprocess, 'run', side_effect=run), \
                mock.patch.object(capture, 'all_black', return_value=False):
            code, out = self.main('--seconds', '5', 'desktop')
        self.assertEqual(code, 0, out)
        rec = next(c for c in seen if c[0] == 'ffmpeg')
        self.assertIn('4:none', rec)  # Capture screen 1
        self.assertIn('crop=1000:700:200:370', rec[rec.index('-vf') + 1])
        self.assertEqual(self.store.read_bytes(), b'original')
        self.assertFalse((self.lab / capture.REGION_FILE).exists())

    def test_a_failed_recording_still_restores_the_desktop(self):
        capture.backup_wallpaper(self.lab, store=self.store)
        self.store.write_bytes(b'guide')
        (self.lab / capture.REGION_FILE).write_text(json.dumps({'screen': 0, 'crop': [0, 0, 100, 100]}))
        with mock.patch.object(capture.subprocess, 'run',
                               side_effect=subprocess.TimeoutExpired('ffmpeg', 35)):
            code, out = self.main('--seconds', '5', 'desktop')
        self.assertEqual(code, 1)
        self.assertEqual(self.store.read_bytes(), b'original')

    def test_restore_desktop(self):
        capture.backup_wallpaper(self.lab, store=self.store)
        self.store.write_bytes(b'guide')
        with mock.patch.object(capture.subprocess, 'run'):
            code, out = self.main('--restore-desktop')
        self.assertEqual(code, 0)
        self.assertEqual(self.store.read_bytes(), b'original')


class DeviceMatchTest(unittest.TestCase):
    DEVICES = [(2, 'Capture screen 0'), (3, 'Capture screen 1')]

    def test_same_order_is_kept(self):
        sizes = {2: (3600, 2338), 3: (2560, 1440)}
        self.assertEqual(capture.device_for(1, (2560, 1440), self.DEVICES, sizes.get), (3, 'Capture screen 1'))

    def test_a_different_order_is_found_by_size(self):
        sizes = {2: (2560, 1440), 3: (3600, 2338)}   # FFmpeg numbers the monitor first
        self.assertEqual(capture.device_for(1, (2560, 1440), self.DEVICES, sizes.get), (2, 'Capture screen 0'))

    def test_no_screen_of_that_size_is_refused(self):
        sizes = {2: (1920, 1080), 3: (1280, 800)}
        self.assertIsNone(capture.device_for(0, (3600, 2338), self.DEVICES, sizes.get))

    def test_an_unreadable_screen_falls_back_to_the_same_number(self):
        # no frame at all (no permission yet): keep the number; the preview is the check
        self.assertEqual(capture.device_for(1, (2560, 1440), self.DEVICES, lambda d: None), (3, 'Capture screen 1'))
