#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
run_checks.py — 六层检测统一编排器（v8.1.3 整合，解决「检测流程割裂」）

黑盒运行 detect.py + 6 个 check_*.py，汇总六层统一报告。
符合 skill 既定纪律：校验脚本黑盒运行，禁止读源码。

用法：
  单文件：  python3 run_checks.py <file> [--doc-type technical]
  多文件：  python3 run_checks.py 文件1 文件2 ...   （自动含跨章重复检测）

doc-type 取值：technical | implementation | company | team | service | general
"""
import sys
import subprocess
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent

# 单文件校验脚本（对应模板/数据/一致/词汇扩展层）
CHECK_SCRIPTS = [
    "check_forbidden.py",   # 词汇扩展：禁用表达（元叙述/AI连接词/空泛响应/自问自答/礼貌AI腔 → FAIL）
    "check_density.py",     # 词汇扩展：套话/"将"字/名词化/"进行"冗余/破折号密度
    "check_structure.py",   # 模板层：段首雷同/句长过匀/项目符号过多/弱机制段落/连接词链条/宏大叙事
    "check_data.py",        # 数据层：无来源数字/完美整数/资质无证明/"某"字案例/自问自答
    "check_consistency.py", # 一致层：结构均匀性/前后矛盾/人类特征缺失/过度呼应
]


def run(py_name: str, args: list) -> tuple:
    """黑盒运行一个脚本，返回 (returncode, stdout)。"""
    cmd = [sys.executable, str(SCRIPT_DIR / py_name), *args]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    except Exception as e:
        return 1, f"[运行失败] {py_name}: {e}"
    out = (r.stdout or "").strip()
    if r.stderr and r.returncode != 0:
        out += f"\n[stderr] {r.stderr.strip()}"
    return r.returncode, out


def main():
    raw = sys.argv[1:]
    if not raw or raw[0] in ("-h", "--help"):
        print(__doc__)
        sys.exit(1)

    doc_type = "general"
    if "--doc-type" in raw:
        i = raw.index("--doc-type")
        doc_type = raw[i + 1] if i + 1 < len(raw) else "general"
        raw = raw[:i] + raw[i + 2:]
    files = raw
    if not files:
        print("错误：未提供任何文件。用法见 -h")
        sys.exit(1)

    print("=" * 64)
    print("🔍 投标文件去AI味 · 六层统一检测报告")
    print(f"文档类型: {doc_type}  |  文件数: {len(files)}")
    print("=" * 64)

    overall_fail = False
    for f in files:
        print(f"\n{'#' * 64}\n# 文件: {f}\n{'#' * 64}")
        # ① 主检测：词汇层 + 内容层
        rc, out = run("detect.py", [f, "-t", doc_type])
        print(out)
        if rc != 0:
            overall_fail = True
        # ②③④⑤⑥ 五个单文件校验脚本
        for ck in CHECK_SCRIPTS:
            rc, out = run(ck, [f])
            print(out)
            if rc == 2:  # check 脚本 FAIL 退出码为 2
                overall_fail = True

    # 跨章重复（多文件时）
    if len(files) > 1:
        print(f"\n{'#' * 64}\n# 跨章重复检测（{len(files)} 个文件）\n{'#' * 64}")
        rc, out = run("check_cross_chapter.py", files)
        print(out)
        if rc == 2:
            overall_fail = True

    print("\n" + "=" * 64)
    print("汇总: " + ("❌ FAIL — 存在必须修复项（见上方明细）" if overall_fail
                      else "✅ PASS / WARNING — 无强制失败项，WARNING 结合招标上下文判断"))
    print("=" * 64)
    sys.exit(2 if overall_fail else 0)


if __name__ == "__main__":
    main()
