#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
check_structure.py — 段落结构检测（v8.2 规则单源化）
- 段首雷同：同一开头(前2字)占比 > 阈值 → WARNING
- 句长过匀：≥N句且变异系数 < 阈值 → WARNING
- 项目符号过多：占比 > 阈值 且 ≥N行 → WARNING
- 弱机制段落：≥X字但无动作词+对象词组合 → WARNING
- 连接词链条：同章≥N段出现相同连接词骨架 → WARNING（模板层 P0）
- 宏大叙事密度：密度 > 阈值 → WARNING（宣讲层 P1）
- 标签化拆解：'定位是/能力包括/价值是' 等低级拆解式表述 → WARNING（模板层 P1，v8.2 新增）
- 宣讲层文学化表达：文学因果链/政策口号/比喻评论/方案宣讲腔/铺陈连接 → WARNING（宣讲层 P0，v8.2.1 补齐）
- 段尾雷同：连续≥N段命中同一结尾骨架 → WARNING（模板层 P0，v8.2.1 补齐）
- 机械排比三连：××化/性/式/型 三连排比 ≥N 处 → WARNING（模板层 P1，v1.2.3 新增）
- 交叉引用断链：'见第X章/见X.Y节/图X-Y' 引用不存在的编号 → WARNING（模板层 P1，v1.2.3 新增）

