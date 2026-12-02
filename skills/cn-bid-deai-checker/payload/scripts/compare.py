#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
投标文件转换前后对比分析工具
对比处理前后的AI特征变化
支持格式：.txt, .md, .docx
"""
import argparse
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
sys.path.insert(0, str(SCRIPT_DIR))
from detect import detect, load_patterns
from transform import transform
from file_reader import read_file

def main():
    parser = argparse.ArgumentParser(
        description="投标文件转换前后对比分析（支持.txt/.md/.docx）",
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
  python compare.py 投标方案.docx
  python compare.py 投标方案.md -o 投标方案_优化.txt --doc-type technical
  python compare.py 投标方案.txt -a -o out.txt
        """
    )
    parser.add_argument("input", nargs="?", help="输入文件路径（支持.txt/.md/.docx）或从标准输入读取")
    parser.add_argument("-a", "--aggressive", action="store_true", help="使用激进模式")
    parser.add_argument("-o", "--output", help="保存转换后的文件")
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

    print(f"\n{'='*60}")
    print(f"🔄 转换前后对比分析")
    print(f"{'='*60}\n")

    before = detect(text, patterns, args.doc_type)
    print(f"处理前：")
    print(f"   AI概率：{before.ai_probability} | 问题数：{before.total_issues} | 得分：{before.ai_score}/100")

    transformed, changes = transform(text, patterns, aggressive=args.aggressive, doc_type=args.doc_type)
    after = detect(transformed, patterns, args.doc_type)

    print(f"\n处理后：")
    print(f"   AI概率：{after.ai_probability} | 问题数：{after.total_issues} | 得分：{after.ai_score}/100")

    print(f"\n{'='*60}")
    print(f"📊 改进效果")
    print(f"{'='*60}\n")

    issue_diff = before.total_issues - after.total_issues
    score_diff = before.ai_score - after.ai_score

    if issue_diff > 0:
        pct = (issue_diff / max(before.total_issues, 1)) * 100
        print(f"✓ 成功减少 {issue_diff} 个问题（{pct:.0f}% 改进）")
    elif issue_diff < 0:
        print(f"⚠️ 问题数增加了 {-issue_diff} 个")
    else:
        print(f"— 问题数无变化")

    if score_diff > 0:
        print(f"✓ AI得分降低了 {score_diff} 分")
    elif score_diff < 0:
        print(f"⚠️ AI得分上升了 {-score_diff} 分")

    if changes:
        print(f"\n共执行 {len(changes)} 项改动")

    if args.output:
        try:
            Path(args.output).write_text(transformed, encoding="utf-8")
            print(f"\n✅ 已保存至：{args.output}")
        except Exception as e:
            print(f"\n错误：写入文件失败 - {e}", file=sys.stderr)

    print()

if __name__ == "__main__":
    main()
