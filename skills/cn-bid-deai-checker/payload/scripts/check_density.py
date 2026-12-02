#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
check_density.py — 词汇密度检测（v8.2 规则单源化）
- 套话密度 > 阈值 → WARNING
- 机制词同词 ≥N次 且 密度 > 阈值 → WARNING（新模板腔风险）
- "将"字承诺密度 > 阈值 → WARNING
- "性"字名词化密度 > 阈值 → WARNING（排除白名单）
- "进行"冗余动词密度 > 阈值 → WARNING
- 破折号密度 > 阈值 → WARNING
- 四字格/公文套话堆砌密度 > 阈值 → WARNING（v1.2.3 新增）
- 括号夹注密度 > 阈值 → WARNING（v1.2.3 新增）
- 段首连接词占比 > 阈值 → WARNING（v1.2.3 新增）
- 空话段：≥N字但无数字/专名的长段 ≥M个 → WARNING（v1.2.3 新增）

规则来源：patterns.json → "check_density" 分区（v8.2 规则单源化）。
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
CLICHE_PATTERNS = [
    "高度重视", "充分理解", "全面保障", "全面测评", "有力支撑",
    "显著提升", "持续优化", "确保", "全流程", "全周期", "全方位",
    "科学规范", "高效稳定", "先进可靠", "高质量", "深层次",
]
MECHANISM_WORDS = [
    "台账", "闭环", "留痕", "复核", "验收口径",
    "专题会议", "签字确认", "可追溯",
]
JIANG_VERBS = ["建立", "实现", "提供", "完成", "开展", "构建", "打造", "建设", "形成", "确保"]
JINXING_VERBS = ["优化", "分析", "部署", "测试", "验证", "检查", "评估", "管理", "处理", "监控", "调整", "升级", "维护"]
XING_WHITELIST = {
    "可行性", "可操作性", "操作性", "兼容性", "扩展性", "稳定性",
    "可靠性", "安全性", "可用性", "法律效力", "约束性", "强制性",
    "规范性", "标准性", "完整性", "一致性", "准确性", "有效性",
    "及时性", "可追溯性", "可审计性", "可维护性", "可扩展性",
}
# 公文/宣讲四字格（高密度连用是 AI/模板腔特征）
FOUR_CHAR_IDIOMS = [
    "多措并举", "精准发力", "统筹推进", "扎实推进", "稳步推进", "纵深推进",
    "走深走实", "见行见效", "提质增效", "落地见效", "常态长效", "久久为功",
    "善作善成", "抓铁有痕", "踏石留印", "同频共振", "赋能增效", "保驾护航",
    "行稳致远", "蹄疾步稳", "精准施策", "靶向发力", "量质齐升", "高位推动",
    "高位谋划", "强基固本", "立柱架梁", "破立并举", "固本培元", "守正创新",
    "砥砺前行", "踔厉奋发", "笃行不怠", "奋楫扬帆", "乘风破浪", "攻坚克难",
    "爬坡过坎", "增色添彩", "多点开花", "深度融合", "协同联动", "共建共享",
]
# 段首连接词家族
PARAGRAPH_START_CONNECTORS = [
    "同时", "此外", "另外", "其次", "再次", "然后", "最后",
    "总之", "综上", "综上所述", "因此", "因而", "然而",
    "与此同时", "不仅如此", "由此可见",
]
THRESHOLDS = {
    "cliche_density_limit": 2.0,
    "mechanism_count_limit": 4,
    "mechanism_density_limit": 0.8,
    "jiang_density_limit": 2.0,
    "xing_density_limit": 1.5,
    "jinxing_density_limit": 1.0,
    "dash_density_limit": 3.0,
    "four_char_density_limit": 1.5,
    "paren_density_limit": 3.0,
    "para_connector_ratio": 0.3,
    "para_connector_min_paragraphs": 6,
    "empty_para_chars": 80,
    "empty_para_min": 3,
}


def _patterns_of(sec: dict, key: str, fallback: list) -> list:
    """取分区内某键的词表；兼容 dict（含 description+patterns）与纯 list 两种形态。"""
    val = sec.get(key)
    if isinstance(val, dict):
        return val.get("patterns") or fallback
    if isinstance(val, list):
        return val or fallback
    return fallback


def split_paragraphs(text: str) -> list:
    """按空行分段（与 check_structure 一致）。"""
    return [b.strip() for b in re.split(r"\n\s*\n", text) if b.strip()]


