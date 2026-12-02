# -*- coding: utf-8 -*-
"""pattern_utils.py 单元测试 — 规则库统一加载工具（v8.2 规则单源化）"""
import json
import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import pattern_utils  # noqa: E402


class TestLoadPatterns(unittest.TestCase):
    def test_load_returns_dict(self):
        p = pattern_utils.load_patterns()
        self.assertIsInstance(p, dict)
        self.assertGreater(len(p), 10)

    def test_contains_all_check_sections(self):
        p = pattern_utils.load_patterns()
        for sec in ["check_forbidden", "check_density", "check_structure",
                    "check_data", "check_consistency", "check_cross_chapter"]:
            self.assertIn(sec, p, f"缺少分区 {sec}")

    def test_severity_weights_has_superlative(self):
        p = pattern_utils.load_patterns()
        self.assertEqual(p.get("severity_weights", {}).get("superlative_claims"), 3)

    def test_json_valid_utf8(self):
        """JSON 必须可被 json.load 解析（防手改引入语法错误）。"""
        with open(SCRIPTS_DIR / "patterns.json", encoding="utf-8") as f:
            json.load(f)  # 不抛异常即通过


class TestSection(unittest.TestCase):
    def test_section_exists(self):
        p = pattern_utils.load_patterns()
        sec = pattern_utils.section(p, "check_structure")
        self.assertIsInstance(sec, dict)
        self.assertIn("literary_expressions", sec)

    def test_section_missing_returns_empty(self):
        self.assertEqual(pattern_utils.section({"a": 1}, "nope"), {})
        self.assertEqual(pattern_utils.section(None, "nope"), {})
        self.assertEqual(pattern_utils.section("notdict", "nope"), {})

    def test_section_non_dict_value_returns_empty(self):
        self.assertEqual(pattern_utils.section({"a": [1, 2]}, "a"), {})


class TestGet(unittest.TestCase):
    def test_get_existing(self):
        p = pattern_utils.load_patterns()
        v = pattern_utils.get(p, "check_structure", "tag_style_labels", None)
        self.assertIsInstance(v, list)
        self.assertIn("定位是", v)

    def test_get_missing_returns_default(self):
        p = pattern_utils.load_patterns()
        self.assertIsNone(pattern_utils.get(p, "check_structure", "no_such_key"))
        self.assertEqual(pattern_utils.get(p, "no_section", "k", "dflt"), "dflt")

    def test_get_existing_value_of_any_type(self):
        """get() 仅做缺失检查、不做类型检查：存在的键返回原值。"""
        p = pattern_utils.load_patterns()
        v = pattern_utils.get(p, "check_structure", "thresholds", None)
        self.assertIsInstance(v, dict)
        self.assertIn("ending_consecutive_min", v)


if __name__ == "__main__":
    unittest.main()
