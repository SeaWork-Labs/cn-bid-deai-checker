#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
check_consistency.py — 一致层检测（v8.2 规则单源化）
- 结构均匀性：章节篇幅CV、段落长度CV、小节数量均匀、标题层级完美、表格密度
- 逻辑一致性：前后矛盾（专有名词/数字跨段比对）
- 人类特征缺失：缺约束、缺风险、缺引用
- 过度呼应招标
- 承诺越界 / 分包联合体（P1，v8.2.1 补齐，需人工核对招标约束）

规则来源：patterns.json → "check_consistency" 分区（v8.2 规则单源化）。
下方硬编码仅作兜底默认。
"""
import re
import statistics
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
sys.path.insert(0, str(SCRIPT_DIR))
from file_reader import read_file
from pattern_utils import load_patterns

# ---- 兜底默认 ----
CONSTRAINT_WORDS = [
    "视现场", "在资源允许范围内", "如遇", "如遇特殊", "根据实际",
    "视情况", "适当", "必要时", "结合实际情况",
]
RISK_WORDS = ["风险", "隐患", "挑战", "难点", "不确定", "异常"]
REFERENCE_WORDS = ["详见", "见附件", "参见", "见本章", "见第", "见技术规格", "见招标文件", "见需求"]
OVER_RESPOND = ["响应招标", "满足招标要求", "符合招标", "响应上述", "严格响应"]
COMMITMENT_OVERREACH = [
    "免费质保", "终身免费", "完全免费", "无条件提供",
    "额外提供", "额外赠送", "无条件承诺", "保证不出任何问题",
]
SUBCONTRACT_KEYWORDS = [
    "分包", "转包", "联合体", "第三方合作", "合作实施", "委托外部团队",
]
THRESHOLDS = {
    "para_len_cv_limit": 0.35,
    "section_len_cv_limit": 0.30,
    "subsection_var_limit": 0.30,
    "table_ratio_limit": 0.3,
    "over_respond_density_limit": 1.5,
    "system_platform_mix_min_len": 3000,
}


def load_rules() -> dict:
    """从 patterns.json 读取规则（单源），缺失回退兜底默认。"""
    patterns = load_patterns()
    sec = patterns.get("check_consistency") or {}
    th = sec.get("thresholds") or {}
    return {
        "constraint_words": sec.get("constraint_words") or CONSTRAINT_WORDS,
        "risk_words": sec.get("risk_words") or RISK_WORDS,
        "reference_words": sec.get("reference_words") or REFERENCE_WORDS,
        "over_respond": sec.get("over_respond") or OVER_RESPOND,
        "commitment_overreach": sec.get("commitment_overreach") or COMMITMENT_OVERREACH,
        "subcontract_keywords": sec.get("subcontract_keywords") or SUBCONTRACT_KEYWORDS,
        "thresholds": {**THRESHOLDS, **th},
    }


def split_sections(text: str) -> list:
    """按二级标题（## 或中文数字标题）分章节"""
    sections = re.split(r"\n#{1,2}\s|^第[一二三四五六七八九十\d]+章", text, flags=re.MULTILINE)
    return [s.strip() for s in sections if len(s.strip()) > 50]


def split_paragraphs(text: str) -> list:
    paras = []
    for block in re.split(r"\n\s*\n", text):
        block = block.strip()
        if block and not block.startswith("|"):
            paras.append(block)
    return paras


