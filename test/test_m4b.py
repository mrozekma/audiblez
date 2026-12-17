import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from audiblez.core import create_index_file, create_m4b


class M4bTest(unittest.TestCase):
    def build(self, folder, name='book', cover=True):
        """Build an m4b from two one-second chapters and return what ffprobe says about it"""
        folder = Path(folder)
        wavs = [folder / f'{name}_chapter_{i}.wav' for i in (1, 2)]
        for wav in wavs:
            self.ffmpeg('-f', 'lavfi', '-i', 'sine=duration=1:sample_rate=24000', '-c:a', 'pcm_s16le', wav)
        cover_image = b''
        if cover:
            self.ffmpeg('-f', 'lavfi', '-i', 'color=size=64x64', '-frames:v', '1', folder / 'in.jpg')
            cover_image = (folder / 'in.jpg').read_bytes()
        create_index_file('A Title', 'An Author', wavs, folder)
        create_m4b(wavs, f'{name}.epub', cover_image, folder)
        self.assertEqual(list(folder.glob('*_wav_list.txt')), [])
        out = subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_chapters', '-show_format', '-of', 'json',
                              folder / f'{name}.m4b'], capture_output=True, check=True).stdout
        return json.loads(out)

    def ffmpeg(self, *args):
        subprocess.run(['ffmpeg', '-v', 'error', '-y', *args], check=True)

    def check(self, info, cover=True):
        audio = [s for s in info['streams'] if s['codec_type'] == 'audio']
        self.assertEqual([s['codec_name'] for s in audio], ['aac'])
        self.assertAlmostEqual(float(audio[0]['duration']), 2, delta=0.1)
        video = [s for s in info['streams'] if s['codec_type'] == 'video']
        self.assertEqual([s['disposition']['attached_pic'] for s in video], [1] if cover else [])
        self.assertEqual(len(info['chapters']), 2)
        self.assertEqual(info['format']['tags']['title'], 'A Title')
        self.assertEqual(info['format']['tags']['artist'], 'An Author')

    def test_with_cover(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.check(self.build(tmp))

    def test_without_cover(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.check(self.build(tmp, cover=False), cover=False)

    def test_apostrophe_and_spaces_in_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.check(self.build(tmp, name="Ender's Game, it's 'quoted'"))

    def test_relative_output_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.addCleanup(os.chdir, os.getcwd())
            os.chdir(tmp)
            os.mkdir('out')
            self.check(self.build('out'))


if __name__ == '__main__':
    unittest.main()
