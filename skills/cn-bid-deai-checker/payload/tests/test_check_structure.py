# -*- coding: utf-8 -*-
"""check_structure.py 单元测试 — 模板层/宣讲层结构检测（v8.2.1 文学化表达 + 段尾雷同）"""
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import check_structure  # noqa: E402

RULES = check_structure.load_rules()


def write_tmp(content: str) -> str:
    f = tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8", delete=False)
    f.write(content)
    f.close()
    return f.name


class TestSplitParagraphs(unittest.TestCase):
    def test_split(self):
        text = "第一段\n\n第二段\n\n第三段"
        self.assertEqual(len(check_structure.split_paragraphs(text)), 3)

    def test_ignore_empty_blocks(self):
        text = "\n\n第一段\n\n\n\n第二段\n\n"
        self.assertEqual(check_structure.split_paragraphs(text), ["第一段", "第二段"])


class TestCheckStructure(unittest.TestCase):
    def tearDown(self):
        if hasattr(self, "_path") and Path(self._path).exists():
            Path(self._path).unlink()

    def test_clean_text_pass(self):
        self._path = write_tmp("系统部署后，运维人员每日巡检记录日志，异常时提交报告，最终完成验收。")
        r = check_structure.check_file(self._path, RULES)
        self.assertEqual(r["status"], "PASS")

    def test_literary_expression_warning(self):
        """v8.2.1 补齐：宣讲层文学化表达命中 → WARNING 且提示需人工确认。"""
        self._path = write_tmp("破解这一困境的路径是重构现有架构，实现范式转型。")
        r = check_structure.check_file(self._path, RULES)
        self.assertEqual(r["status"], "WARNING")
        self.assertTrue(any("文学化表达" in w for w in r["warnings"]))

    def test_literary_description_key_not_scanned(self):
        """防回归：literary_expressions 的 description 键不得被当作词表逐字扫描。"""
        # 单独一个"宣"字 + 一个"讲"字不应触发文学化表达（description 键拆字误报）
        self._path = write_tmp("宣讲内容用于测试。" + ("宣" * 50) + ("讲" * 50))
        r = check_structure.check_file(self._path, RULES)
        self.assertFalse(any("文学化表达" in w for w in r["warnings"]))

    def test_ending_repetition_warning(self):
        """v8.2.1 补齐：连续 2 段同一结尾骨架 → WARNING。"""
        text = "\n\n".join([
            "平台对外提供统一的接口能力",
            "平台对外提供统一的数据能力",
            "随后完成部署与验收流程",
        ])
        self._path = write_tmp(text)
        r = check_structure.check_file(self._path, RULES)
        self.assertTrue(any("段尾雷同" in w for w in r["warnings"]))

    def test_tag_style_warning(self):
        self._path = write_tmp("本模块的定位是数据汇聚，能力包括实时采集。")
        r = check_structure.check_file(self._path, RULES)
        self.assertTrue(any("标签化拆解" in w for w in r["warnings"]))

    def test_weak_paragraph_warning(self):
        long_text = "这段内容没有任何动作词和对象词的组合" + "但是很长" * 30
        self._path = write_tmp(long_text)
        r = check_structure.check_file(self._path, RULES)
        self.assertTrue(any("弱机制段落" in w for w in r["warnings"]))


class TestParallelAndXrefDetections(unittest.TestCase):
    """v1.2.3 新增：机械排比三连 + 交叉引用断链。"""

    def tearDown(self):
        if hasattr(self, "_path") and Path(self._path).exists():
            Path(self._path).unlink()

    def test_parallel_triad_warning(self):
        text = ("平台具备可视化、智能化、一体化的管理能力，"
                "追求数字化、网络化、智能化的演进方向，"
                "强调体系化、标准化、精细化的建设路径。")
        self._path = write_tmp(text)
        r = check_structure.check_file(self._path, RULES)
        self.assertEqual(r["status"], "WARNING")
        self.assertTrue(any("机械排比三连" in w for w in r["warnings"]))

    def test_single_triad_no_warning(self):
        # 仅 1 处三连（阈值 2）→ 不提示机械排比
        text = "平台提供高可用、可扩展、易维护的架构能力，采用微服务与容器化部署。"
        self._path = write_tmp(text)
        r = check_structure.check_file(self._path, RULES)
        self.assertFalse(any("机械排比三连" in w for w in r["warnings"]))

    def test_xref_broken_warning(self):
        text = "\n".join([
            "1 总体架构",
            "1.1 设计思路",
            "本方案的设计思路见1.2节说明。",
            "图1-1：系统总体架构图",
            "本架构如图1-1所示。",
            "表1-1：模块清单",
            "功能模块清单见表1-2。",
            "详细设计见第9章。",
        ])
        self._path = write_tmp(text)
        r = check_structure.check_file(self._path, RULES)
        xrefs = [w for w in r["warnings"] if "交叉引用断链" in w]
        self.assertGreaterEqual(len(xrefs), 2)
        self.assertTrue(any("1.2节" in w for w in xrefs))
        self.assertTrue(any("表1-2" in w for w in xrefs))

    def test_xref_ok_no_warning(self):
        text = "\n".join([
            "1 总体架构",
            "1.1 设计思路",
            "本方案的设计思路见1.1节说明。",
            "图1-1：系统总体架构图",
            "本架构如图1-1所示。",
            "表1-1：模块清单",
            "功能模块清单见表1-1。",
            "第1章的总体思路参见1.1节。",
        ])
        self._path = write_tmp(text)
        r = check_structure.check_file(self._path, RULES)
        self.assertFalse(any("交叉引用断链" in w for w in r["warnings"]))

    def test_no_numbering_no_xref(self):
        text = "本方案从需求出发进行设计，具体实现思路见后文描述。" * 4
        self._path = write_tmp(text)
        r = check_structure.check_file(self._path, RULES)
        self.assertFalse(any("交叉引用断链" in w for w in r["warnings"]))


if __name__ == "__main__":
    unittest.main()
