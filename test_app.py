from pathlib import Path
import csv
import tempfile
import threading
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageSequence

from classifier import decide
from images import prepare_image, sample_frames
from pipeline import run, scan
from settings import DEFAULT_MIN_GAP, DEFAULT_THRESHOLD, FOLDERS


class Tests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.source = Path(folder.name) / "我的表情"
        self.source.mkdir()
        self.stage = Path(folder.name) / "临时"
        self.stage.mkdir()

    def test_low_confidence(self):
        pred = decide(np.array([.68, .1, .1, .06, .01, .03]), .65, 80)
        self.assertEqual(pred.label, "normal")
        self.assertEqual(pred.candidate, "angry")
        self.assertEqual(decide(np.array([.51, .48, 0, 0, 0, 0]), .75, 50).label, "normal")
        self.assertEqual(decide(np.array([0, .88, 0, 0, .1, 0]), .1, 80).label, "normal")
        self.assertEqual(decide(np.array([0, .88, 0, 0, .1, 0]), .7, 80).label, "confused")

    def test_relaxed_limits(self):
        scores = np.array([.25, .30, .05, .1, .02, .04])
        self.assertEqual((DEFAULT_THRESHOLD, DEFAULT_MIN_GAP), (30, 5))
        self.assertEqual(decide(scores, .75, DEFAULT_THRESHOLD).label, "confused")
        self.assertEqual(decide(scores, .75, 31).label, "normal")
        self.assertEqual(decide(scores, .75, 30, 15).label, "normal")
        close = np.array([.19, .20, .17, .15, .06, .03])
        self.assertEqual(decide(close, .75, 20).label, "normal")
        self.assertEqual(decide(close, .75, 20, 0).label, "confused")
        self.assertEqual(decide(close, .4, 0, 0).label, "normal")
        close[0] = close[1]
        self.assertEqual(decide(close, .75, 0, 0).label, "normal")

    def test_cpu_retry(self):
        from encoder import Encoder
        from unittest.mock import Mock
        obj = Encoder.__new__(Encoder)
        obj.auto, obj.device, obj.model = True, "cuda", Mock()
        obj.torch = Mock()
        obj._load = Mock()
        obj._encode = Mock(side_effect=[RuntimeError("CUDA out of memory"), "cpu result"])
        self.assertEqual(obj.encode([]), "cpu result")
        obj._load.assert_called_once_with("cpu")

    def test_size_and_format(self):
        path = self.source / "透明.jpg"
        Image.new("RGBA", (1200, 600), (2, 4, 6, 123)).save(path, "PNG")
        copy, w, h = prepare_image(path, self.stage, 1)
        self.assertEqual((w, h, copy.suffix), (512, 256, ".png"))
        with Image.open(copy) as image:
            self.assertEqual(image.getpixel((10, 10))[3], 123)
        small = self.source / "小.png"
        Image.new("RGB", (91, 88)).save(small)
        copy, w, h = prepare_image(small, self.stage, 2)
        self.assertEqual((w, h), (91, 88))
        self.assertEqual(small.read_bytes(), copy.read_bytes())

    def test_animation(self):
        for suffix in ("gif", "png", "webp"):
            with self.subTest(suffix=suffix):
                file = self.source / ("动图." + suffix)
                frames = [Image.new("RGBA", (640, 960), c) for c in ("red", "blue", "green")]
                frames[0].save(file, save_all=True, append_images=frames[1:],
                               duration=[110, 90, 130], loop=3)
                dest, w, h = prepare_image(file, self.stage, 1)
                self.assertEqual((w, h), (341, 512))
                with Image.open(dest) as result:
                    self.assertEqual(result.n_frames, 3)
                    self.assertEqual(result.info["loop"], 3)
                    times = []
                    for frame in ImageSequence.Iterator(result):
                        frame.load()
                        times.append(frame.info["duration"])
                    self.assertEqual(times, [110, 90, 130])
                self.assertEqual(sample_frames(dest).shape, (3, 224, 224, 3))

    @patch("encoder.Encoder")
    @patch("classifier.Classifier.load")
    def test_batch(self, load, encoder):
        load.return_value.predict.return_value = [
            decide(np.array([.89, 0, 0, 0, .1, 0]), .85, 85) for _ in range(2)]
        child = self.source / "子目录"
        child.mkdir()
        for directory in (self.source, child):
            Image.new("RGB", (700, 350)).save(directory / "同名.jpg")
        (self.source / "损坏.png").write_bytes(b"bad")
        (child / "cutter.py").write_text("ignored")
        self.assertEqual(len(scan(self.source, False, threading.Event())), 2)
        output = run(self.source)
        self.assertTrue(all((output / name).is_dir() for name in FOLDERS))
        self.assertEqual(len(list((output / "angry").glob("*.jpg"))), 2)
        self.assertEqual(len(scan(self.source, True, threading.Event())), 3)
        self.assertFalse(list(output.glob(".stage*")))
        with Image.open(child / "同名.jpg") as im:
            self.assertEqual(im.size, (700, 350))
        with (output / "分类明细.csv").open(encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["阈值"], "30%")
        self.assertEqual(rows[0]["最小分差（百分点）"], "5")
        self.assertEqual(sum(r["分类"] == "error" for r in rows), 1)
        cancel = threading.Event()

        def stop_after_one(kind, *values):
            if kind == "status" and values[1] == 1:
                cancel.set()

        stopped = run(self.source, stop=cancel, notify=stop_after_one)
        self.assertNotEqual(stopped, output)
        self.assertFalse(list(stopped.glob(".stage*")))


if __name__ == "__main__":
    unittest.main()
