#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
check_forbidden.py — 禁用表达检测（v8.2 规则单源化）
命中以下模式 → FAIL（必须修复）：
- 元叙述（正文里解释写作过程）
- AI连接词（非自然过渡）
- 空泛响应（无具体做法）
- 自问自答句式（P0）
- 礼貌性AI腔（P0）
- 聊天表情/颜文字残留（P0，v1.2.3 新增）
- 编辑/模板占位符残留（P0，v1.2.3 新增）

规则来源：patterns.json → "check_forbidden" 分区（v8.2 规则单源化）。
下方硬编码仅作兜底默认，JSON 分区存在时一律以 JSON 为准。
"""
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
sys.path.insert(0, str(SCRIPT_DIR))
from file_reader import read_file
from pattern_utils import load_patterns

# ---- 兜底默认（仅当 patterns.json 缺失 check_forbidden 分区时生效）----
META_NARRATIVE = [
    r"本章旨在", r"本节将从", r"本文将", r"以下从", r"以下内容包括",
    r"本文围绕", r"建议在本节", r"可进一步说明", r"应结合实际情况",
    r"后续可", r"需要进一步", r"通过以上措施", r"通过以上分析",
]
AI_CONNECTORS = [
    r"值得注意的是", r"与此同时", r"不仅如此",
    r"不难发现", r"由此可见", r"可以发现",
]
VAGUE_RESPONSES = [
    r"高度重视", r"充分理解", r"全面保障", r"有力支撑",
    r"显著提升", r"持续优化", r"确保万无一失", r"全面覆盖",
    r"完美解决", r"彻底解决",
]
SELF_QA_PATTERNS = [
    r"如何保证.*？[通过基于采用借助利用依托]",
    r"如何实现.*？[通过基于采用借助利用依托]",
    r"如何解决.*？[通过基于采用借助利用依托]",
    r"如何确保.*？[通过基于采用借助利用依托]",
]
POLITE_AI = [
    "竭诚为您服务", "竭诚服务", "随时联系我们", "随时联系您",
    "深感荣幸", "感谢您的信任与支持", "感谢您的信任", "您的信任",
    "乐意为您效劳", "恭候您的", "期待您的",
]
CHAT_SYMBOLS = [
    ":-)", ":-(", ":)", ":(", ":-D", ":D", "^_^", "-_- ",
    "O(∩_∩)O", "o(∩_∩)o", "T_T", "QAQ", "Orz", "XD",
]
PLACEHOLDER_ARTIFACTS = [
    r"\[待补充\]", r"\[待插入\]", r"\[待完善\]", r"\[图片\]",
    "【待补充】", "【待插入】", "【待完善】", "【占位】",
    "此处插入", "待插入", "TODO", "TBD", "Lorem ipsum", r"\{\{",
]
# 表情符号 Unicode 区间（排除 ★☆☑ 等可能与标书符号冲突的 2600-27BF 区）
EMOJI_RANGES = [
    (0x1F000, 0x1FAFF),   # 麻将/扑克/补充符号与扩展符号（含常见 emoji）
    (0x1F600, 0x1F64F),   # 表情符号
    (0xFE0F, 0xFE0F),     # 变体选择符（emoji 修饰）
    (0x2764, 0x2764),     # 红色爱心
]


def load_rules() -> dict:
    """从 patterns.json 读取规则（单源），分区缺失回退兜底默认。"""
    patterns = load_patterns()
    sec = patterns.get("check_forbidden") or {}
    return {
        "meta_narrative": sec.get("meta_narrative") or META_NARRATIVE,
        "ai_connectors": sec.get("ai_connectors") or AI_CONNECTORS,
        "vague_responses": sec.get("vague_responses") or VAGUE_RESPONSES,
        "self_qa_patterns": sec.get("self_qa_patterns") or SELF_QA_PATTERNS,
        "polite_ai": sec.get("polite_ai") or POLITE_AI,
        "chat_symbols": _patterns_of(sec, "chat_symbols", CHAT_SYMBOLS),
        "placeholder_artifacts": _patterns_of(sec, "placeholder_artifacts", PLACEHOLDER_ARTIFACTS),
    }


def _patterns_of(sec: dict, key: str, fallback: list) -> list:
    """取分区内某键的词表；兼容 dict（含 description+patterns）与纯 list 两种形态。"""
    val = sec.get(key)
    if isinstance(val, dict):
        return val.get("patterns") or fallback
    if isinstance(val, list):
        return val or fallback
    return fallback


def _is_emoji(ch: str) -> bool:
    """是否属于常见 emoji 区间（不含 2600-27BF 符号区，避免与标书 ★ 等冲突）。"""
    code = ord(ch)
    return any(lo <= code <= hi for lo, hi in EMOJI_RANGES)


def check_file(filepath: str, rules: dict) -> dict:
    text = read_file(filepath)
    char_count = len(text)

    failures = []
    warnings = []

    for pattern in rules["meta_narrative"]:
        for m in re.finditer(pattern, text):
            line = text[:m.start()].count("\n") + 1
            failures.append(f"FAIL [line {line}] 元叙述: '{m.group()}'")

    for pattern in rules["ai_connectors"]:
        for m in re.finditer(pattern, text):
            line = text[:m.start()].count("\n") + 1
            failures.append(f"FAIL [line {line}] AI连接词: '{m.group()}'")

    for pattern in rules["vague_responses"]:
        for m in re.finditer(pattern, text):
            line = text[:m.start()].count("\n") + 1
            failures.append(f"FAIL [line {line}] 空泛响应: '{m.group()}'")

    # 自问自答句式（P0）
    for pattern in rules["self_qa_patterns"]:
        for m in re.finditer(pattern, text):
            line = text[:m.start()].count("\n") + 1
            failures.append(f"FAIL [line {line}] 自问自答句式: '{m.group()}'")

    # 礼貌性AI腔（P0）
    for phrase in rules["polite_ai"]:
        for m in re.finditer(re.escape(phrase), text):
            line = text[:m.start()].count("\n") + 1
            failures.append(f"FAIL [line {line}] 礼貌性AI腔: '{phrase}'")

    # 聊天表情/颜文字残留（P0，v1.2.3 新增）
    for phrase in rules["chat_symbols"]:
        for m in re.finditer(re.escape(phrase), text):
            line = text[:m.start()].count("\n") + 1
            failures.append(f"FAIL [line {line}] 聊天表情残留: '{phrase}'")
    for ln, line in enumerate(text.splitlines(), 1):
        hits = [ch for ch in line if _is_emoji(ch)]
        if hits:
            shown = "".join(sorted(set(hits))[:5])
            failures.append(f"FAIL [line {ln}] 聊天表情残留(emoji): '{shown}'")

    # 编辑/模板占位符残留（P0，v1.2.3 新增）— 含正则式样
    for pat in rules["placeholder_artifacts"]:
        try:
            rx = re.compile(pat)
        except re.error:
            rx = re.compile(re.escape(pat))
        for m in rx.finditer(text):
            line = text[:m.start()].count("\n") + 1
            failures.append(f"FAIL [line {line}] 占位符残留: '{m.group()[:30]}'")

    density_per_1k = len(failures) / max(char_count / 1000, 1)

    return {
        "file": filepath,
        "char_count": char_count,
        "failures": failures,
        "warnings": warnings,
        "density_per_1k": round(density_per_1k, 2),
        "status": "FAIL" if failures else "PASS",
    }


def main():
    if len(sys.argv) < 2:
        print("用法: python3 check_forbidden.py <file>")
        sys.exit(1)

    filepath = sys.argv[1]
    rules = load_rules()
    result = check_file(filepath, rules)

    print(f"\n=== check_forbidden.py ===")
    print(f"文件: {result['file']}")
    print(f"字数: {result['char_count']}")
    print(f"禁用表达数: {len(result['failures'])} (密度: {result['density_per_1k']}/千字)")

    for f in result["failures"]:
        print(f"  {f}")

    if result["failures"]:
        print(f"\n结果: FAIL — 必须修复 {len(result['failures'])} 处禁用表达")
        sys.exit(2)
    else:
        print(f"\n结果: PASS — 无禁用表达")
        sys.exit(0)


if __name__ == "__main__":
    main()
