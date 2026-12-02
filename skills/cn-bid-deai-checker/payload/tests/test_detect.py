# -*- coding: utf-8 -*-
"""detect.py 单元测试 — 词汇层+内容层检测引擎（v8.2.1 修正 superlative_claims 消费）"""
import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import detect  # noqa: E402

PATTERNS = detect.load_patterns()


class TestFindMatches(unittest.TestCase):
    def test_count_and_sort(self):
        text = "此外，此外，综上所述"
        m = detect.find_matches(text, ["此外", "综上所述"])
        self.assertEqual(m, [("此外", 2), ("综上所述", 1)])

    def test_case_insensitive(self):
        m = detect.find_matches("ABC abc", ["abc"])
        self.assertEqual(m, [("abc", 2)])

    def test_empty_patterns(self):
        self.assertEqual(detect.find_matches("任何文本", []), [])


class TestIsWhitelisted(unittest.TestCase):
    def test_category_whitelist(self):
        text = "高可用性保障"
        w = detect.is_whitelisted(text, PATTERNS)
        self.assertIsInstance(w, set)


class TestDetectCategories(unittest.TestCase):
    def test_significance_inflation(self):
        r = detect.detect("本方案具有重要意义。", PATTERNS, "technical")
        self.assertEqual(r.significance_inflation, [("具有重要意义", 1)])

    def test_promotional_language(self):
        r = detect.detect("采用业界领先的微服务架构。", PATTERNS, "technical")
        self.assertIn(("业界领先", 1), r.promotional_language)

    def test_superlative_claims_consumed(self):
        """v8.2.1 修复：superlative_claims 词库必须被引擎消费并计入报告。"""
        r = detect.detect("本系统采用最先进的技术架构。", PATTERNS, "technical")
        self.assertIn(("最先进", 1), r.superlative_claims)
        self.assertIn("superlative_claims", r.section_breakdown)
        self.assertGreaterEqual(r.section_breakdown["superlative_claims"]["count"], 1)

    def test_filler_phrases(self):
        r = detect.detect("值得注意的是，此处有填充。", PATTERNS)
        self.assertEqual(r.filler_phrases, [("值得注意的是", 1)])

    def test_ai_vocabulary(self):
        r = detect.detect("此外，还需要补充。综上所述，完毕。", PATTERNS)
        # find_matches 按 count 降序稳定排序，同频次保持词表顺序（"此外"在"综上所述"前）
        self.assertEqual(r.ai_vocabulary, [("此外", 1), ("综上所述", 1)])

    def test_generic_conclusions(self):
        r = detect.detect("本方案未来可期。", PATTERNS)
        self.assertEqual(r.generic_conclusions, [("未来可期", 1)])

    def test_clean_text_low_score(self):
        r = detect.detect("系统部署完成后，运维人员每日巡检，记录日志并提交报告。", PATTERNS, "technical")
        self.assertLess(r.ai_score, 20)
        self.assertNotEqual(r.ai_probability, "极高")

    def test_citation_bugs_forces_high(self):
        """P0 致命项 → ai_probability 直接置 极高。"""
        r = detect.detect("引用[oai_citation:1]来源。", PATTERNS)
        self.assertEqual(r.ai_probability, "极高")
        self.assertEqual(r.ai_score, 100)

    def test_dead_categories_removed(self):
        """v8.2.1 修复：copula_avoidance / hedging_phrases 死类别不得出现在 breakdown。"""
        r = detect.detect("正常文本内容，用于测试。", PATTERNS)
        self.assertNotIn("copula_avoidance", r.section_breakdown)
        self.assertNotIn("hedging_phrases", r.section_breakdown)

    def test_breakdown_has_all_categories(self):
        r = detect.detect("正常文本。", PATTERNS)
        cats = r.section_breakdown.keys()
        for c in ["citation_bugs", "chatbot_artifacts", "knowledge_cutoff",
                  "significance_inflation", "promotional_language",
                  "superlative_claims", "ai_vocabulary", "filler_phrases",
                  "rule_of_three", "negative_parallelisms", "vague_attributions",
                  "challenges_formula", "bid_specific_jargon", "generic_conclusions"]:
            self.assertIn(c, cats, f"breakdown 缺少 {c}")

    def test_weight_applied(self):
        """superlative_claims 权重=3：命中词（含子串重叠如'最优秀'含'最优'）累计计数×3。"""
        r = detect.detect("最先进！最优秀！", PATTERNS)
        cnt = r.section_breakdown["superlative_claims"]["count"]
        self.assertGreaterEqual(cnt, 2)  # 至少命中"最先进"+"最优秀"
        self.assertGreaterEqual(r.total_issues, cnt * 3)


class TestDisplayNames(unittest.TestCase):
    def test_category_names(self):
        self.assertEqual(detect.get_category_display_name("superlative_claims"), "绝对化表述")
        self.assertEqual(detect.get_category_display_name("promotional_language"), "宣传性语言")
        self.assertEqual(detect.get_category_display_name("unknown_cat"), "unknown_cat")

    def test_doc_type_names(self):
        self.assertEqual(detect.get_doc_type_display_name("technical"), "技术方案")
        self.assertEqual(detect.get_doc_type_display_name("general"), "通用文档")


class TestSeverity(unittest.TestCase):
    def test_severity_boundaries(self):
        # technical 阈值 20：score=40 → 高；score=20 → 中；score=5 → 低
        self.assertEqual(detect.get_severity_label(80, "technical", PATTERNS)[0], "🔴 严重")
        self.assertEqual(detect.get_severity_label(40, "technical", PATTERNS)[0], "🟠 高风险")
        self.assertEqual(detect.get_severity_label(20, "technical", PATTERNS)[0], "🟡 中等")
        self.assertEqual(detect.get_severity_label(5, "technical", PATTERNS)[0], "🟢 低风险")


if __name__ == "__main__":
    unittest.main()