def load_rules() -> dict:
    """从 patterns.json 读取规则（单源），缺失回退兜底默认。"""
    patterns = load_patterns()
    sec = patterns.get("check_density") or {}
    th = sec.get("thresholds") or {}
    return {
        "cliche_patterns": sec.get("cliche_patterns") or CLICHE_PATTERNS,
        "mechanism_words": sec.get("mechanism_words") or MECHANISM_WORDS,
        "jiang_verbs": sec.get("jiang_verbs") or JIANG_VERBS,
        "jinxing_verbs": sec.get("jinxing_verbs") or JINXING_VERBS,
        "xing_whitelist": set(sec.get("xing_whitelist") or XING_WHITELIST),
        "four_char_idioms": _patterns_of(sec, "four_char_idioms", FOUR_CHAR_IDIOMS),
        "paragraph_start_connectors": _patterns_of(sec, "paragraph_start_connectors", PARAGRAPH_START_CONNECTORS),
        "thresholds": {**THRESHOLDS, **th},
    }


def check_file(filepath: str, rules: dict) -> dict:
    text = read_file(filepath)
    char_count = len(text)
    char_per_1k = max(char_count / 1000, 1)
    th = rules["thresholds"]

    warnings = []

    # 套话密度
    cliche_count = 0
    for pattern in rules["cliche_patterns"]:
        cliche_count += len(re.findall(pattern, text))
    cliche_density = cliche_count / char_per_1k
    if cliche_density > th["cliche_density_limit"]:
        warnings.append(
            f"WARNING 套话密度 {cliche_density:.1f}/千字 "
            f"(>{th['cliche_density_limit']})，共 {cliche_count} 次"
        )

    # 机制词复用
    for word in rules["mechanism_words"]:
        count = len(re.findall(word, text))
        density = count / char_per_1k
        if count >= th["mechanism_count_limit"] and density > th["mechanism_density_limit"]:
            warnings.append(
                f"WARNING 机制词 '{word}' 出现 {count} 次，密度 {density:.2f}/千字 "
                f"(≥{th['mechanism_count_limit']}次且>{th['mechanism_density_limit']}/千字) — 新模板腔风险"
            )

    # "将"字承诺密度
    jiang_re = re.compile(r"将(?:" + "|".join(re.escape(v) for v in rules["jiang_verbs"]) + r")")
    jiang_count = len(jiang_re.findall(text))
    jiang_density = jiang_count / char_per_1k
    if jiang_density > th["jiang_density_limit"]:
        warnings.append(
            f"WARNING '将'字承诺密度 {jiang_density:.1f}/千字 (> {th['jiang_density_limit']})，"
            f"共 {jiang_count} 次，AI 全用将来时，人工混用现在时/完成时"
        )

    # 名词化堆砌（"性"字结尾）— 排除白名单
    xing_all = re.findall(r"[\u4e00-\u9fa5]{2,}性", text)
    xing_filtered = [w for w in xing_all if w not in rules["xing_whitelist"]]
    xing_count = len(xing_filtered)
    xing_density = xing_count / char_per_1k
    if xing_density > th["xing_density_limit"]:
        preview = "、".join(xing_filtered[:8])
        warnings.append(
            f"WARNING 名词化堆砌密度 {xing_density:.1f}/千字 (> {th['xing_density_limit']})，"
            f"共 {xing_count} 次（排除标准用语后），建议改为动词表达（先进性→提高先进性）。"
            f"命中词：{preview}…"
        )

    # "进行"冗余动词
    jinxing_re = re.compile(r"进行(?:" + "|".join(re.escape(v) for v in rules["jinxing_verbs"]) + r")")
    jinxing_count = len(jinxing_re.findall(text))
    jinxing_density = jinxing_count / char_per_1k
    if jinxing_density > th["jinxing_density_limit"]:
        warnings.append(
            f"WARNING '进行'冗余动词密度 {jinxing_density:.1f}/千字 (> {th['jinxing_density_limit']})，"
            f"共 {jinxing_count} 次，建议直接写动词（进行分析→分析）"
        )

    # 破折号密度
    dash_count = text.count("——") + text.count("--")
    dash_density = dash_count / char_per_1k
    if dash_density > th["dash_density_limit"]:
        warnings.append(
            f"WARNING 破折号密度 {dash_density:.1f}/千字 (> {th['dash_density_limit']})，"
            f"共 {dash_count} 次，过度使用破折号是 AI 腔特征"
        )

    # 四字格/公文套话堆砌（v1.2.3 新增）
    four_hits = {}
    four_count = 0
    for word in rules["four_char_idioms"]:
        c = len(re.findall(word, text))
        if c:
            four_count += c
            four_hits[word] = c
    four_density = four_count / char_per_1k
    if four_density > th["four_char_density_limit"]:
        preview = "、".join(f"{w}×{c}" for w, c in sorted(four_hits.items(), key=lambda kv: -kv[1])[:8])
        warnings.append(
            f"WARNING 四字格堆砌密度 {four_density:.1f}/千字 (> {th['four_char_density_limit']})，"
            f"共 {four_count} 次 — 公文/宣讲套话连用是模板腔特征。命中：{preview}"
        )

    # 括号夹注密度（v1.2.3 新增）
    paren_count = len(re.findall(r"（[^（）]{1,40}）", text)) + len(re.findall(r"\([^()]{1,40}\)", text))
    paren_density = paren_count / char_per_1k
    if paren_density > th["paren_density_limit"]:
        warnings.append(
            f"WARNING 括号夹注密度 {paren_density:.1f}/千字 (> {th['paren_density_limit']})，"
            f"共 {paren_count} 处 — 括号补注过密是 AI 堆料特征，建议并入正文"
        )

    # 段首连接词占比（v1.2.3 新增）
    paras = split_paragraphs(text)
    if len(paras) >= th["para_connector_min_paragraphs"]:
        conn_hits = sum(1 for p in paras
                        if any(p.startswith(w) for w in rules["paragraph_start_connectors"]))
        conn_ratio = conn_hits / len(paras)
        if conn_ratio > th["para_connector_ratio"]:
            warnings.append(
                f"WARNING 段首连接词占比 {conn_ratio:.0%} ({conn_hits}/{len(paras)}段 > "
                f"{th['para_connector_ratio']:.0%}) — 段段以'同时/此外/综上'开头是机械衔接，真人段首多样"
            )

    # 空话段（v1.2.3 新增）：≥N字但无数字/专名/引用的长段落
    empty_paras = []
    for i, p in enumerate(paras, 1):
        if len(p) < th["empty_para_chars"]:
            continue
        has_num = bool(re.search(r"\d", p))
        has_named = bool(re.search(r"[“”\u2018\u2019《》「」【】（）(]", p))
        if not has_num and not has_named:
            empty_paras.append(i)
    if len(empty_paras) >= th["empty_para_min"]:
        preview = ", ".join(str(x) for x in empty_paras[:10])
        warnings.append(
            f"WARNING 空话段 {len(empty_paras)} 个 (第{preview}段): ≥{th['empty_para_chars']}字但无数字/专名 "
            f"— 全是'正确废话'，建议补具体指标与事实"
        )

    return {
        "file": filepath,
        "char_count": char_count,
        "cliche_count": cliche_count,
        "cliche_density": round(cliche_density, 2),
        "jiang_count": jiang_count,
        "jiang_density": round(jiang_density, 1),
        "xing_count": xing_count,
        "xing_density": round(xing_density, 1),
        "jinxing_count": jinxing_count,
        "jinxing_density": round(jinxing_density, 1),
        "dash_count": dash_count,
        "dash_density": round(dash_density, 1),
        "warnings": warnings,
        "status": "WARNING" if warnings else "PASS",
    }


def main():
    if len(sys.argv) < 2:
        print("用法: python3 check_density.py <file>")
        sys.exit(1)

    filepath = sys.argv[1]
    rules = load_rules()
    result = check_file(filepath, rules)

    print(f"\n=== check_density.py ===")
    print(f"文件: {result['file']}")
    print(f"字数: {result['char_count']}")
    print(f"套话: {result['cliche_count']} 次 (密度 {result['cliche_density']}/千字)")

    print(f"  '将'字: {result['jiang_count']} 次 (密度 {result['jiang_density']}/千字)")
    print(f"  '性'字名词化: {result['xing_count']} 次 (密度 {result['xing_density']}/千字)")
    print(f"  '进行'冗余: {result['jinxing_count']} 次 (密度 {result['jinxing_density']}/千字)")
    print(f"  破折号: {result['dash_count']} 次 (密度 {result['dash_density']}/千字)")
    for w in result["warnings"]:
        print(f"  {w}")

    if result["warnings"]:
        print(f"\n结果: WARNING — 有 {len(result['warnings'])} 项需结合招标上下文判断")
        sys.exit(1)
    else:
        print(f"\n结果: PASS — 密度正常")
        sys.exit(0)


if __name__ == "__main__":
    main()
