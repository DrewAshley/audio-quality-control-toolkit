import json
import tempfile
import unittest
from pathlib import Path
from audio_qc import measure, evaluate, scan, main, parse_loudnorm, run

class AudioQC(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.profile = json.loads(Path(__file__).with_name("spoken_word.json").read_text())
    def tearDown(self):
        self.tmp.cleanup()
    def fixture(self, name, source, rate=48000, effect=None):
        path = self.root / name
        args = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", source, "-ar", str(rate)]
        if effect:
            args += ["-af", effect]
        run(*args, "-t", "3", str(path))
        return path
    def test_real_ffmpeg_pass(self):
        path = self.fixture("valid.wav", "sine=frequency=1000", effect="volume=6dB")
        m = measure(path)
        self.assertEqual(m["sample_rate_hz"], 48000)
        self.assertAlmostEqual(m["sample_peak_dbfs"], -12.1, places=0)
        self.assertEqual(evaluate(m, self.profile), [])
    def test_silence_fails(self):
        path = self.fixture("silent.wav", "anullsrc=r=48000:cl=mono")
        self.assertEqual(scan([path], self.profile)[0]["status"], "FAIL")
    def test_wrong_rate(self):
        path = self.fixture("wrong.wav", "sine=frequency=1000", rate=22050)
        self.assertTrue(any("sample_rate" in s for s in evaluate(measure(path), self.profile)))
    def test_bad_file(self):
        path = self.root / "broken.wav"
        path.write_text("not audio")
        self.assertEqual(scan([path], self.profile)[0]["status"], "ERROR")
    def test_report_and_exit(self):
        self.fixture("valid.wav", "sine=frequency=1000", effect="volume=6dB")
        report = self.root / "report.json"
        self.assertEqual(main([str(self.root), "--output", str(report)]), 0)
        self.assertEqual(json.loads(report.read_text())["results"][0]["status"], "PASS")
    def test_parse(self):
        self.assertEqual(parse_loudnorm('log\n{"input_i":"-20.0"}')["input_i"], "-20.0")
        with self.assertRaises(ValueError):
            parse_loudnorm("bad log")
if __name__ == "__main__":
    unittest.main()
