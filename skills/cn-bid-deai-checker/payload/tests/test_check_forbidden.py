# -*- coding: utf-8 -*-
"""check_forbidden.py 单元测试 — 禁用表达检测（P0/P1 词表 + 自问自答 + 礼貌AI腔）"""
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import check_forbidden  # noqa: E402

RULES = check_forbidden.load_rules()


def write_tmp(content: str) -> str:
    f = tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8", delete=False)
    f.write(content)
    f.close()
    return f.name


class TestCheckForbidden(unittest.TestCase):
    def tearDown(self):
        if hasattr(self, "_path") and Path(self._path).exists():
            Path(self._path).unlink()

    def test_meta_narrative_fail(self):
        self._path = write_tmp("本章旨在阐述系统架构设计。")
        r = check_forbidden.check_file(self._path, RULES)
        self.assertEqual(r["status"], "FAIL")
        self.assertTrue(any("元叙述" in f for f in r["failures"]))

    def test_ai_connector_fail(self):
        self._path = write_tmp("值得注意的是，该方案可行。")
        r = check_forbidden.check_file(self._path, RULES)
        self.assertTrue(any("AI连接词" in f for f in r["failures"]))

    def test_self_qa_fail(self):
        self._path = write_tmp("如何保证系统高可用？通过双活架构实现。")
        r = check_forbidden.check_file(self._path, RULES)
        self.assertEqual(r["status"], "FAIL")
        self.assertTrue(any("自问自答" in f for f in r["failures"]))

    def test_polite_ai_fail(self):
        self._path = write_tmp("竭诚为您服务，感谢您的信任与支持。")
        r = check_forbidden.check_file(self._path, RULES)
        self.assertTrue(any("礼貌性AI腔" in f for f in r["failures"]))

    def test_clean_text_pass(self):
        self._path = write_tmp("系统部署后，运维人员每日巡检并记录日志。")
        r = check_forbidden.check_file(self._path, RULES)
        self.assertEqual(r["status"], "PASS")
        self.assertEqual(r["failures"], [])

    def test_result_structure(self):
        self._path = write_tmp("正常文本内容。")
        r = check_forbidden.check_file(self._path, RULES)
        for k in ["file", "char_count", "failures", "warnings", "density_per_1k", "status"]:
            self.assertIn(k, r)


class TestChatAndPlaceholderDetections(unittest.TestCase):
    """v1.2.3 新增：聊天表情/颜文字残留 + 编辑占位符残留 → FAIL（P0）。"""

    def tearDown(self):
        if hasattr(self, "_path") and Path(self._path).exists():
            Path(self._path).unlink()

    def test_chat_symbol_fail(self):
        self._path = write_tmp("欢迎来电咨询 ^_^ 感谢您的来电XD")
        r = check_forbidden.check_file(self._path, RULES)
        self.assertEqual(r["status"], "FAIL")
        self.assertTrue(any("聊天表情残留" in f for f in r["failures"]))

    def test_emoji_fail(self):
        self._path = write_tmp("平台运行稳定高效，效果显著\U0001F680。")
        r = check_forbidden.check_file(self._path, RULES)
        self.assertEqual(r["status"], "FAIL")
        self.assertTrue(any("emoji" in f for f in r["failures"]))

    def test_placeholder_fail(self):
        self._path = write_tmp("本方案【待补充】细节，此处插入图表，详见TODO。")
        r = check_forbidden.check_file(self._path, RULES)
        self.assertEqual(r["status"], "FAIL")
        self.assertTrue(any("占位符残留" in f for f in r["failures"]))

    def test_clean_pass_no_new_hits(self):
        self._path = write_tmp("系统部署后，运维人员每日巡检并记录日志。")
        r = check_forbidden.check_file(self._path, RULES)
        self.assertEqual(r["status"], "PASS")
        self.assertEqual(r["failures"], [])


if __name__ == "__main__":
    unittest.main()
