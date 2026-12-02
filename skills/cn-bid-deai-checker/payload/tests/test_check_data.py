# -*- coding: utf-8 -*-
"""check_data.py 单元测试 — 数据层检测（v8.2.1 人员配置/工作量启发式）"""
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import check_data  # noqa: E402

RULES = check_data.load_rules()


def write_tmp(content: str) -> str:
    f = tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8", delete=False)
    f.write(content)
    f.close()
    return f.name


class TestCheckData(unittest.TestCase):
    def tearDown(self):
        if hasattr(self, "_path") and Path(self._path).exists():
            Path(self._path).unlink()

    def test_clean_text_pass(self):
        self._path = write_tmp("系统部署后，运维人员每日巡检并记录日志。")
        r = check_data.check_file(self._path, RULES)
        self.assertEqual(r["status"], "PASS")

    def test_self_qa_fail(self):
        self._path = write_tmp("如何保证系统高可用？通过双活架构实现。")
        r = check_data.check_file(self._path, RULES)
        self.assertEqual(r["status"], "FAIL")
        self.assertTrue(any("自问自答" in f for f in r["fails"]))

    def test_polite_ai_fail(self):
        self._path = write_tmp("竭诚为您服务。")
        r = check_data.check_file(self._path, RULES)
        self.assertEqual(r["status"], "FAIL")

    def test_unsourced_numbers_warning(self):
        self._path = write_tmp("系统支撑5000并发用户，可用性达99.9%。")
        r = check_data.check_file(self._path, RULES)
        self.assertTrue(any("无来源数字" in w for w in r["warnings"]))

    def test_perfect_integer_warning(self):
        """≥5 个数字且 0 结尾占比 > 60% → 完美整数倾向。"""
        self._path = write_tmp("规模为100台200套300件400个500条。")
        r = check_data.check_file(self._path, RULES)
        self.assertTrue(any("完美整数" in w for w in r["warnings"]))

    def test_cert_without_proof_warning(self):
        self._path = write_tmp("我公司拥有CMMI认证和ISO认证。")
        r = check_data.check_file(self._path, RULES)
        self.assertTrue(any("资质无证明" in w for w in r["warnings"]))

    def test_cert_with_proof_no_warning(self):
        self._path = write_tmp("我公司拥有CMMI认证，证明材料见附件三。")
        r = check_data.check_file(self._path, RULES)
        self.assertFalse(any("资质无证明" in w for w in r["warnings"]))

    def test_workload_mismatch_warning(self):
        """v8.2 新增：3个月投入1200人天 → 400人天/月 > 200 → WARNING。"""
        self._path = write_tmp("本项目工期3个月，总投入1200人天。")
        r = check_data.check_file(self._path, RULES)
        self.assertTrue(any("工作量" in w for w in r["warnings"]))

    def test_staffing_mismatch_warning(self):
        """v8.2.1 新增：3个模块投入专家团队30人 → 10人/模块 > 8 → WARNING。"""
        self._path = write_tmp("本项目共3个模块，投入专家团队30人。")
        r = check_data.check_file(self._path, RULES)
        self.assertTrue(any("人员配置" in w for w in r["warnings"]))

    def test_reasonable_staffing_pass(self):
        self._path = write_tmp("本项目共20个模块，投入专家团队10人。")
        r = check_data.check_file(self._path, RULES)
        self.assertFalse(any("人员配置" in w for w in r["warnings"]))

    def test_mou_case_warning(self):
        self._path = write_tmp("项目曾在某大型企业落地应用。")
        r = check_data.check_file(self._path, RULES)
        self.assertTrue(any("编造案例" in w for w in r["warnings"]))


if __name__ == "__main__":
    unittest.main()
