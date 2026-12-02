# -*- coding: utf-8 -*-
"""check_cross_chapter.py 单元测试 — 跨章重复句检测"""
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import check_cross_chapter  # noqa: E402

DUP_SENTENCE = "这是两章之间完全相同的重复长句内容"


def write_tmp(content: str) -> str:
    f = tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8", delete=False)
    f.write(content)
    f.close()
    return f.name


class TestExtractSentences(unittest.TestCase):
    def test_split_and_dedup(self):
        text = f"{DUP_SENTENCE}。第二句！第三句？\n第四句\n{DUP_SENTENCE}。"
        s = check_cross_chapter.extract_sentences(text, min_len=3)
        self.assertIn(DUP_SENTENCE, s)
        self.assertIn("第二句", s)
        self.assertIn("第三句", s)
        self.assertIn("第四句", s)
        # 集合天然去重：重复句只保留一份
        self.assertEqual(len([x for x in s if x == DUP_SENTENCE]), 1)

    def test_min_len_filter(self):
        s = check_cross_chapter.extract_sentences("短句。", min_len=10)
        self.assertEqual(s, set())


class TestCheckFiles(unittest.TestCase):
    def tearDown(self):
        for attr in ("_p1", "_p2"):
            p = getattr(self, attr, None)
            if p and Path(p).exists():
                Path(p).unlink()

    def test_duplicate_detected(self):
        self._p1 = write_tmp(f"{DUP_SENTENCE}。第一处上下文。")
        self._p2 = write_tmp(f"{DUP_SENTENCE}。第二处上下文。")
        r = check_cross_chapter.check_files([self._p1, self._p2])
        self.assertEqual(r["status"], "WARNING")
        self.assertEqual(len(r["duplicates"]), 1)

    def test_no_duplicate(self):
        self._p1 = write_tmp("第一章的独特内容表述一。")
        self._p2 = write_tmp("第二章的独特内容表述二。")
        r = check_cross_chapter.check_files([self._p1, self._p2])
        self.assertEqual(r["status"], "PASS")
        self.assertEqual(r["duplicates"], [])


if __name__ == "__main__":
    unittest.main()
