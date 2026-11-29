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
