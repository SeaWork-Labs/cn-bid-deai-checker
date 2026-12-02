#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
投标文件AI特征自动转换工具
自动处理投标文档中的AI写作特征
支持格式：.txt, .md, .docx（输入）
输出格式：.txt, .md（纯文本）
"""
import argparse
import json
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
PATTERNS_FILE = SCRIPT_DIR / "patterns.json"

sys.path.insert(0, str(SCRIPT_DIR))
from file_reader import read_file

def load_patterns():
    """加载规则库"""
    if not PATTERNS_FILE.exists():
        print(f"错误：找不到规则库文件 {PATTERNS_FILE}", file=sys.stderr)
        sys.exit(1)
    with open(PATTERNS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def replace_bounded(text: str, old: str, new: str) -> tuple:
    """带边界检查的替换

    边界处理说明（v8.2.2 修复）：
    - \b 仅对 ASCII 词有效，对 CJK 字符永远不匹配（'赋能' 在 '赋能客户' 中
      因前后都是汉字而 \b 失效 → 永不替换，属历史 bug）。
    - 含中文的词改为直接 re.escape 替换（无 \b），与"含空格"分支语义一致；
      去AI味场景下宁可多替换，检测层会另行标注。
    """
    if not old or not text:
        return text, 0

    if " " in old or old.endswith(",") or old.endswith("。") or old.endswith("，") \
            or re.search(r"[\u4e00-\u9fa5]", old):
        pattern = re.compile(re.escape(old), re.IGNORECASE)
    else:
        pattern = re.compile(r"\b" + re.escape(old) + r"\b", re.IGNORECASE)

    matches = pattern.findall(text)
    if matches:
        text = pattern.sub(new, text)
        return text, len(matches)
    return text, 0

def apply_replacements(text: str, replacements: dict) -> tuple:
    """应用替换规则"""
    changes = []
    if not isinstance(replacements, dict):  # 兼容 patterns 为 list 的旧结构（防御）
        return text, changes
    for old, new in replacements.items():
        text, count = replace_bounded(text, old, new)
        if count:
            if new:
                changes.append(f'"{old}" → "{new}" ({count}处)')
            else:
                changes.append(f'"{old}" 已删除 ({count}处)')
    return text, changes

def to_delete_map(word_list) -> dict:
    """词列表/字典 → {词: ''} 删除映射。

    patterns.json 中 filler_phrases / bid_specific_jargon 的 patterns 是 list，
    而 apply_replacements 需要 dict —— 统一在此转成删除映射（v8.2.2 修复崩溃）。
    """
    if isinstance(word_list, dict):
        return dict(word_list)
    if isinstance(word_list, list):
        return {w: "" for w in word_list}
    return {}

def fix_quotes(text: str) -> tuple:
    """修正引号"""
    original = text
    replacements = {
        "\u201c": "\u2018",
        "\u201d": "\u2019",
        "\u2018": "'",
        "\u2019": "'",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return text, text != original

def remove_chatbot_sentences(text: str, patterns: list) -> tuple:
    """删除聊天机器人语句"""
    changes = []
    for artifact in patterns:
        pattern = re.compile(r"[^.!?\n]*" + re.escape(artifact) + r"[^.!?\n]*[.!?]?\s*", re.IGNORECASE)
        if pattern.search(text):
            changes.append(f'已删除："{artifact}"')
            text = pattern.sub("", text)
    return text, changes

def strip_markdown(text: str) -> tuple:
    """清除Markdown格式"""
    changes = []

    if "**" in text:
        text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
        changes.append("已清除粗体标记 **")

    if re.search(r'^#{1,6}\s', text, re.MULTILINE):
        text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
        changes.append("已清除标题标记 #")

    if "```" in text:
        text = re.sub(r'```\w*\n?', '', text)
        changes.append("已清除代码块 ```")

    if "`" in text and "```" not in text:
        text = re.sub(r'`([^`]+)`', r'\1', text)
        changes.append("已清除行内代码 `")

    if "* **" in text or "- **" in text or "1. **" in text:
        text = re.sub(r'^[\s]*[*-]?\s*\*\*([^*]+)\*\*[:：]?\s*', r'- \1: ', text, flags=re.MULTILINE)
        changes.append("已转换列表格式")

    return text, changes

def reduce_em_dashes(text: str) -> tuple:
    """减少破折号使用"""
    count = text.count("—") + text.count(" -- ")
    if count > 2:
        text = re.sub(r"\s*—\s*", "，", text)
        text = re.sub(r"\s+--\s+", "，", text)
        return text, count
    return text, 0

def remove_citations(text: str) -> tuple:
    """删除AI引用痕迹"""
    changes = []
    patterns = [
        (r'\[oai_citation:\d+[^\]]*\]\([^)]+\)', "oai_citation引用"),
        (r':contentReference\[oaicite:\d+\]\{[^}]+\}', "contentReference引用"),
        (r'turn0search\d+', "turn0search引用"),
        (r'turn0image\d+', "turn0image引用"),
        (r'\?utm_source=(chatgpt\.com|openai)', "ChatGPT来源标记"),
    ]
    for pattern, name in patterns:
        if re.search(pattern, text, re.IGNORECASE):
            text = re.sub(pattern, '', text, flags=re.IGNORECASE)
            changes.append(f"已删除{name}")
    return text, changes

def clean_text(text: str) -> str:
    """清理文本格式（v8.2.2 增加句首标点清理：删除填充短语后残留的句首逗号）"""
    text = re.sub(r" +", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r",\s*,", ",", text)
    text = re.sub(r"。\s*。", "。", text)
    text = re.sub(r"，\s*，", "，", text)
    text = re.sub(r"\.\s*\.", ".", text)
    # 句首标点清理：行首或句号类标点后的逗号/顿号/分号等（填充短语删除后残留），如"，平台…"→"平台…"
    text = re.sub(r"(^|[\n。！？!?；;])[，、；;：:]+", r"\1", text)
    return text.strip()

def transform(text: str, patterns: dict, aggressive: bool = False, doc_type: str = "general") -> tuple:
    """执行转换"""
    all_changes = []

    text, changes = remove_citations(text)
    all_changes.extend(changes)

    text, changes = strip_markdown(text)
    all_changes.extend(changes)

    chatbot_patterns = patterns.get("chatbot_artifacts", {}).get("patterns", [])
    text, changes = remove_chatbot_sentences(text, chatbot_patterns)
    all_changes.extend(changes)

    filler_replacements = to_delete_map(patterns.get("filler_phrases", {}).get("patterns", {}))
    text, changes = apply_replacements(text, filler_replacements)
    all_changes.extend(changes)

    copula_replacements = to_delete_map(patterns.get("copula_avoidance", {}).get("patterns", {}))
    text, changes = apply_replacements(text, copula_replacements)
    all_changes.extend(changes)

    # 招投标黑话：仅替换有映射的词（无映射词不自动动，避免改变语义）
    jargon = patterns.get("bid_specific_jargon", {}) or {}
    jargon_repl = jargon.get("replacements", {}) or {}
    bid_jargon = {w: jargon_repl[w] for w in (jargon.get("patterns", []) or []) if w in jargon_repl}
    text, changes = apply_replacements(text, bid_jargon)
    all_changes.extend(changes)

    text, fixed = fix_quotes(text)
    if fixed:
        all_changes.append("已修正引号")

    if aggressive:
        superficial_patterns = patterns.get("superficial_analysis", {}).get("patterns", [])
        superficial_changes = []
        for word in superficial_patterns[:20]:
            pattern = re.compile(rf'，?\s*{re.escape(word)}\s+[^，。]+[，。]', re.IGNORECASE)
            if pattern.search(text):
                text = pattern.sub(lambda m: m.group(0)[0] + '。' if m.group(0)[0] in '，' else m.group(0)[:2] + '。', text)
                superficial_changes.append(f"简化{word}从句")
        all_changes.extend(superficial_changes)

        text, count = reduce_em_dashes(text)
        if count > 0:
            all_changes.append(f"已替换{count}处破折号")

    return clean_text(text), all_changes

def print_changes(changes: list, quiet: bool = False):
    """打印改动日志"""
    if quiet or not changes:
        return

    print(f"\n{'='*60}")
    print(f"📝 转换记录（共 {len(changes)} 项改动）")
    print(f"{'='*60}\n")

    critical = [c for c in changes if "已删除" in c or "已清除" in c]
    replacements = [c for c in changes if c not in critical]

    if critical:
        print("🔴 严重问题处理：")
        for c in critical[:10]:
            print(f"   • {c}")
        if len(critical) > 10:
            print(f"   ... 还有 {len(critical) - 10} 项")
        print()

    if replacements:
        print("🟡 表达优化：")
        for c in replacements[:15]:
            print(f"   • {c}")
        if len(replacements) > 15:
            print(f"   ... 还有 {len(replacements) - 15} 项")
        print()

def main():
    parser = argparse.ArgumentParser(
        description="投标文件AI特征自动转换工具（支持.txt/.md/.docx输入）",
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
  python transform.py 投标方案.docx -o 投标方案_优化.txt
  python transform.py 投标方案.md -o 投标方案_优化.txt --doc-type technical
  python transform.py 投标方案.txt -a
  python transform.py 投标方案.txt -q -o out.txt
        """
    )
    parser.add_argument("input", nargs="?", help="输入文件路径（支持.txt/.md/.docx）或从标准输入读取")
    parser.add_argument("-o", "--output", help="输出文件路径（仅支持.txt/.md格式）")
    parser.add_argument("-a", "--aggressive", action="store_true", help="激进模式（更多改动）")
    parser.add_argument("-q", "--quiet", action="store_true", help="静默模式（不输出改动日志）")
    parser.add_argument("--doc-type", "-t", default="general",
                        choices=["technical", "implementation", "company", "team", "service", "general"],
                        help="指定文档类型")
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

    result, changes = transform(text, patterns, aggressive=args.aggressive, doc_type=args.doc_type)

    print_changes(changes, args.quiet)

    if args.output:
        try:
            Path(args.output).write_text(result, encoding="utf-8")
            if not args.quiet:
                print(f"✅ 已保存至：{args.output}")
        except Exception as e:
            print(f"错误：写入文件失败 - {e}", file=sys.stderr)
            sys.exit(1)
    else:
        print(result)

if __name__ == "__main__":
    main()
