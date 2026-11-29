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

    def test_unreadable_clip_is_a_row_error_and_later_rows_are_checked(self):
        def probe(path):
            if path.name == 'a.webm':
                raise subprocess.CalledProcessError(1, 'ffprobe')
            return 10.0
        (self.lab / 'clips/b.webm').write_bytes(b'x')
        errors = render.check_cut(render.parse_cut(table(
            '| a.webm | | | | | |',
            '| b.webm | 0:00 | 0:12 | | | |',
        )), self.lab, probe=probe, size=lambda p: (1920, 1080))
        self.assertEqual(len(errors), 2, errors)
        self.assertTrue(errors[0].startswith('row 1') and 'could not be read' in errors[0], errors)
        self.assertTrue(errors[1].startswith('row 2'), errors)

    def test_unreadable_narration_is_a_row_error(self):
        (self.lab / 'narration/01.m4a').write_bytes(b'not audio')
        errors = render.check_cut(render.parse_cut(table('| title: Hi | | 0:02 | 01.m4a | | |')),
                                  self.lab, probe=render.probe_duration, size=lambda p: (1920, 1080))
        self.assertEqual(len(errors), 1, errors)
        self.assertIn('could not be read', errors[0])

    def test_title_needs_length(self):
        errors = self.check(table('| title: Hello | | | | | |'))
        self.assertEqual(len(errors), 1, errors)

    def test_hide_inside_frame(self):
        errors = self.check(table('| a.webm | | | | | 1900,0,100,50 |'))
        self.assertEqual(len(errors), 1, errors)
        self.assertTrue(errors[0].startswith('row 1'), errors)


def shot(**kw):
    base = dict(row=1, clip='a.mp4', title=None, t_in=None, t_out=None,
                narration=None, caption='', hide=[])
    base.update(kw)
    return render.Shot(**base)


def ff(*args):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *args], check=True)


class CommandTest(unittest.TestCase):
    def setUp(self):
        self.lab = lab_dir()
        self.work = Path(tempfile.mkdtemp())

    def test_segment_cmd_reads_caption_from_file(self):
        caption = "Claude's 50% guess: 'wrong'"
        cmd = render.segment_cmd(shot(caption=caption, t_out=4.0), self.lab, self.work, 0, 'font.ttf', None)
        joined = ' '.join(cmd)
        self.assertIn('textfile=', joined)
        self.assertNotIn(caption, joined)
        self.assertEqual((self.work / 'cap-000.txt').read_text(encoding='utf-8'), caption)
        self.assertEqual(cmd[-1], str(self.work / 'seg-000.mp4'))

    def test_segment_cmd_hide_before_scale(self):
        cmd = render.segment_cmd(shot(hide=[(10, 10, 100, 50)], t_out=4.0), self.lab, self.work, 0, 'f.ttf', None)
        graph = cmd[cmd.index('-filter_complex') + 1]
        self.assertIn('flags=neighbor', graph)
        self.assertLess(graph.index('flags=neighbor'), graph.index('scale=1920:1080:force_original_aspect_ratio=decrease'))
        self.assertIn('pad=1920:1080', graph)

    def test_hide_is_a_coarse_mosaic_even_for_one_line_of_text(self):
        # a box drawn tight around one line of text (30 px) must still lose its letters:
        # shrink it to at most 2 rows of blocks, then enlarge with nearest-neighbour
        cmd = render.segment_cmd(shot(hide=[(36, 36, 420, 30)], t_out=2.0), self.lab, self.work, 0, 'f.ttf', None)
        graph = cmd[cmd.index('-filter_complex') + 1]
        self.assertIn('crop=420:30:36:36,scale=28:2:flags=area,scale=420:30:flags=neighbor', graph)

    def test_segment_cmd_holds_for_long_narration(self):
        cmd = render.segment_cmd(shot(t_in=1.0, t_out=5.0), self.lab, self.work, 0, 'f.ttf', 6.5)
        graph = cmd[cmd.index('-filter_complex') + 1]
        self.assertIn('tpad=stop_mode=clone:stop_duration=2.5', graph)

    def test_srt_times(self):
        text = render.srt([(shot(caption='A'), 3.0), (shot(caption=''), 2.0), (shot(caption='B'), 12.0)])
        self.assertIn('1\n00:00:00,000 --> 00:00:03,000\nA\n', text)
        self.assertIn('2\n00:00:05,000 --> 00:00:17,000\nB\n', text)
        self.assertEqual(text.count('-->'), 2)


