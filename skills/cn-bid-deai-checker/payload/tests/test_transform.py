# -*- coding: utf-8 -*-
"""transform.py 单元测试 — 自动改写（含 list 词表兼容性，防 .items() 崩溃回归）"""
import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import transform  # noqa: E402

PATTERNS = transform.load_patterns()


class TestReplaceBounded(unittest.TestCase):
    def test_replace_exact(self):
        text, n = transform.replace_bounded("赋能客户", "赋能", "支撑")
        self.assertEqual(text, "支撑客户")
        self.assertEqual(n, 1)

    def test_empty_old_returns_unchanged(self):
        text, n = transform.replace_bounded("文本", "", "x")
        self.assertEqual((text, n), ("文本", 0))


class TestTransformCore(unittest.TestCase):
    def test_remove_citations(self):
        text, changes = transform.remove_citations("引用[oai_citation:1:1](https://example.com/x)来源")
        self.assertEqual(text, "引用来源")
        self.assertTrue(any("oai_citation" in c for c in changes))

    def test_strip_markdown(self):
        text, changes = transform.strip_markdown("**加粗内容**和# 标题")
        self.assertIn("加粗内容", text)
        self.assertNotIn("**", text)
        self.assertTrue(changes)

    def test_fix_quotes(self):
        text, fixed = transform.fix_quotes("\u201c引号\u201d")
        self.assertTrue(fixed)
        self.assertNotIn("\u201c", text)

    def test_reduce_em_dashes(self):
        text, n = transform.reduce_em_dashes("a — b — c — d")
        self.assertEqual(n, 3)
        self.assertNotIn("—", text)

    def test_clean_text(self):
        result = transform.clean_text("  多   个空格\n\n\n\n多空行  ")
        self.assertNotIn("   ", result)
        self.assertNotIn("\n\n\n", result)


class TestTransformFull(unittest.TestCase):
    def test_transform_no_crash_with_list_patterns(self):
        """防回归：filler_phrases/bid_specific_jargon.patterns 为 list，
        transform() 不得对 list 调 .items() 崩溃。"""
        text = "值得注意的是，本方案采用业界领先的架构。"
        result, changes = transform.transform(text, PATTERNS)
        self.assertIsInstance(result, str)
        self.assertIsInstance(changes, list)

    def test_transform_removes_filler(self):
        text = "值得注意的是，方案可行。"
        result, _ = transform.transform(text, PATTERNS)
        self.assertNotIn("值得注意的是", result)
        self.assertFalse(result.startswith(("，", "、", "；")), f"句首残留标点: {result!r}")

    def test_transform_replaces_jargon(self):
        text = "平台将为客户赋能。"
        result, changes = transform.transform(text, PATTERNS)
        self.assertNotIn("赋能", result)
        self.assertTrue(any("赋能" in c for c in changes))

    def test_transform_citation_removed(self):
        text = "来源[oai_citation:1:1](https://example.com)。"
        result, changes = transform.transform(text, PATTERNS)
        self.assertNotIn("oai_citation", result)

    def test_transform_aggressive(self):
        text, changes = transform.transform("系统——采用——分布式架构。", PATTERNS, aggressive=True)
        self.assertNotIn("——", text)


if __name__ == "__main__":
    unittest.main()
