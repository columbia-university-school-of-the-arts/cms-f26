"""Run: python3 -m unittest plugins/cms-lab/tests/test_documentary_render.py"""
from datetime import datetime
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ASSETS = Path(__file__).resolve().parents[1] / 'skills/documentary/assets/lab'
sys.path.insert(0, str(ASSETS))
import render

HAS_FFMPEG = shutil.which('ffmpeg') is not None

SPEC_TABLE = """# My cut

| Clip | In | Out | Narration | Caption | Hide |
|---|---|---|---|---|---|
| title: What a file page keeps | | 0:03 | | | |
| commons-search.webm | 0:02 | 0:14 | narration/01.m4a | The picture is the smallest part of the page. | |
| desktop.mov | 0:05 | 0:20 | | My research, as a platform would read it. | 40,20,600,80 |
"""


def lab_dir():
    tmp = Path(tempfile.mkdtemp())
    for sub in ('clips', 'narration', 'frames', 'out'):
        (tmp / sub).mkdir()
    return tmp


def table(*rows, hide=True):
    head = '| Clip | In | Out | Narration | Caption |' + (' Hide |' if hide else '')
    sep = '|---|---|---|---|---|' + ('---|' if hide else '')
    return '\n'.join([head, sep, *rows]) + '\n'


class ParseTest(unittest.TestCase):
    def test_parse_time(self):
        self.assertEqual(render.parse_time('0:14'), 14.0)
        self.assertEqual(render.parse_time('1:02.5'), 62.5)
        self.assertEqual(render.parse_time('1:00:00'), 3600.0)
        self.assertIsNone(render.parse_time(''))
        with self.assertRaises(ValueError):
            render.parse_time('abc')

    def test_parse_cut_rows(self):
        shots = render.parse_cut(SPEC_TABLE)
        self.assertEqual(len(shots), 3)
        self.assertEqual(shots[0].title, 'What a file page keeps')
        self.assertIsNone(shots[0].clip)
        self.assertEqual(shots[0].t_out, 3.0)
        self.assertEqual(shots[1].clip, 'commons-search.webm')
        self.assertEqual(shots[1].narration, 'narration/01.m4a')
        self.assertEqual(shots[2].hide, [(40, 20, 600, 80)])
        self.assertEqual([s.row for s in shots], [1, 2, 3])
        no_hide = render.parse_cut(table('| a.webm | | | | hi |', hide=False))
        self.assertEqual(no_hide[0].hide, [])
        self.assertEqual(no_hide[0].caption, 'hi')
        two = render.parse_cut(table('| a.webm | | | | | 1,2,3,4; 5,6,7,8 |'))
        self.assertEqual(two[0].hide, [(1, 2, 3, 4), (5, 6, 7, 8)])


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.lab = lab_dir()
        (self.lab / 'clips/a.webm').write_bytes(b'x')

    def check(self, text, size=(1920, 1080)):
        return render.check_cut(render.parse_cut(text), self.lab,
                                probe=lambda p: 10.0, size=lambda p: size)

    def test_check_cut_reports_every_error(self):
        errors = self.check(table(
            '| missing.webm | | | | | |',
            '| a.webm | 0:08 | 0:04 | | | |',
            '| a.webm | 0:00 | 0:12 | | | |',
            '| a.webm | | | narration/none.m4a | | |',
        ))
        self.assertEqual(len(errors), 4, errors)
        for e in errors:
            self.assertTrue(e.startswith('row '), e)
        self.assertTrue(any('10.0' in e and e.startswith('row 3') for e in errors), errors)

    def test_title_needs_length(self):
        errors = self.check(table('| title: Hello | | | | | |'))
        self.assertEqual(len(errors), 1, errors)

    def test_hide_inside_frame(self):
        errors = self.check(table('| a.webm | | | | | 1900,0,100,50 |'))
        self.assertEqual(len(errors), 1, errors)
        self.assertTrue(errors[0].startswith('row 1'), errors)


if __name__ == '__main__':
    unittest.main()
