import json
import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from routing_optimizer.reassessment import _historical_review as reassess, _write_historical_review as write_review
from routing_optimizer.resolver import digest

demo = runpy.run_path("scripts/check_lifecycle.py")


class Job(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.a,self.b,self.out = root/"a",root/"b",root/"reports"
        self.out.mkdir()
        self.data = dict(profile=demo["example"](),terms=demo["terms"](),version="v1")
        self.current = demo["policy"](reassess(self.data["profile"],self.data["terms"]),"incumbent")
        self.a.write_text(json.dumps(self.current))
        self.a.chmod(0o444)

    def job(self,path):
        self.b.write_text(json.dumps(self.data))
        return write_review(self.a,self.b,path,active_pin=digest(self.current),request_pin=digest(self.data))

    def test_read_only(self):
        original = self.a.read_bytes()
        with patch("socket.socket.connect",side_effect=AssertionError("activation disabled")):
            self.assertEqual(self.job(self.out/"one"),self.job(self.out/"two"))
        with self.assertRaises(FileExistsError):
            self.job(self.out/"one")
        self.assertEqual(self.a.read_bytes(),original)
        self.data["terms"].pop("hours")
        self.assertIsNone(self.job(self.out/"missing")["proposal"])

    def test_failures(self):
        alias = self.out/"alias"
        alias.symlink_to(self.a)
        for path in (alias,self.a):
            with self.assertRaises(ValueError):
                self.job(path)
        for error in (OSError,KeyboardInterrupt):
            with patch("os.link",side_effect=error),self.assertRaises(error):
                self.job(self.out/"partial")
        self.assertEqual(list(self.out.iterdir()),[alias])
        self.data.update(version="v2")
        with self.assertRaises(ValueError):
            self.job(self.out/"wrong")
