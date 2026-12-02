# -*- coding: utf-8 -*-
"""check_consistency.py 单元测试 — 一致层检测（v8.2.1 承诺越界/分包提示）"""
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import check_consistency  # noqa: E402

RULES = check_consistency.load_rules()

# 含约束/风险/引用词的"干净"文本（规避人类特征缺失噪音）
CLEAN = "如遇系统异常，存在风险隐患，详见附件说明，必要时启动应急预案。"


def write_tmp(content: str) -> str:
    f = tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8", delete=False)
    f.write(content)
    f.close()
    return f.name


class TestSplit(unittest.TestCase):
    def test_split_sections(self):
        text = "# 第一章\n" + "内容" * 60 + "\n## 1.1 小节\n" + "小节内容" * 30
        secs = check_consistency.split_sections(text)
        self.assertGreaterEqual(len(secs), 1)

    def test_split_paragraphs_skips_tables(self):
        text = "第一段\n\n| 表头 | 值 |\n| --- | --- |\n| a | b |\n\n第二段"
        paras = check_consistency.split_paragraphs(text)
        self.assertEqual(paras, ["第一段", "第二段"])


class TestCheckConsistency(unittest.TestCase):
    def tearDown(self):
        if hasattr(self, "_path") and Path(self._path).exists():
            Path(self._path).unlink()

    def test_clean_text_pass(self):
        self._path = write_tmp(CLEAN)
        r = check_consistency.check_file(self._path, RULES)
        self.assertEqual(r["status"], "PASS")

    def test_commitment_overreach_warning(self):
        """v8.2.1：终身免费/免费质保 → 承诺越界提示。"""
        self._path = write_tmp("我司提供终身免费质保服务。" + CLEAN)
        r = check_consistency.check_file(self._path, RULES)
        self.assertTrue(any("承诺越界" in w for w in r["warnings"]))

    def test_subcontract_warning(self):
        """v8.2.1：分包/联合体表述 → 提示核对招标约束。"""
        self._path = write_tmp("本项目拟采用联合体方式投标。" + CLEAN)
        r = check_consistency.check_file(self._path, RULES)
        self.assertTrue(any("分包" in w for w in r["warnings"]))

    def test_missing_human_features(self):
        """无约束/风险/引用词 → 3 条人类特征缺失。"""
        self._path = write_tmp("系统部署完成，实现全部功能。")
        r = check_consistency.check_file(self._path, RULES)
        self.assertTrue(any("缺约束" in w for w in r["warnings"]))
        self.assertTrue(any("缺风险" in w for w in r["warnings"]))
        self.assertTrue(any("缺引用" in w for w in r["warnings"]))

    def test_over_respond_warning(self):
        text = "满足招标要求" * 15 + CLEAN
        self._path = write_tmp(text)
        r = check_consistency.check_file(self._path, RULES)
        self.assertTrue(any("过度呼应" in w for w in r["warnings"]))


if __name__ == "__main__":
    unittest.main()
