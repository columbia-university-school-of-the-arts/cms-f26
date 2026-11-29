"""Run: python3 -m unittest plugins/cms-lab/tests/test_documentary_capture.py"""
import contextlib
import io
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
