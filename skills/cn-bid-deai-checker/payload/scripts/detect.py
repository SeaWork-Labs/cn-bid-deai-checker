#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
投标文件AI特征检测工具
用于检测投标文档中的AI写作特征
支持格式：.txt, .md, .docx
"""
import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
PATTERNS_FILE = SCRIPT_DIR / "patterns.json"

sys.path.insert(0, str(SCRIPT_DIR))
from file_reader import read_file

@dataclass
class DetectionResult:
    significance_inflation: list = field(default_factory=list)
    promotional_language: list = field(default_factory=list)
    superlative_claims: list = field(default_factory=list)
    ai_vocabulary: list = field(default_factory=list)
    filler_phrases: list = field(default_factory=list)
    superficial_analysis: list = field(default_factory=list)
    rule_of_three: list = field(default_factory=list)
    negative_parallelisms: list = field(default_factory=list)
    vague_attributions: list = field(default_factory=list)
    challenges_formula: list = field(default_factory=list)
    chatbot_artifacts: list = field(default_factory=list)
    markdown_artifacts: list = field(default_factory=list)
    citation_bugs: list = field(default_factory=list)
    knowledge_cutoff: list = field(default_factory=list)
    bid_specific_jargon: list = field(default_factory=list)
    generic_conclusions: list = field(default_factory=list)
    curly_quotes: int = 0
    em_dashes: int = 0
    exclamation_count: int = 0
    total_issues: int = 0
    ai_probability: str = "低"
    ai_score: int = 0
    char_count: int = 0
    section_breakdown: dict = field(default_factory=dict)

def load_patterns():
    """加载规则库"""
    if not PATTERNS_FILE.exists():
        print(f"错误：找不到规则库文件 {PATTERNS_FILE}", file=sys.stderr)
        sys.exit(1)
    with open(PATTERNS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def find_matches(text: str, patterns: list) -> list:
    """查找所有匹配的模式"""
    matches, text_lower = [], text.lower()
    for p in patterns:
        count = text_lower.count(p.lower())
        if count > 0:
            matches.append((p, count))
    return sorted(matches, key=lambda x: -x[1])

def find_dict_matches(text: str, patterns: dict) -> list:
    """查找字典模式匹配"""
    matches, text_lower = [], text.lower()
    for p in patterns.keys():
        count = text_lower.count(p.lower())
        if count > 0:
            matches.append((p, count))
    return sorted(matches, key=lambda x: -x[1])

def is_whitelisted(text: str, patterns: dict) -> set:
    """检查文本中是否存在白名单词汇，返回匹配的白名单词汇集合"""
    whitelisted = set()
    text_lower = text.lower()

    whitelist_categories = patterns.get("whitelist", {})
    categories = whitelist_categories.get("categories", {})

    for category_name, phrases in categories.items():
        for phrase in phrases:
            if phrase.lower() in text_lower:
                whitelisted.add(phrase)

    safe_patterns = whitelist_categories.get("safe_patterns", {})
    for base_word, safe_phrases in safe_patterns.items():
        for phrase in safe_phrases:
            if phrase.lower() in text_lower:
                whitelisted.add(phrase)

    return whitelisted

def detect(text: str, patterns: dict, doc_type: str = "general") -> DetectionResult:
    """执行AI特征检测"""
    r = DetectionResult()
    r.char_count = len(text.replace(" ", "").replace("\n", ""))

    weights = patterns.get("severity_weights", {})

    whitelist_matches = is_whitelisted(text, patterns)

    r.significance_inflation = find_matches(text, patterns.get("significance_inflation", {}).get("patterns", []))
    r.promotional_language = find_matches(text, patterns.get("promotional_language", {}).get("patterns", []))
    r.superlative_claims = find_matches(text, patterns.get("superlative_claims", {}).get("patterns", []))
    r.ai_vocabulary = find_matches(text, patterns.get("ai_vocabulary", {}).get("patterns", []))
    r.filler_phrases = find_matches(text, patterns.get("filler_phrases", {}).get("patterns", []))
    r.superficial_analysis = find_matches(text, patterns.get("superficial_analysis", {}).get("patterns", []))
    r.rule_of_three = find_matches(text, patterns.get("rule_of_three", {}).get("patterns", []))
    r.negative_parallelisms = find_matches(text, patterns.get("negative_parallelisms", {}).get("patterns", []))
    r.vague_attributions = find_matches(text, patterns.get("vague_attributions", {}).get("patterns", []))
    r.challenges_formula = find_matches(text, patterns.get("challenges_formula", {}).get("patterns", []))
    r.chatbot_artifacts = find_matches(text, patterns.get("chatbot_artifacts", {}).get("patterns", []))
    r.markdown_artifacts = find_matches(text, patterns.get("markdown_artifacts", {}).get("patterns", []))
    r.citation_bugs = find_matches(text, patterns.get("citation_bugs", {}).get("patterns", []))
    r.knowledge_cutoff = find_matches(text, patterns.get("knowledge_cutoff", {}).get("patterns", []))
    r.bid_specific_jargon = find_matches(text, patterns.get("bid_specific_jargon", {}).get("patterns", []))
    r.generic_conclusions = find_matches(text, patterns.get("generic_conclusions", {}).get("patterns", []))

    r.curly_quotes = len(re.findall(r'[""'']', text))
    r.em_dashes = text.count("—") + text.count(" -- ")
    r.exclamation_count = text.count("！") + text.count("!")

    punctuation_rules = patterns.get("punctuation_rules", {})
    r.total_issues = 0
    r.section_breakdown = {}

    categories = [
        ("citation_bugs", r.citation_bugs),
        ("chatbot_artifacts", r.chatbot_artifacts),
        ("knowledge_cutoff", r.knowledge_cutoff),
        ("markdown_artifacts", r.markdown_artifacts),
        ("significance_inflation", r.significance_inflation),
        ("promotional_language", r.promotional_language),
        ("superlative_claims", r.superlative_claims),
        ("ai_vocabulary", r.ai_vocabulary),
        ("superficial_analysis", r.superficial_analysis),
        ("filler_phrases", r.filler_phrases),
        ("negative_parallelisms", r.negative_parallelisms),
        ("rule_of_three", r.rule_of_three),
        ("vague_attributions", r.vague_attributions),
        ("challenges_formula", r.challenges_formula),
        ("bid_specific_jargon", r.bid_specific_jargon),
        ("generic_conclusions", r.generic_conclusions),
    ]

    for cat_name, items in categories:
        weight = weights.get(cat_name, 1)
        count = sum(c for _, c in items)
        r.total_issues += count * weight
        r.section_breakdown[cat_name] = {
            "count": count,
            "weight": weight,
            "items": items
        }

    if r.em_dashes > punctuation_rules.get("em_dash_threshold", 3):
        r.total_issues += r.em_dashes
        r.section_breakdown["em_dash_overuse"] = {"count": r.em_dashes, "weight": 1}

    r.curly_quotes = len(re.findall(r'[""'']', text))
    if r.curly_quotes > 0:
        r.total_issues += r.curly_quotes * punctuation_rules.get("curly_quote_penalty", 1)
        r.section_breakdown["curly_quotes"] = {"count": r.curly_quotes, "weight": 1}

    doc_thresholds = patterns.get("doc_type_thresholds", {})
    doc_config = doc_thresholds.get(doc_type, doc_thresholds.get("general", {"max_ai_score": 20}))

    r.ai_score = min(100, r.total_issues)

    max_allowed_score = doc_config.get("max_ai_score", 20)

    if r.citation_bugs or r.knowledge_cutoff or r.chatbot_artifacts:
        r.ai_probability = "极高"
        r.ai_score = 100
    elif r.ai_score >= max_allowed_score * 2:
        r.ai_probability = "高"
    elif r.ai_score >= max_allowed_score:
        r.ai_probability = "中"
    else:
        r.ai_probability = "低"

    return r

def get_severity_label(score: int, doc_type: str, patterns: dict) -> tuple:
    """获取严重程度标签和颜色"""
    doc_thresholds = patterns.get("doc_type_thresholds", {})
    doc_config = doc_thresholds.get(doc_type, doc_thresholds.get("general", {"max_ai_score": 20}))
    max_allowed_score = doc_config.get("max_ai_score", 20)

    if score >= 80:
        return "🔴 严重", "red"
    elif score >= max_allowed_score * 2:
        return "🟠 高风险", "yellow"
    elif score >= max_allowed_score:
        return "🟡 中等", "yellow"
    else:
        return "🟢 低风险", "green"

def get_category_display_name(cat_name: str) -> str:
    """获取分类的中文显示名称"""
    names = {
        "significance_inflation": "意义夸大表述",
        "promotional_language": "宣传性语言",
        "superlative_claims": "绝对化表述",
        "ai_vocabulary": "AI高频词汇",
        "filler_phrases": "填充短语",
        "superficial_analysis": "肤浅分析(-ing)",
        "rule_of_three": "三点式排比",
        "negative_parallelisms": "否定平行结构",
        "vague_attributions": "模糊归因",
        "challenges_formula": "公式化挑战",
        "chatbot_artifacts": "机器人痕迹",
        "markdown_artifacts": "Markdown残留",
        "citation_bugs": "引用错误",
        "knowledge_cutoff": "知识截止声明",
        "bid_specific_jargon": "招投标黑话",
        "generic_conclusions": "通用积极结尾",
        "em_dash_overuse": "破折号滥用",
        "curly_quotes": "弯引号使用",
    }
    return names.get(cat_name, cat_name)

def get_doc_type_display_name(doc_type: str) -> str:
    """获取文档类型的中文显示名称"""
    names = {
        "technical": "技术方案",
        "implementation": "实施方案",
        "company": "公司介绍",
        "team": "项目团队",
        "service": "售后服务",
        "general": "通用文档"
    }
    return names.get(doc_type, doc_type)

def print_report(r: DetectionResult, doc_type: str, patterns: dict):
    """打印检测报告"""
    doc_thresholds = patterns.get("doc_type_thresholds", {})
    doc_config = doc_thresholds.get(doc_type, doc_thresholds.get("general", {"max_ai_score": 20}))
    max_allowed_score = doc_config.get("max_ai_score", 20)
    doc_type_name = get_doc_type_display_name(doc_type)

    severity_label, _ = get_severity_label(r.ai_score, doc_type, patterns)

    print(f"\n{'='*60}")
    print(f"📋 投标文件AI特征检测报告")
    print(f"{'='*60}")
    print(f"\n📊 总体评估：")
    print(f"   文档类型：{doc_type_name}")
    print(f"   AI概率等级：{severity_label}")
    print(f"   问题总数：{r.total_issues} 个")
    print(f"   字符数：{r.char_count} 字")
    print(f"   AI得分：{r.ai_score}/100")
    print(f"   本类型阈值：{max_allowed_score}")

    print(f"\n{'='*60}")
    print("🔍 详细问题分类")
    print(f"{'='*60}\n")

    critical_categories = ["citation_bugs", "chatbot_artifacts", "knowledge_cutoff"]
    high_risk_categories = ["significance_inflation", "promotional_language", "bid_specific_jargon"]

    printed_sections = []

    for cat_name, data in r.section_breakdown.items():
        items = data.get("items") or []
        if not items and cat_name not in ["em_dash_overuse", "curly_quotes"]:
            continue

        printed_sections.append(cat_name)

        if cat_name in critical_categories:
            severity = "🔴 严重"
        elif cat_name in high_risk_categories:
            severity = "🟠 高风险"
        else:
            severity = "🟡 中等"

        display_name = get_category_display_name(cat_name)
        total_count = data["count"]

        print(f"{severity} {display_name}：发现 {total_count} 处")

        for pattern, count in items[:10]:
            print(f"   • \"{pattern}\"：{count}次")

        if len(items) > 10:
            print(f"   ... 还有 {len(items) - 10} 项未显示")

        if cat_name == "bid_specific_jargon":
            replacements = {
                "赋能": "帮助",
                "闭环": "完整流程",
                "拉通": "协调",
                "全方位": "全面的",
                "多维度": "多个方面",
                "立体化": "全面的",
            }
            print(f"   💡 替换建议：")
            for pattern, _ in data["items"][:5]:
                if pattern in replacements:
                    print(f"      \"{pattern}\" → \"{replacements[pattern]}\"")

        print()

    if not printed_sections:
        print("✅ 未检测到明显的AI写作特征！\n")

    print(f"{'='*60}")
    print("📝 处理建议")
    print(f"{'='*60}\n")

    if r.ai_probability == "极高":
        print("⚠️  严重警告：文档存在直接暴露AI身份的严重问题！")
        print("   必须立即处理以下问题：")
        if r.citation_bugs:
            print("   1. 删除所有AI引用痕迹（oaicite、turn0search等）")
        if r.chatbot_artifacts:
            print("   2. 删除所有机器人对话残留语句")
        if r.knowledge_cutoff:
            print("   3. 删除所有知识截止声明")
    elif r.ai_probability == "高":
        print(f"🟠 高风险：文档存在较多AI特征，建议全面改写")
        print(f"   当前类型（{doc_type_name}）阈值为{max_allowed_score}，得分超标较多。")
        print("   重点处理：")
        if r.significance_inflation:
            print("   1. 删除意义夸大表述（\"具有重要意义\"等）")
        if r.promotional_language:
            print("   2. 替换宣传腔调为具体数据")
        if r.ai_vocabulary:
            print("   3. 删除AI高频连接词（\"此外\"、\"综上所述\"等）")
    elif r.ai_probability == "中":
        print(f"🟡 中等风险：文档存在一定AI特征，建议针对性优化")
        print(f"   当前类型（{doc_type_name}）阈值为{max_allowed_score}。")
        print("   可以使用本工具的自动改写功能处理")
    else:
        print(f"🟢 低风险：文档基本合格，已在阈值（{max_allowed_score}）以内")

    print()

    print(f"{'='*60}")
    print("✅ 快速修复建议")
    print(f"{'='*60}\n")

    suggestions = []

    if r.filler_phrases:
        suggestions.append("删除填充短语（\"值得注意的是\"等）")
    if r.superficial_analysis:
        suggestions.append("简化-ing形式从句")
    if r.rule_of_three:
        suggestions.append("打破三点式排比结构")
    if r.generic_conclusions:
        suggestions.append("替换公式化结尾为具体内容")
    if r.curly_quotes > 0:
        suggestions.append("修正弯引号为直引号")
    if r.em_dashes > 3:
        suggestions.append("减少破折号使用")

    if suggestions:
        for i, s in enumerate(suggestions, 1):
            print(f"   {i}. {s}")
    else:
        print("   暂无可快速修复的问题")

    print()

def main():
    parser = argparse.ArgumentParser(
        description="投标文件AI特征检测工具（支持.txt/.md/.docx）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
支持文件格式：.txt（纯文本）、.md（Markdown）、.docx（Word文档）

文档类型：
  technical      技术方案（阈值15%）
  implementation 实施方案（阈值20%）
  company       公司介绍（阈值25%）
  team          项目团队（阈值25%）
  service       售后服务（阈值25%）
  general       通用文档（阈值20%，默认）

示例：
  python detect.py 投标方案.txt
  python detect.py 投标方案.docx --doc-type technical
  python detect.py 投标方案.md --doc-type company
  python detect.py 投标方案.txt -j
  python detect.py 投标方案.txt -s
  echo "待检测文本" | python detect.py
        """
    )
    parser.add_argument("input", nargs="?", help="输入文件路径（支持.txt/.md/.docx）或从标准输入读取")
    parser.add_argument("--json", "-j", action="store_true", help="输出JSON格式")
    parser.add_argument("--score-only", "-s", action="store_true", help="仅输出评分")
    parser.add_argument("--verbose", "-v", action="store_true", help="详细输出")
    parser.add_argument("--doc-type", "-t", default="general",
                        choices=["technical", "implementation", "company", "team", "service", "general"],
                        help="指定文档类型，用于调整检测阈值")
    args = parser.parse_args()

    patterns = load_patterns()

    try:
        if args.input:
            try:
                text = read_file(args.input)
            except ValueError as e:
                print(f"错误：{e}", file=sys.stderr)
                sys.exit(1)
        else:
            text = sys.stdin.read()
    except FileNotFoundError:
        print(f"错误：找不到文件 {args.input}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"错误：读取文件失败 - {e}", file=sys.stderr)
        sys.exit(1)

    result = detect(text, patterns, args.doc_type)

    if args.json:
        output = {
            "doc_type": args.doc_type,
            "doc_type_name": get_doc_type_display_name(args.doc_type),
            "ai_probability": result.ai_probability,
            "ai_score": result.ai_score,
            "total_issues": result.total_issues,
            "char_count": result.char_count,
            "breakdown": {
                cat: {
                    "count": data["count"],
                    "items": [{"pattern": p, "count": c} for p, c in data["items"]]
                }
                for cat, data in result.section_breakdown.items()
            }
        }
        print(json.dumps(output, indent=2, ensure_ascii=False))
    elif args.score_only:
        severity, color = get_severity_label(result.ai_score, args.doc_type, patterns)
        doc_type_name = get_doc_type_display_name(args.doc_type)
        print(f"文档类型：{doc_type_name} | AI概率：{result.ai_probability} | 问题数：{result.total_issues} | 得分：{result.ai_score}/100 | 字数：{result.char_count}")
    else:
        print_report(result, args.doc_type, patterns)

if __name__ == "__main__":
    main()