@unittest.skipUnless(HAS_FFMPEG, 'needs ffmpeg')
class RenderTest(unittest.TestCase):
    def setUp(self):
        self.lab = lab_dir()
        ff('-f', 'lavfi', '-i', 'testsrc=size=1280x720:rate=30:duration=4', '-pix_fmt', 'yuv420p', str(self.lab / 'clips/a.mp4'))
        ff('-f', 'lavfi', '-i', 'testsrc=size=1920x1080:rate=30:duration=3', '-pix_fmt', 'yuv420p', str(self.lab / 'clips/b.mp4'))

    def test_render_end_to_end(self):
        (self.lab / 'cut.md').write_text(table(
            '| title: What a file page keeps | | 0:02 | | | |',
            '| a.mp4 | 0:01 | 0:03 | | | 10,10,200,100 |',
            "| b.mp4 | | | | Claude's 50% guess: 'wrong' | |",
        ))
        out = render.render(self.lab, now=datetime(2026, 12, 2, 19, 30))
        self.assertEqual(out, self.lab / 'out/cut-20261202-193000.mp4')
        self.assertAlmostEqual(render.probe_duration(out), 7.0, delta=0.2)
        self.assertEqual(render.probe_size(out), (1920, 1080))
        share = self.lab / 'out/cut-20261202-193000-share.mp4'
        self.assertEqual(render.probe_size(share), (1280, 720))
        self.assertTrue((self.lab / 'out/cut-20261202-193000.srt').is_file())

    def test_render_refuses_bad_cut(self):
        (self.lab / 'cut.md').write_text(table('| gone.mp4 | | | | | |'))
        with self.assertRaises(SystemExit) as cm:
            render.render(self.lab)
        self.assertIn('row 1', str(cm.exception.code))
        self.assertEqual(list((self.lab / 'out').iterdir()), [])

    def test_probe_duration_without_container_duration(self):
        # a WebM streamed by a browser can carry no duration in its container
        clip = self.lab / 'clips/stream.webm'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=s=320x240:r=30:d=2',
                        '-c:v', 'libvpx', '-f', 'webm', '-live', '1', 'pipe:1'],
                       stdout=clip.open('wb'), check=True)
        self.assertAlmostEqual(render.probe_duration(clip), 2.0, delta=0.2)

    def test_extract_frames_past_the_end_is_an_error(self):
        with self.assertRaises(SystemExit) as cm:
            render.extract_frames(self.lab, 'b.mp4', ['0:09'])
        self.assertIn('3.0', str(cm.exception.code))

    def test_extract_frames_from_a_render(self):
        paths = render.extract_frames(self.lab, 'b.mp4', ['0:01'])
        (self.lab / 'out/cut-x.mp4').write_bytes((self.lab / 'clips/b.mp4').read_bytes())
        again = render.extract_frames(self.lab, 'out/cut-x.mp4', ['0:01'])
        self.assertEqual(again[0].name, 'cut-x-0m01s.png')
        self.assertTrue(again[0].is_file())

    def pixel(self, png, x, y):
        out = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(png), '-vf', f'crop=1:1:{x}:{y}',
                              '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True)
        return tuple(out.stdout[:3])

    def test_frames_show_hide_outlines_the_boxes(self):
        (self.lab / 'cut.md').write_text(table('| b.mp4 | | | | | 100,100,400,200 |'))
        paths = render.extract_frames(self.lab, 'b.mp4', ['0:01'], show_hide=True)
        self.assertEqual(paths[0].name, 'b-0m01s-hide.png')
        r, g, b = self.pixel(paths[0], 101, 200)   # on the box's left edge
        self.assertGreater(r, 200)
        self.assertLess(g, 90)

    def test_contact_sheet_every_second(self):
        sheet, times = render.contact_sheet(self.lab, 'b.mp4', every=1.0)
        self.assertEqual(sheet, self.lab / 'frames/b-sheet.png')
        self.assertEqual(times, [0.0, 1.0, 2.0])
        w, h = render.probe_size(sheet)
        self.assertEqual(w, 4 * 640)
        self.assertGreater(h, 300)

    def test_contact_sheet_within_in_and_out(self):
        sheet, times = render.contact_sheet(self.lab, 'b.mp4', every=0.5, t_in=1.0, t_out=2.0)
        self.assertEqual(times, [1.0, 1.5])

    def test_extract_frames(self):
        paths = render.extract_frames(self.lab, 'b.mp4', ['0:01', '0:02'])
        self.assertEqual([p.name for p in paths], ['b-0m01s.png', 'b-0m02s.png'])
        for p in paths:
            self.assertEqual(render.probe_size(p), (1920, 1080))


if __name__ == '__main__':
    unittest.main()
