#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
check_data.py — 数据层检测（v8.2 规则单源化）
- 礼貌性 AI 腔（P0 → FAIL）
- 自问自答句式（P0 → FAIL）
- 无来源数字（P1 → WARNING）
- 完美整数倾向（P1 → WARNING）
- 资质无证明（P1 → WARNING）
- "某"字头编造案例（P2 → WARNING）
- "将"字承诺密度（P1 → WARNING）
- 周期与工作量不匹配（P2 → WARNING，v8.2 新增落地）
- 人员配置不合理（P2 → WARNING，v8.2.1 补齐）

规则来源：patterns.json → "check_data" 分区（v8.2 规则单源化）。
下方硬编码仅作兜底默认。
"""
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
sys.path.insert(0, str(SCRIPT_DIR))
from file_reader import read_file
from pattern_utils import load_patterns

# ---- 兜底默认 ----
NUMBER_UNIT_RE = r"\d+(?:\.\d+)?\s*(?:天|日|小时|分钟|人|名|个工作日|%|％|GB|TB|核|台|套|次|年|万|亿|条|QPS|并发)"
CERT_KEYWORDS = [
    "CMMI", "ISO", "专利", "软著", "著作权", "认证", "资质",
    "获奖", "荣誉", "甲级", "乙级", "一级", "二级",
]
CERT_PROOF = ["证明材料", "见附件", "详见", "见证书", "见资质", "附证明"]
POLITE_AI = [
    "竭诚为您服务", "竭诚服务", "随时联系我们", "随时联系您",
    "深感荣幸", "感谢您的信任与支持", "感谢您的信任", "您的信任",
    "乐意为您效劳", "恭候您的", "期待您的",
]
SELF_QA_RE = r"[？?]\s*(?:通过|基于|采用|借助|利用|依托)"
JIANG_VERBS = ["建立", "实现", "提供", "完成", "开展", "构建", "打造", "建设", "形成", "确保"]
MOU_RE = r"某[大型知名优秀领先]{0,3}[企业公司集团银行医院学校机构]"
WORKLOAD_HEURISTICS = [
    {"name": "月数×人天", "pattern": r"(\d+)\s*个月.*?(\d+)\s*人天"},
    {"name": "人天×月数", "pattern": r"(\d+)\s*人天.*?(\d+)\s*个月"},
]
STAFFING_HEURISTICS = [
    {"name": "模块数×专家人数", "pattern": r"(\d+)\s*个模块.*?(?:专家|专职团队|团队).*?(\d+)\s*人"},
    {"name": "人数×模块数", "pattern": r"(\d+)\s*人(?:的)?(?:专家|专职团队|团队).*?(\d+)\s*个模块"},
]
THRESHOLDS = {
    "jiang_density_limit": 2.0,
    "perfect_int_ratio": 0.6,
    "perfect_int_min": 5,
    "workload_ratio_limit": 200,
    "staffing_ratio_limit": 8,
}


def load_rules() -> dict:
    """从 patterns.json 读取规则（单源），缺失回退兜底默认。"""
    patterns = load_patterns()
    sec = patterns.get("check_data") or {}
    th = sec.get("thresholds") or {}
    mou = sec.get("mou_heuristics") or {}
    return {
        "number_unit_regex": sec.get("number_unit_regex") or NUMBER_UNIT_RE,
        "cert_keywords": sec.get("cert_keywords") or CERT_KEYWORDS,
        "cert_proof": sec.get("cert_proof") or CERT_PROOF,
        "polite_ai": sec.get("polite_ai") or POLITE_AI,
        "self_qa_regex": sec.get("self_qa_regex") or SELF_QA_RE,
        "jiang_verbs": sec.get("jiang_verbs") or JIANG_VERBS,
        "mou_regex": mou.get("pattern") or MOU_RE,
        "workload_heuristics": sec.get("workload_heuristics") or WORKLOAD_HEURISTICS,
        "staffing_heuristics": sec.get("staffing_heuristics") or STAFFING_HEURISTICS,
        "thresholds": {**THRESHOLDS, **th},
    }


def check_file(filepath: str, rules: dict) -> dict:
    text = read_file(filepath)
    char_count = len(text)
    char_per_1k = max(char_count / 1000, 1)
    th = rules["thresholds"]

    fails = []
    warnings = []

    # 1. 礼貌性 AI 腔（P0 → FAIL）
    for phrase in rules["polite_ai"]:
        for m in re.finditer(re.escape(phrase), text):
            line = text[:m.start()].count("\n") + 1
            fails.append(f"FAIL [line {line}] 礼貌性AI腔: '{phrase}'")

    # 2. 自问自答句式（P0 → FAIL）
    for m in re.finditer(rules["self_qa_regex"], text):
        line = text[:m.start()].count("\n") + 1
        snippet = text[max(0, m.start() - 15):m.end() + 10].replace("\n", " ")
        fails.append(f"FAIL [line {line}] 自问自答句式: '…{snippet}…'")

    # 3. 无来源数字（P1 → WARNING）
    numbers = []
    for m in re.finditer(rules["number_unit_regex"], text):
        num = m.group()
        if num not in numbers:
            numbers.append(num)
    if numbers:
        preview = "、".join(numbers[:8])
        warnings.append(
            f"WARNING 无来源数字 {len(numbers)} 个: {preview}… "
            f"（需与招标原文/公司资料核对来源，数据层不自动删除）"
        )

    # 4. 完美整数倾向（P1 → WARNING）
    int_nums = re.findall(r"\d+(?:\.\d+)?", text)
    if int_nums:
        perfect = [n for n in int_nums if n.endswith("0") or n.endswith(".0")]
        ratio = len(perfect) / len(int_nums)
        if ratio > th["perfect_int_ratio"] and len(int_nums) >= th["perfect_int_min"]:
            warnings.append(
                f"WARNING 完美整数倾向: {len(perfect)}/{len(int_nums)} 个数字以0结尾 "
                f"(占比 {ratio:.0%} > {th['perfect_int_ratio']:.0%})，人工写作常含非整数"
            )

    # 5. 资质无证明（P1 → WARNING）
    cert_hits = []
    for kw in rules["cert_keywords"]:
        for m in re.finditer(re.escape(kw), text):
            context = text[max(0, m.start() - 100):m.end() + 100]
            if not any(p in context for p in rules["cert_proof"]):
                line = text[:m.start()].count("\n") + 1
                cert_hits.append(f"{kw}(line {line})")
                break
    if cert_hits:
        warnings.append(
            f"WARNING 资质无证明: {', '.join(cert_hits[:6])} "
            f"（正文无'证明材料/见附件'，建议补充或改为『按投标文件提供证明材料』）"
        )

    # 6. "某"字头编造案例（P2）
    mou_hits = re.findall(rules["mou_regex"], text)
    if mou_hits:
        warnings.append(f"WARNING 编造案例嫌疑: {', '.join(set(mou_hits[:5]))}（建议具名或标注真实来源）")

    # 7. "将"字承诺密度（P1 → WARNING）
    jiang_re = re.compile(r"将(?:" + "|".join(re.escape(v) for v in rules["jiang_verbs"]) + r")")
    jiang_count = len(jiang_re.findall(text))
    jiang_density = jiang_count / char_per_1k
    if jiang_density > th["jiang_density_limit"]:
        warnings.append(
            f"WARNING '将'字承诺密度 {jiang_density:.1f}/千字 (> {th['jiang_density_limit']})，"
            f"共 {jiang_count} 次，AI 全用将来时，人工混用现在时/完成时"
        )

    # 8. 周期与工作量不匹配（P2 → WARNING，v8.2 新增）
    for h in rules["workload_heuristics"]:
        for m in re.finditer(h["pattern"], text):
            months, man_days = m.group(1), m.group(2)
            line = text[:m.start()].count("\n") + 1
            try:
                months_i, man_days_i = int(months), int(man_days)
            except ValueError:
                continue
            ratio = man_days_i / months_i if months_i > 0 else 0
            if ratio > th["workload_ratio_limit"]:
                warnings.append(
                    f"WARNING 周期与工作量不匹配(line {line}): {months_i}个月投入{man_days_i}人天"
                    f"（约{ratio:.0f}人天/月，疑似不合理，请人工核实）"
                )

    # 9. 人员配置不合理（P2，v8.2.1 补齐）— 模块数 vs 专家人数比值过大
    for h in rules["staffing_heuristics"]:
        for m in re.finditer(h["pattern"], text):
            a, b = m.group(1), m.group(2)
            line = text[:m.start()].count("\n") + 1
            try:
                a_i, b_i = int(a), int(b)
            except ValueError:
                continue
            # 两种模式统一按 人数/模块数 计算
            if h["name"].startswith("模块数"):
                people, modules = b_i, a_i
            else:
                people, modules = a_i, b_i
            if modules <= 0:
                continue
            ratio = people / modules
            if ratio > th["staffing_ratio_limit"]:
                warnings.append(
                    f"WARNING 人员配置疑似不合理(line {line}): {modules}个模块投入{people}人"
                    f"（约{ratio:.0f}人/模块 > {th['staffing_ratio_limit']}，小项目配大团队，请人工核实）"
                )

    return {
        "file": filepath,
        "char_count": char_count,
        "fails": fails,
        "warnings": warnings,
        "status": "FAIL" if fails else ("WARNING" if warnings else "PASS"),
    }


def main():
    if len(sys.argv) < 2:
        print("用法: python3 check_data.py <file>")
        sys.exit(1)

    filepath = sys.argv[1]
    rules = load_rules()
    result = check_file(filepath, rules)

    print(f"\n=== check_data.py (数据层 v8.2) ===")
    print(f"文件: {result['file']}")
    print(f"字数: {result['char_count']}")

    for f in result["fails"]:
        print(f"  {f}")
    for w in result["warnings"]:
        print(f"  {w}")

    if result["status"] == "FAIL":
        print(f"\n结果: FAIL — 必须修复 {len(result['fails'])} 处")
        sys.exit(2)
    elif result["status"] == "WARNING":
        print(f"\n结果: WARNING — 有 {len(result['warnings'])} 项需结合招标上下文判断")
        sys.exit(1)
    else:
        print(f"\n结果: PASS — 数据层无异常")
        sys.exit(0)


if __name__ == "__main__":
    main()
