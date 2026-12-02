# -*- coding: utf-8 -*-
"""check_density.py 单元测试 — 套话/机制词/将字/名词化/进行/破折号密度"""
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import check_density  # noqa: E402

RULES = check_density.load_rules()


def write_tmp(content: str) -> str:
    f = tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8", delete=False)
    f.write(content)
    f.close()
    return f.name


class TestCheckDensity(unittest.TestCase):
    def tearDown(self):
        if hasattr(self, "_path") and Path(self._path).exists():
            Path(self._path).unlink()

    def test_clean_text_pass(self):
        self._path = write_tmp("系统部署后，运维人员每日巡检并记录日志，异常时提交报告。")
        r = check_density.check_file(self._path, RULES)
        self.assertEqual(r["status"], "PASS")

    def test_jiang_promise_warning(self):
        # 20 个"将建立"在约 200 字里 → 密度远超 2.0/千字
        self._path = write_tmp(("将建立" * 20) + "。")
        r = check_density.check_file(self._path, RULES)
        self.assertEqual(r["status"], "WARNING")
        self.assertTrue(any("'将'字承诺" in w for w in r["warnings"]))

    def test_cliche_density_warning(self):
        text = "高度重视" * 10 + "全面保障" * 10
        self._path = write_tmp(text)
        r = check_density.check_file(self._path, RULES)
        self.assertEqual(r["status"], "WARNING")
        self.assertTrue(any("套话密度" in w for w in r["warnings"]))

    def test_dash_warning(self):
        self._path = write_tmp("——" * 30 + "文本")
        r = check_density.check_file(self._path, RULES)
        self.assertTrue(any("破折号" in w for w in r["warnings"]))

    def test_result_counts(self):
        self._path = write_tmp("正常内容。")
        r = check_density.check_file(self._path, RULES)
        for k in ["file", "char_count", "cliche_count", "jiang_count",
                  "xing_count", "jinxing_count", "dash_count", "warnings", "status"]:
            self.assertIn(k, r)


class TestNewDensityDetections(unittest.TestCase):
    """v1.2.3 新增：四字格堆砌 / 括号夹注密度 / 段首连接词占比 / 空话段。"""

    def tearDown(self):
        if hasattr(self, "_path") and Path(self._path).exists():
            Path(self._path).unlink()

    def test_four_char_idiom_warning(self):
        text = "项目坚持多措并举、精准发力，统筹推进、走深走实、见行见效。" * 5
        self._path = write_tmp(text)
        r = check_density.check_file(self._path, RULES)
        self.assertEqual(r["status"], "WARNING")
        self.assertTrue(any("四字格堆砌" in w for w in r["warnings"]))

    def test_paren_density_warning(self):
        text = ("平台支持多种方式（如API调用、消息推送），并提供扩展接口（供第三方对接）。"
                "该模块（核心组件）负责数据清洗（去重、纠错、补全），支持实时监控（秒级刷新）。") * 3
        self._path = write_tmp(text)
        r = check_density.check_file(self._path, RULES)
        self.assertTrue(any("括号夹注密度" in w for w in r["warnings"]))

    def test_paragraph_connector_warning(self):
        text = "\n\n".join([
            "同时建立台账制度。", "此外完善复核流程。", "另外补充留痕机制。",
            "同时明确验收口径。", "此外安排专题会议。", "因此需要签字确认。",
            "综上形成闭环管理。",
        ])
        self._path = write_tmp(text)
        r = check_density.check_file(self._path, RULES)
        self.assertTrue(any("段首连接词占比" in w for w in r["warnings"]))

    def test_empty_paragraph_warning(self):
        # 段落须 ≥ empty_para_chars(80) 字、无数字/专名/引用 → 3 段全命中
        p = ("项目总体建设方案强调顶层设计与整体推进相结合，注重各环节之间的衔接与配合，"
             "形成统一协调的运行体系，从全局视角保障整体目标的高效落地与稳定达成，"
             "同时兼顾实施过程中的动态调整与持续优化，确保各项工作在既定轨道上有序开展、闭环运转。")
        self.assertGreaterEqual(len(p), 80)
        self._path = write_tmp("\n\n".join([p, p, p]))
        r = check_density.check_file(self._path, RULES)
        self.assertTrue(any("空话段" in w for w in r["warnings"]))

    def test_paragraph_with_numbers_not_empty(self):
        p = ("本项目2026年度预算投入500万元，覆盖8个业务模块、32个标准接口，"
             "计划12个月内完成交付与验收，并预留20%扩展容量以支撑后续演进。")
        self._path = write_tmp("\n\n".join([p, p, p]))
        r = check_density.check_file(self._path, RULES)
        self.assertFalse(any("空话段" in w for w in r["warnings"]))


if __name__ == "__main__":
    unittest.main()