规则来源：patterns.json → "check_structure" 分区（v8.2 规则单源化）。
下方硬编码仅作兜底默认。
"""
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
sys.path.insert(0, str(SCRIPT_DIR))
from file_reader import read_file
from pattern_utils import load_patterns

# ---- 兜底默认 ----
ACTION_WORDS = [
    "建立", "编制", "配置", "部署", "执行", "校验", "验证", "核查",
    "记录", "形成", "提交", "提供", "确认", "复核", "评审", "签字",
    "签署", "归档", "跟踪", "闭环", "验收", "移交", "监控", "巡检",
    "联调", "测试", "整改",
]
OBJECT_WORDS = [
    "系统", "平台", "模块", "接口", "流程", "策略", "配置", "日志",
    "台账", "记录", "报告", "清单", "材料", "证明材料", "证书",
    "文档", "纪要", "意见", "缺陷", "用例", "计划", "交付物",
    "验收", "资源池", "任务", "数据", "环境",
]
FRAME_CONNECTORS = ["围绕", "通过", "基于", "以", "为核心", "为抓手", "面向", "聚焦", "提供", "形成", "实现", "确保", "支撑", "保障"]
GRAND_NARRATIVE = [
    "时代背景", "时代浪潮", "时代发展", "核心使命", "使命担当",
    "根植于", "根植", "站在风口", "风口", "浪潮", "变革",
    "转型", "跃迁", "范式", "生态", "飞轮", "底座",
]
TAG_STYLE_LABELS = ["定位是", "能力包括", "价值是", "作用是", "主要包括以下", "具体包括以下"]
# 兜底默认：宣讲层文学化表达（子类 → 词组/正则）
LITERARY_EXPRESSIONS = {
    "文学因果链": ["破解这一困境的路径是", "其后果是", "由此产生的直接问题是", "导致.{0,20}导致"],
    "政策口号": ["范式转型", "正向飞轮", "生态惯性", "刚性底座", "自增长", "打开即用", "数量级提升", "跨越式发展"],
    "比喻评论": ["曲线被重置", "增长陡峭", "彻底改变", "质的跃迁"],
    "方案宣讲腔": ["本质是价值链", "最高形态", "本质上", "本质在于", "价值链重构", "知识密度", "最高水平"],
    "铺陈连接": ["可以概括为", "上述并非孤立"],
}
# 兜底默认：段尾雷同骨架（正则，锚定段落结尾）
ENDING_PATTERNS = {
    "为…提供…能力": "提供.{0,8}能力$",
    "确保…受控": "确保.{0,12}受控$",
    "形成…支撑": "形成.{0,8}支撑$",
    "支撑…建设": "支撑.{0,8}建设$",
    "实现…目标": "实现.{0,8}目标$",
}
# 兜底默认：机械排比三连正则（××化/××性/××式/××型，顿号/逗号分隔）
PARALLEL_PATTERNS = [
    r"[\u4e00-\u9fa5]{1,4}[化性式型][、，,][\u4e00-\u9fa5]{1,4}[化性式型][、，,][\u4e00-\u9fa5]{1,4}[化性式型]",
]
THRESHOLDS = {
    "paragraph_start_ratio": 1 / 3,
    "min_paragraphs": 6,
    "sentence_cv_limit": 0.30,
    "min_sentences": 10,
    "bullet_ratio_limit": 0.60,
    "min_bullet_lines": 10,
    "weak_paragraph_min_chars": 80,
    "frame_min_paragraphs": 2,
    "grand_density_limit": 1.0,
    "ending_consecutive_min": 2,
    "parallel_triad_min": 2,
}


def _patterns_of(sec: dict, key: str, fallback: list) -> list:
    """取分区内某键的词表；兼容 dict（含 description+patterns）与纯 list 两种形态。"""
    val = sec.get(key)
    if isinstance(val, dict):
        return val.get("patterns") or fallback
    if isinstance(val, list):
        return val or fallback
    return fallback


def cn_to_arabic(s: str):
    """中文/阿拉伯混合数字 → int（支持 1~99；解析失败返回 None）。"""
    if s.isdigit():
        return int(s)
    d = {"零": 0, "一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
         "六": 6, "七": 7, "八": 8, "九": 9}
    if s == "百":
        return 100
    if s == "十":
        return 10
    if s.startswith("十"):
        t = d.get(s[1:])
        return 10 + t if t is not None else None
    if "十" in s:
        head, _, tail = s.partition("十")
        h = d.get(head)
        t = d.get(tail) if tail else 0
        if h is None or t is None:
            return None
        return h * 10 + t
    return d.get(s)


def check_cross_references(text: str) -> list:
    """交叉引用断链检测（v1.2.3 新增）：'见第X章 / 见X.Y节 / 图X-Y / 表X-Y' 引用了不存在的编号标题。

    仅当文档中存在编号标题时才启用对应类别，避免无编号散文文档误报。
    """
    lines = text.splitlines()
    section_ids, chapter_ids, fig_ids, tbl_ids = set(), set(), set(), set()

    md_re = re.compile(r"^\s*#{1,6}\s+(\d{1,2}(?:\.\d{1,2}){0,3})")
    num_re = re.compile(r"^\s*(\d{1,2}(?:\.\d{1,2}){0,3})\s*(?:[、.．:：]|\s+[\u4e00-\u9fa5A-Za-z]|\s*$)")
    cn_re = re.compile(r"^\s*(?:第)?([0-9一二三四五六七八九十百]+)\s*[章篇]")
    cn_lead_re = re.compile(r"^\s*([一二三四五六七八九十百]+)[、.．]")
    figcap_re = re.compile(r"^\s*图\s*(\d+(?:[-.．]\d+)?)\s*[:：]")
    tblcap_re = re.compile(r"^\s*表\s*(\d+(?:[-.．]\d+)?)\s*[:：]")

    for ln in lines:
        s = ln.strip()
        m = md_re.match(s) or num_re.match(s)
        if m:
            sid = m.group(1)
            parts = sid.split(".")
            for k in range(1, len(parts) + 1):
                section_ids.add(".".join(parts[:k]))
        m = cn_re.match(s)
        if m:
            n = cn_to_arabic(m.group(1))
            if n is not None:
                chapter_ids.add(str(n))
                section_ids.add(str(n))
        m = cn_lead_re.match(s)
        if m:
            n = cn_to_arabic(m.group(1))
            if n is not None:
                section_ids.add(str(n))
        m = figcap_re.match(s)
        if m:
            fig_ids.add(m.group(1))
        m = tblcap_re.match(s)
        if m:
            tbl_ids.add(m.group(1))

    if not section_ids and not fig_ids and not tbl_ids:
        return []

    chap_ref = re.compile(r"(?:见|详见|参见|参照)\s*(?:第)?([0-9一二三四五六七八九十百]+)\s*([章节篇])")
    sec_ref = re.compile(r"(?:见|详见|参见|参照)\s*第?\s*([0-9]+(?:\.[0-9]+){1,3})\s*([章节])")
    fig_ref = re.compile(r"图\s*([0-9]+(?:[-.．][0-9]+)?)")
    tbl_ref = re.compile(r"表\s*([0-9]+(?:[-.．][0-9]+)?)")

    broken, seen = [], set()
    for ln_no, line in enumerate(lines, 1):
        for m in chap_ref.finditer(line):
            n = cn_to_arabic(m.group(1))
            if n is not None and str(n) not in section_ids:
                key = f"'第{m.group(1)}{m.group(2)}'(line {ln_no})"
                if key not in seen:
                    seen.add(key)
                    broken.append(key)
        for m in sec_ref.finditer(line):
            sid = m.group(1)
            if sid not in section_ids:
                key = f"'{sid}{m.group(2)}'(line {ln_no})"
                if key not in seen:
                    seen.add(key)
                    broken.append(key)
        if fig_ids:
            for m in fig_ref.finditer(line):
                if m.group(1) not in fig_ids:
                    key = f"'图{m.group(1)}'(line {ln_no})"
                    if key not in seen:
                        seen.add(key)
                        broken.append(key)
        if tbl_ids:
            for m in tbl_ref.finditer(line):
                if m.group(1) not in tbl_ids:
                    key = f"'表{m.group(1)}'(line {ln_no})"
                    if key not in seen:
                        seen.add(key)
                        broken.append(key)
    return [f"WARNING 交叉引用断链: {r} — 文档中未找到该编号标题，请核对或补充" for r in broken[:6]]


def load_rules() -> dict:
    """从 patterns.json 读取规则（单源），缺失回退兜底默认。"""
    patterns = load_patterns()
    sec = patterns.get("check_structure") or {}
    th = sec.get("thresholds") or {}
    return {
        "action_words": sec.get("action_words") or ACTION_WORDS,
        "object_words": sec.get("object_words") or OBJECT_WORDS,
        "frame_connectors": sec.get("frame_connectors") or FRAME_CONNECTORS,
        "grand_narrative": sec.get("grand_narrative") or GRAND_NARRATIVE,
        "tag_style_labels": sec.get("tag_style_labels") or TAG_STYLE_LABELS,
        "literary_expressions": sec.get("literary_expressions") or LITERARY_EXPRESSIONS,
        "ending_patterns": sec.get("ending_patterns") or ENDING_PATTERNS,
        "parallel_patterns": _patterns_of(sec, "parallel_patterns", PARALLEL_PATTERNS),
        "thresholds": {**THRESHOLDS, **th},
    }


def split_paragraphs(text: str) -> list:
    """按空行/换行分段"""
    paras = []
    for block in re.split(r"\n\s*\n", text):
        block = block.strip()
        if block:
            paras.append(block)
    return paras


def check_file(filepath: str, rules: dict) -> dict:
    text = read_file(filepath)
    paragraphs = split_paragraphs(text)
    warnings = []
    total_lines = text.count("\n") + 1
    th = rules["thresholds"]

    # 1. 段首雷同
    if len(paragraphs) >= th["min_paragraphs"]:
        starts = [p[:2] for p in paragraphs if len(p) >= 2]
        start_counts = Counter(starts)
        most_common, count = start_counts.most_common(1)[0] if start_counts else ("", 0)
        ratio = count / max(len(starts), 1)
        if ratio > th["paragraph_start_ratio"]:
            warnings.append(
                f"WARNING 段首雷同: '{most_common}' 开头 {count}/{len(starts)} 段 "
                f"(占比 {ratio:.0%} > {th['paragraph_start_ratio']:.0%})"
            )

    # 2. 句长均匀度
    sentences = [s for s in re.split(r"[。！？!?]", text) if len(s.strip()) > 10]
    if len(sentences) >= th["min_sentences"]:
        lengths = [len(s) for s in sentences]
        mean = statistics.mean(lengths)
        std = statistics.stdev(lengths) if len(lengths) > 1 else 0
        cv = std / mean if mean > 0 else 0
        if cv < th["sentence_cv_limit"]:
            warnings.append(
                f"WARNING 句长过于均匀: 变异系数 {cv:.2f} (<{th['sentence_cv_limit']})，"
                f"共 {len(sentences)} 句"
            )

    # 3. 项目符号过多
    bullet_lines = 0
    for line in text.splitlines():
        line = line.strip()
        if re.match(r"^[-*•·]\s", line) or re.match(r"^\d+[.、)]\s", line):
            bullet_lines += 1
    bullet_ratio = bullet_lines / max(total_lines, 1)
    if bullet_lines >= th["min_bullet_lines"] and bullet_ratio > th["bullet_ratio_limit"]:
        warnings.append(
            f"WARNING 正文偏提纲化: 项目符号 {bullet_lines}/{total_lines} 行 "
            f"(占比 {bullet_ratio:.0%} > {th['bullet_ratio_limit']:.0%})"
        )

    # 4. 弱机制段落（长段落无动作词+对象词）
    weak_paras = []
    for i, para in enumerate(paragraphs):
        if len(para) < th["weak_paragraph_min_chars"]:
            continue
        has_action = any(w in para for w in rules["action_words"])
        has_object = any(w in para for w in rules["object_words"])
        if not (has_action and has_object):
            weak_paras.append(i + 1)
    if weak_paras:
        preview = ", ".join(str(x) for x in weak_paras[:10])
        warnings.append(
            f"WARNING 弱机制段落 {len(weak_paras)} 个 (第{preview}段): "
            f"≥{th['weak_paragraph_min_chars']}字但无动作词+对象词组合"
        )

    # 5. 连接词链条（模板层 P0）
    connector_hits = {}
    for i, para in enumerate(paragraphs):
        found = [c for c in rules["frame_connectors"] if c in para]
        if len(found) >= 3:  # 一段出现≥3个连接词
            sig = tuple(found[:5])  # 取前5个作为签名
            connector_hits.setdefault(sig, []).append(i + 1)

    for sig, lines in connector_hits.items():
        if len(lines) >= th["frame_min_paragraphs"]:
            sig_str = "→".join(sig)
            warnings.append(
                f"WARNING 模板层连接词链条: '{sig_str}' 出现在 {len(lines)} 段 "
                f"(第{', '.join(str(x) for x in lines[:5])}段) — 模板腔风险"
            )

    # 6. 宏大叙事密度（宣讲层 P1）
    grand_count = sum(len(re.findall(re.escape(w), text)) for w in rules["grand_narrative"])
    grand_density = grand_count / max(len(text) / 1000, 1)
    if grand_density > th["grand_density_limit"]:
        warnings.append(
            f"WARNING 宣讲层宏大叙事密度 {grand_density:.1f}/千字 "
            f"(>{th['grand_density_limit']})，共 {grand_count} 次 — 文学化宣讲腔"
        )

    # 7. 标签化拆解（模板层 P1，v8.2 新增落地）
    tag_hits = []
    for label in rules["tag_style_labels"]:
        for m in re.finditer(re.escape(label), text):
            line = text[:m.start()].count("\n") + 1
            tag_hits.append(f"{label}(line {line})")
    if tag_hits:
        warnings.append(
            f"WARNING 模板层标签化拆解: {'、'.join(tag_hits[:8])} — "
            f"低级拆解式表述，建议用『机制+结果』呈现而非贴标签"
        )

    # 8. 宣讲层文学化表达（P0，v8.2.1 补齐）
    lit_hits = []
    for subcat, pats in rules["literary_expressions"].items():
        if not isinstance(pats, list):  # 跳过 description 等非词表键
            continue
        for pat in pats:
            try:
                rx = re.compile(pat)
            except re.error:
                rx = re.compile(re.escape(pat))
            for m in rx.finditer(text):
                line = text[:m.start()].count("\n") + 1
                lit_hits.append(f"{subcat}:{m.group()}(line {line})")
    if lit_hits:
        warnings.append(
            f"WARNING 宣讲层文学化表达(P0，需人工确认): {'、'.join(lit_hits[:8])} — "
            f"宣讲腔/口号化表述，建议改为具体机制与事实"
        )

    # 9. 段尾雷同（模板层 P0，v8.2.1 补齐）— 连续≥N段命中同一结尾骨架
    end_rx = {name: re.compile(pat) for name, pat in rules["ending_patterns"].items()
              if isinstance(pat, str) and name != "description"}
    end_min = th["ending_consecutive_min"]
    consecutive = 0
    last_name = None
    end_runs = []
    for i, para in enumerate(paragraphs):
        stripped = para.rstrip("。！？!?；;，、 \n\t")
        hit_name = next((n for n, rx in end_rx.items() if rx.search(stripped)), None)
        if hit_name:
            if hit_name == last_name:
                consecutive += 1
            else:
                consecutive = 1
                last_name = hit_name
            if consecutive == end_min:
                end_runs.append((hit_name, i + 1))
        else:
            consecutive = 0
            last_name = None
    for name, para_no in end_runs:
        warnings.append(
            f"WARNING 模板层段尾雷同: 结尾骨架『{name}』连续出现≥{end_min}段(第{para_no}段起) — "
            f"同一骨架连续收尾是模板腔特征"
        )

    # 10. 机械排比三连（模板层 P1，v1.2.3 新增）
    parallel_hits = []
    for pat in rules["parallel_patterns"]:
        try:
            rx = re.compile(pat)
        except re.error:
            rx = re.compile(re.escape(pat))
        for m in rx.finditer(text):
            line = text[:m.start()].count("\n") + 1
            parallel_hits.append(f"{m.group()}(line {line})")
    if len(parallel_hits) >= th["parallel_triad_min"]:
        preview = "、".join(parallel_hits[:6])
        warnings.append(
            f"WARNING 机械排比三连(≥{th['parallel_triad_min']}处): {preview} — "
            f"××化/性/式/型三连排比是 AI 句式，若为真实并列指标可忽略"
        )

    # 11. 交叉引用断链（模板层 P1，v1.2.3 新增）
    warnings.extend(check_cross_references(text))

    return {
        "file": filepath,
        "paragraph_count": len(paragraphs),
        "warnings": warnings,
        "status": "WARNING" if warnings else "PASS",
    }


def main():
    if len(sys.argv) < 2:
        print("用法: python3 check_structure.py <file>")
        sys.exit(1)

    filepath = sys.argv[1]
    rules = load_rules()
    result = check_file(filepath, rules)

    print(f"\n=== check_structure.py ===")
    print(f"文件: {result['file']}")
    print(f"段落数: {result['paragraph_count']}")

    for w in result["warnings"]:
        print(f"  {w}")

    if result["warnings"]:
        print(f"\n结果: WARNING — 有 {len(result['warnings'])} 项需结合招标上下文判断")
        sys.exit(1)
    else:
        print(f"\n结果: PASS — 结构正常")
        sys.exit(0)


if __name__ == "__main__":
    main()