def check_file(filepath: str, rules: dict) -> dict:
    text = read_file(filepath)
    warnings = []
    th = rules["thresholds"]

    sections = split_sections(text)
    paragraphs = split_paragraphs(text)

    # 1. 章节篇幅均衡
    if len(sections) >= 3:
        lengths = [len(s) for s in sections]
        cv = statistics.stdev(lengths) / statistics.mean(lengths) if len(lengths) > 1 else 1
        if cv < th["section_len_cv_limit"]:
            warnings.append(
                f"WARNING 章节篇幅过于均衡: CV={cv:.2f} (<{th['section_len_cv_limit']})，"
                f"各章字数{lengths[:5]}，核心章节应更长"
            )

    # 2. 段落长度均匀
    if len(paragraphs) >= 10:
        plen = [len(p) for p in paragraphs]
        cv = statistics.stdev(plen) / statistics.mean(plen) if len(plen) > 1 else 1
        if cv < th["para_len_cv_limit"]:
            warnings.append(
                f"WARNING 段落长度过于均匀: CV={cv:.2f} (<{th['para_len_cv_limit']})，"
                f"人工写作应有长有短"
            )

    # 3. 小节数量均匀
    sub_counts = [len(re.findall(r"\n#{2,3}\s", s)) for s in sections]
    if len(sub_counts) >= 3:
        mean = statistics.mean(sub_counts)
        cv = statistics.stdev(sub_counts) / mean if mean else 1
        if cv < th["subsection_var_limit"]:
            warnings.append(
                f"WARNING 小节数量过于均匀: 各章小节数{sub_counts}，方差过小"
            )

    # 4. 标题层级完美
    h2 = len(re.findall(r"\n##\s", text))
    h3 = len(re.findall(r"\n###\s", text))
    if h2 >= 3 and h3 == 0:
        warnings.append(
            f"WARNING 标题层级过于规整: 仅{h2}个二级标题，无三级标题，人工写作通常不对称"
        )

    # 5. 表格密度异常
    table_rows = len(re.findall(r"^\|.*\|", text, flags=re.MULTILINE))
    total_lines = text.count("\n") + 1
    if table_rows >= 10 and table_rows / total_lines > th["table_ratio_limit"]:
        warnings.append(
            f"WARNING 表格密度异常: {table_rows}行表格占全文{table_rows / total_lines:.0%}，"
            f"检查表格是否有壳无肉"
        )

    # 6. 前后矛盾（专有名词跨段比对）
    entities = {}
    for m in re.finditer(r"([本该]?(?:系统|平台|模块|工具|架构|方案))[A-Z]?", text):
        word = m.group(1)
        entities[word] = entities.get(word, 0) + 1
    if "系统" in entities and "平台" in entities and abs(entities["系统"] - entities["平台"]) < 2:
        if len(text) < th["system_platform_mix_min_len"]:
            warnings.append(
                f"WARNING 可能的前后矛盾: '系统'({entities.get('系统', 0)}次)与'平台'({entities.get('平台', 0)}次)混用，需统一称呼"
            )

    # 7. 人类特征缺失
    if not any(w in text for w in rules["constraint_words"]):
        warnings.append(
            f"WARNING 缺约束表达: 全文无'视情况/如遇到/根据实际'等条件性表述，过于绝对"
        )
    if not any(w in text for w in rules["risk_words"]):
        warnings.append(
            f"WARNING 缺风险意识: 全文无'风险/挑战/难点'等识别，真实标书会写风险应对"
        )
    if not any(w in text for w in rules["reference_words"]):
        warnings.append(
            f"WARNING 缺引用习惯: 全文无'详见/见附件/参见'等引用，真实团队会引用附件支撑"
        )

    # 8. 过度呼应招标
    respond_count = sum(len(re.findall(re.escape(w), text)) for w in rules["over_respond"])
    density = respond_count / max(len(text) / 1000, 1)
    if density > th["over_respond_density_limit"]:
        warnings.append(
            f"WARNING 过度呼应招标: '响应招标/满足招标'密度{density:.1f}/千字，"
            f"人工只在关键处呼应"
        )

    # 9. 承诺越界（P1，v8.2.1 补齐）— 需人工核对招标要求
    over_hits = [w for w in rules["commitment_overreach"] if w in text]
    if over_hits:
        warnings.append(
            f"WARNING 承诺越界风险(P1): {'、'.join(over_hits[:6])} — "
            f"承诺超出招标要求（如免费质保超出招标年限）反而不专业，需人工核对招标原文"
        )

    # 10. 分包/联合体表述（P1，v8.2.1 补齐）— 需核对招标约束
    sub_hits = [w for w in rules["subcontract_keywords"] if w in text]
    if sub_hits:
        warnings.append(
            f"WARNING 分包/合作表述(P1): {'、'.join(sub_hits[:6])} — "
            f"需核对招标文件是否允许分包/联合体（如明确『不得分包』则冲突）"
        )

    return {
        "file": filepath,
        "warnings": warnings,
        "status": "WARNING" if warnings else "PASS",
    }


def main():
    if len(sys.argv) < 2:
        print("用法: python3 check_consistency.py <file>")
        sys.exit(1)

    filepath = sys.argv[1]
    rules = load_rules()
    result = check_file(filepath, rules)

    print(f"\n=== check_consistency.py (一致层 v8.2) ===")
    print(f"文件: {result['file']}")

    for w in result["warnings"]:
        print(f"  {w}")

    if result["warnings"]:
        print(f"\n结果: WARNING — 有 {len(result['warnings'])} 项需结合招标上下文判断")
        sys.exit(1)
    else:
        print(f"\n结果: PASS — 一致层无异常")
        sys.exit(0)


if __name__ == "__main__":
    main()
