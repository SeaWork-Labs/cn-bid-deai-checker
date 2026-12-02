#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
docx_rewrite.py — docx 保留格式改写（v8.2 新增）

三段式工作流（🔴 先检测 → 客户确认 → 再改写）：
  1) scan    : 解析 docx → 生成「AI味清单」
               （findings.json 结构化数据 + AI味清单.html 客户可读报告 + selection.example.json 示例勾选）
  2) 客户勾选 : 客户查看清单后回复编号 / 全改 / 只改P0（或直接编辑 selection.json）
  3) apply   : 只改勾选项，保留原格式（字体/加粗/表格/样式）输出新 docx + 改动记录

用法：
  python docx_rewrite.py scan <input.docx> [--doc-type technical] [--out-dir DIR]
  python docx_rewrite.py apply <input.docx> --selection selection.json [-o output.docx]
  python docx_rewrite.py apply <input.docx> --select-all  [-o output.docx]   # 全改（仅自动可改项）
  python docx_rewrite.py apply <input.docx> --select-p0   [-o output.docx]   # 只改 P0
  python docx_rewrite.py apply <input.docx> --select-none [-o output.docx]   # 不改（仅走流程校验）

依赖：纯标准库（zipfile + xml.etree），无第三方依赖。
"""
import argparse
import json
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

SCRIPT_DIR = Path(__file__).parent
sys.path.insert(0, str(SCRIPT_DIR))

from pattern_utils import load_patterns  # noqa: E402
from file_reader import read_docx_file  # noqa: E402

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W = f"{{{W_NS}}}"

# ---------------------------------------------------------------
# 分类元数据：层 / 严重级别 / 自动处理方式
# fix_type: delete=自动删除  replace=自动替换  manual=人工改写（不自动）
# ---------------------------------------------------------------
CATEGORY_META = {
    # 词汇层 — 严重（P0，直接暴露AI）
    "citation_bugs":       {"layer": "词汇层", "severity": "P0", "fix_type": "delete", "cn": "AI引用标记"},
    "chatbot_artifacts":   {"layer": "词汇层", "severity": "P0", "fix_type": "delete", "cn": "机器人对话残留"},
    "knowledge_cutoff":    {"layer": "词汇层", "severity": "P0", "fix_type": "delete", "cn": "知识截止声明"},
    "markdown_artifacts":  {"layer": "词汇层", "severity": "P0", "fix_type": "delete", "cn": "Markdown残留"},
    "meta_narrative":      {"layer": "词汇层", "severity": "P0", "fix_type": "delete", "cn": "元叙述（解释写作过程）"},
    "self_qa":             {"layer": "词汇层", "severity": "P0", "fix_type": "delete", "cn": "自问自答句式"},
    "polite_ai":           {"layer": "词汇层", "severity": "P0", "fix_type": "delete", "cn": "礼貌性AI腔"},
    # 词汇层 — 警告（P1，结合上下文）
    "ai_connectors":       {"layer": "词汇层", "severity": "P1", "fix_type": "delete", "cn": "AI连接词"},
    "vague_responses":     {"layer": "词汇层", "severity": "P1", "fix_type": "delete", "cn": "空泛响应"},
    "significance_inflation": {"layer": "词汇层", "severity": "P1", "fix_type": "manual", "cn": "意义夸大"},
    "promotional_language": {"layer": "词汇层", "severity": "P1", "fix_type": "manual", "cn": "宣传腔调"},
    "superlative_claims":  {"layer": "词汇层", "severity": "P1", "fix_type": "manual", "cn": "绝对化表述"},
    "bid_specific_jargon": {"layer": "词汇层", "severity": "P1", "fix_type": "replace", "cn": "招投标黑话"},
    "generic_conclusions": {"layer": "词汇层", "severity": "P1", "fix_type": "manual", "cn": "通用积极结尾"},
    "vague_attributions":  {"layer": "词汇层", "severity": "P1", "fix_type": "manual", "cn": "模糊归因"},
    "challenges_formula":  {"layer": "词汇层", "severity": "P1", "fix_type": "manual", "cn": "公式化挑战描述"},
    "jiang_promise":       {"layer": "词汇层", "severity": "P1", "fix_type": "manual", "cn": "'将'字承诺"},
    # 词汇层 — 建议（P2）
    "filler_phrases":      {"layer": "词汇层", "severity": "P2", "fix_type": "delete", "cn": "填充短语"},
    "rule_of_three":       {"layer": "词汇层", "severity": "P2", "fix_type": "manual", "cn": "三点式排比"},
    "negative_parallelisms": {"layer": "词汇层", "severity": "P2", "fix_type": "manual", "cn": "否定平行结构"},
    "superficial_analysis": {"layer": "词汇层", "severity": "P2", "fix_type": "manual", "cn": "肤浅分析"},
    "xing_nominalization": {"layer": "词汇层", "severity": "P2", "fix_type": "manual", "cn": "名词化堆砌"},
    "jinxing_redundancy":  {"layer": "词汇层", "severity": "P2", "fix_type": "manual", "cn": "'进行'冗余动词"},
    "em_dash":             {"layer": "词汇层", "severity": "P2", "fix_type": "replace", "cn": "破折号滥用"},
}

# 段落级自动处理规则 → 生成 (old, new, category, suggestion)
# suggestion 为人工改写时的提示语 / 自动处理时的说明
SUGGESTIONS = {
    "significance_inflation": "删除或改为具体事实：'具有重要意义'→'支撑XX业务场景'",
    "promotional_language": "替换为具体指标：'业界领先'→'实测性能XX'",
    "superlative_claims": "删除最高级表述，用可验证的事实/数据替代",
    "generic_conclusions": "替换为具体结果：'未来可期'→'可支撑XX业务'",
    "vague_attributions": "给出具体来源：'专家认为'→'XX机构2025年报告显示'",
    "challenges_formula": "删除口号式表述，直接写面临的真实约束与应对",
    "rule_of_three": "打破三连排比，改为分点具体描述",
    "negative_parallelisms": "精简'不仅…而且'式结构，直接陈述",
    "superficial_analysis": "把'体现了XX'改为具体机制描述",
    "xing_nominalization": "动词化：'先进性'→'提高先进性'",
    "jinxing_redundancy": "删'进行'直接写动词：'进行分析'→'分析'",
    "jiang_promise": "将来时改现在时/完成时，混用时态更像人工",
    "em_dash": "破折号改为逗号或分号",
    "ai_connectors": "删除非自然过渡词，直接承接上下文",
    "vague_responses": "改为具体做法（谁做、做什么、留下什么）",
    "meta_narrative": "删除写作过程解释，直接写内容",
    "self_qa": "删除问句+自答句式，直接陈述方案",
    "polite_ai": "删除客套话，直接进入正文",
    "citation_bugs": "删除AI引用标记（oaicite等）",
    "chatbot_artifacts": "删除机器人对话残留",
    "knowledge_cutoff": "删除知识截止声明",
    "markdown_artifacts": "清除Markdown格式标记",
    "filler_phrases": "直接删除填充短语",
    "bid_specific_jargon": "替换为具体业务表述",
}


def parse_docx_paragraphs(docx_path: str) -> tuple:
    """解析 docx，返回 (root, paragraphs)。

    paragraphs: [{index, text, runs: [(run_el, run_text)]}]
    仅统计 w:p；run_text 为该 run 内全部 w:t 的拼接。
    非 zip/缺 document.xml → 统一抛 ValueError（v8.2.2 归一化 BadZipFile）。
    """
    try:
        with zipfile.ZipFile(docx_path, "r") as z:
            if "word/document.xml" not in z.namelist():
                raise ValueError("无效的.docx文件：找不到 word/document.xml")
            xml_bytes = z.read("word/document.xml")
    except zipfile.BadZipFile:
        raise ValueError(f"无法打开.docx文件，可能已损坏或不是有效的docx格式：{docx_path}")
    root = ET.fromstring(xml_bytes)

    paragraphs = []
    for i, p in enumerate(root.iter(f"{W}p")):
        runs = []
        for r in p.iter(f"{W}r"):
            t_els = list(r.iter(f"{W}t"))
            if not t_els:
                continue
            text = "".join(e.text or "" for e in t_els)
            runs.append((r, text))
        full = "".join(text for _, text in runs)
        if full.strip():
            paragraphs.append({"index": i, "text": full, "runs": runs})
    return root, paragraphs


def build_paragraph_ops(patterns: dict, para_text: str) -> list:
    """对段落文本生成全部修复操作 [(category, old, new, fix_type, count)]。"""
    ops = []
    seen = set()

    def add(cat, old, new, fix_type):
        if not old or old in seen:
            return
        seen.add(old)
        ops.append((cat, old, new, fix_type))

    # 1. P0 删除类（patterns 顶层词库）
    for cat in ["citation_bugs", "chatbot_artifacts", "knowledge_cutoff", "markdown_artifacts"]:
        for phrase in patterns.get(cat, {}).get("patterns", []):
            if phrase in para_text:
                add(cat, phrase, "", "delete")

    # 2. check_forbidden 分区（元叙述/AI连接词/空泛响应/自问自答/礼貌AI腔）
    forb = patterns.get("check_forbidden") or {}
    for cat, key in [("meta_narrative", "meta_narrative"), ("ai_connectors", "ai_connectors"),
                     ("vague_responses", "vague_responses")]:
        for phrase in forb.get(key, []):
            if phrase in para_text:
                add(cat, phrase, "", "delete")
    # 礼貌性AI腔（按长度降序，剔除重叠子串，避免 #06/#07/#08 式冗余）
    polite_hits = sorted([p for p in forb.get("polite_ai", []) if p in para_text],
                         key=len, reverse=True)
    for phrase in polite_hits:
        if any(phrase in added for added in seen if added != phrase):
            continue
        add("polite_ai", phrase, "", "delete")
    # 自问自答句式（正则）— 只删到问号，避免吞掉答案首字
    for pat in forb.get("self_qa_patterns", []):
        for m in re.finditer(pat, para_text):
            g = m.group()
            q = g.find("？")
            if q < 0:
                q = g.find("?")
            add("self_qa", g[:q + 1] if q >= 0 else g, "", "delete")

    # 3. 填充短语 → 删除
    for phrase in patterns.get("filler_phrases", {}).get("patterns", []):
        if phrase in para_text:
            add("filler_phrases", phrase, "", "delete")

    # 4. 招投标黑话 → 替换（有映射才替换，无映射转人工）
    jargon_repl = (patterns.get("bid_specific_jargon") or {}).get("replacements", {})
    for phrase in patterns.get("bid_specific_jargon", {}).get("patterns", []):
        if phrase in para_text:
            if phrase in jargon_repl:
                add("bid_specific_jargon", phrase, jargon_repl[phrase], "replace")
            else:
                add("bid_specific_jargon", phrase, "", "manual")

    # 5. 破折号滥用 → 替换
    if "——" in para_text:
        add("em_dash", "——", "，", "replace")

    # 6. 需人工改写的 P1/P2 词库（仅标记，不自动改）
    for cat in ["significance_inflation", "promotional_language", "superlative_claims",
                "generic_conclusions", "vague_attributions", "challenges_formula",
                "rule_of_three", "negative_parallelisms", "superficial_analysis"]:
        for phrase in patterns.get(cat, {}).get("patterns", []):
            if phrase in para_text:
                add(cat, phrase, "", "manual")

    # 7. "将"字承诺（正则）→ 人工
    jiang_verbs = (patterns.get("check_density") or {}).get("jiang_verbs", [])
    if jiang_verbs:
        jiang_re = re.compile(r"将(?:" + "|".join(re.escape(v) for v in jiang_verbs) + r")")
        for m in jiang_re.finditer(para_text):
            add("jiang_promise", m.group(), "", "manual")

    # 8. "进行"冗余 → 人工
    jinxing_verbs = (patterns.get("check_density") or {}).get("jinxing_verbs", [])
    if jinxing_verbs:
        jinxing_re = re.compile(r"进行(?:" + "|".join(re.escape(v) for v in jinxing_verbs) + r")")
        for m in jinxing_re.finditer(para_text):
            add("jinxing_redundancy", m.group(), "", "manual")

    # 9. 名词化堆砌 → 人工（排除白名单；{2,4}性 避免贪婪吞整句）
    xing_whitelist = set((patterns.get("check_density") or {}).get("xing_whitelist", []))
    xing_words = re.findall(r"[\u4e00-\u9fa5]{2,4}性", para_text)
    for w in xing_words:
        if w not in xing_whitelist:
            add("xing_nominalization", w, "", "manual")

    return ops


def scan_docx(docx_path: str, doc_type: str) -> dict:
    """扫描 docx，返回结构化清单。"""
    patterns = load_patterns()
    root, paragraphs = parse_docx_paragraphs(docx_path)

    findings = []
    for p in paragraphs:
        ops = build_paragraph_ops(patterns, p["text"])
        if not ops:
            continue
        para_preview = p["text"][:80].replace("\n", " ")
        for cat, old, new, fix_type in ops:
            meta = CATEGORY_META.get(cat, {"layer": "词汇层", "severity": "P1", "fix_type": "manual", "cn": cat})
            count = p["text"].count(old)
            findings.append({
                "id": len(findings) + 1,
                "para_idx": p["index"],
                "para_preview": para_preview,
                "layer": meta["layer"],
                "category": cat,
                "category_cn": meta["cn"],
                "severity": meta["severity"],
                "fix_type": fix_type,  # 以实际判定为准（如黑话无替换映射 → manual）
                "match": old,
                "replacement": new,
                "count": count,
                "suggestion": SUGGESTIONS.get(cat, ""),
            })

    return {"docx": docx_path, "doc_type": doc_type, "findings": findings, "paragraph_count": len(paragraphs)}


def find_empty_tables(docx_path: str, rules: dict = None) -> list:
    """docx 空壳表格检测（v1.2.3 新增）：表头齐全但空/占位单元格占比过高 → AI/模板生成特征。

    阈值规则来自 patterns.json → "docx_table_checks" 分区（单源）。
    """
    if rules is None:
        rules = load_patterns()
    tc = rules.get("docx_table_checks") or {}
    ratio_limit = tc.get("empty_cell_ratio", 0.5)
    min_cells = tc.get("min_total_cells", 6)
    placeholders = set(tc.get("placeholder_cells") or ["…", "...", "。。", "待定", "TBD", "N/A", "-", "—", "/"])

    try:
        with zipfile.ZipFile(docx_path, "r") as z:
            if "word/document.xml" not in z.namelist():
                return []
            xml_bytes = z.read("word/document.xml")
    except (zipfile.BadZipFile, KeyError):
        return []
    root = ET.fromstring(xml_bytes)

    warnings = []
    for tbl_no, tbl in enumerate(root.iter(f"{W}tbl"), 1):
        cells = []
        for tr in tbl.iter(f"{W}tr"):
            for tc_el in tr.iter(f"{W}tc"):
                t = "".join(e.text or "" for e in tc_el.iter(f"{W}t")).strip()
                cells.append(t)
        if len(cells) < min_cells:
            continue
        empty = sum(1 for c in cells
                    if not c or c in placeholders or re.fullmatch(r"[。．…·、\-\s]+", c))
        if empty / len(cells) > ratio_limit:
            warnings.append(
                f"WARNING 空壳表格: 文档第 {tbl_no} 张表 {empty}/{len(cells)} 单元格为空或占位 "
                f"(>{ratio_limit:.0%}) — 表头齐但无实质数据，AI/模板生成特征，建议补真实数据或删表"
            )
    return warnings


def collect_global_warnings(docx_path: str, doc_type: str) -> list:
    """用 6 个 check 脚本跑全文，收集段落级之外的全局提示（模板/数据/一致层）。
    v1.2.3 起含 docx 空壳表格检测（XML 层，见 find_empty_tables）。"""
    warnings = []
    try:
        warnings.extend(find_empty_tables(docx_path))
    except Exception as e:  # 表格检测失败不阻断
        warnings.append(f"[表格检测] 异常: {e}")
    text = read_docx_file(docx_path)
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8", delete=False, dir=str(SCRIPT_DIR)) as tf:
            tf.write(text)
            tmp_path = tf.name
        try:
            from check_forbidden import load_rules as fb_rules, check_file as fb_check
            from check_density import load_rules as dn_rules, check_file as dn_check
            from check_structure import load_rules as st_rules, check_file as st_check
            from check_data import load_rules as da_rules, check_file as da_check
            from check_consistency import load_rules as co_rules, check_file as co_check
            for label, rules_fn, check_fn in [
                ("禁用表达", fb_rules, fb_check), ("词汇密度", dn_rules, dn_check),
                ("段落结构", st_rules, st_check), ("数据层", da_rules, da_check),
                ("一致层", co_rules, co_check)]:
                try:
                    r = check_fn(tmp_path, rules_fn())
                    warnings.extend(w for w in r.get("failures", []) if "FAIL" in w)
                    warnings.extend(w for w in r.get("warnings", []))
                except Exception as e:  # 单层失败不阻断
                    warnings.append(f"[{label}] 检测异常: {e}")
        finally:
            Path(tmp_path).unlink(missing_ok=True)
    except Exception as e:
        warnings.append(f"[全局检测] 失败: {e}")
    return warnings


def render_html(scan_result: dict, global_warnings: list, out_path: str):
    """生成客户可读的 AI味清单 HTML。"""
    findings = scan_result["findings"]
    p0 = [f for f in findings if f["severity"] == "P0"]
    auto = [f for f in findings if f["fix_type"] in ("delete", "replace")]
    manual = [f for f in findings if f["fix_type"] == "manual"]
    by_layer = {}
    for f in findings:
        by_layer.setdefault(f["layer"], []).append(f)

    rows = []
    for f in findings:
        fix_tag = {"delete": '<span style="color:#c0392b">自动删除</span>',
                   "replace": '<span style="color:#e67e22">自动替换</span>',
                   "manual": '<span style="color:#7f8c8d">人工改写</span>'}[f["fix_type"]]
        sev_color = {"P0": "#c0392b", "P1": "#e67e22", "P2": "#7f8c8d"}[f["severity"]]
        repl = f["replacement"] or "—"
        rows.append(f"""<tr>
<td class="chk"><input type="checkbox" class="sel" value="{f['id']}" {'checked' if f['fix_type'] in ('delete','replace') else ''}></td>
<td><b>{f['id']}</b></td>
<td>{f['layer']}</td>
<td>{f['category_cn']}</td>
<td><span style="color:{sev_color};font-weight:bold">{f['severity']}</span></td>
<td>{f['para_preview']}</td>
<td style="color:#c0392b">{f['match']}（{f['count']}处）</td>
<td>{repl}</td>
<td>{fix_tag}</td>
<td style="color:#555;font-size:12px">{f['suggestion']}</td>
</tr>""")

    gw = "".join(f"<li>{w}</li>" for w in global_warnings) or "<li>无</li>"

    p0_ids_json = json.dumps([f["id"] for f in findings if f["severity"] == "P0"], ensure_ascii=False)

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>投标文件 AI味清单</title>
<style>
body {{ font-family: "Microsoft YaHei", sans-serif; margin: 24px; color: #222; }}
h1 {{ font-size: 22px; border-bottom: 3px solid #2c3e50; padding-bottom: 8px; }}
h2 {{ font-size: 16px; margin-top: 24px; }}
.card {{ display: inline-block; background: #f4f6f7; border-radius: 8px; padding: 10px 18px; margin: 4px 8px 4px 0; }}
.card b {{ font-size: 20px; color: #2c3e50; }}
table {{ border-collapse: collapse; width: 100%; margin-top: 12px; }}
th, td {{ border: 1px solid #bdc3c7; padding: 6px 8px; font-size: 13px; text-align: left; vertical-align: top; }}
th {{ background: #2c3e50; color: #fff; }}
tr:nth-child(even) {{ background: #f8f9f9; }}
.chk {{ text-align: center; }}
.tip {{ background: #fef9e7; border-left: 4px solid #f1c40f; padding: 10px 14px; margin: 14px 0; }}
.btn {{ display: inline-block; margin: 4px; padding: 6px 14px; background: #2c3e50; color: #fff; border: none; border-radius: 4px; cursor: pointer; font-size: 13px; }}
.btn:hover {{ background: #34495e; }}
code {{ background: #eee; padding: 1px 4px; border-radius: 3px; }}
</style>
</head>
<body>
<h1>📋 投标文件「AI味」修改清单</h1>
<p>文件：<code>{scan_result['docx']}</code> ｜ 文档类型：<code>{scan_result['doc_type']}</code></p>
<div>
<div class="card">总命中 <b>{len(findings)}</b> 项</div>
<div class="card">🔴 P0 <b>{len(p0)}</b> 项</div>
<div class="card">⚙️ 可自动处理 <b>{len(auto)}</b> 项</div>
<div class="card">✍️ 需人工改写 <b>{len(manual)}</b> 项</div>
</div>

<div class="tip">
<b>🔴 先检测，后批准，再改写 —— 请客户确认：</b><br>
1. 逐行查看下方清单，勾选<b>要修改</b>的项目（默认已勾选全部可自动处理项）；<br>
2. 直接回复编号即可：如 <code>改 1,3,5</code>；或回复 <code>全改</code>（仅自动项）、<code>只改P0</code>、<code>不改</code>；<br>
3. 标注「人工改写」的项不会自动改动，仅提示，需人工修改后重新检测。<br>
<button class="btn" onclick="selectAll()">全选</button>
<button class="btn" onclick="selectP0()">只选P0</button>
<button class="btn" onclick="selectNone()">全不选</button>
<button class="btn" onclick="exportSel()">导出勾选(selection.json)</button>
</div>

<h2>逐句可改项（{len(findings)}）</h2>
<table>
<tr><th>勾选</th><th>#</th><th>层</th><th>类别</th><th>级别</th><th>段落原文(前80字)</th><th>命中</th><th>建议改为</th><th>处理方式</th><th>提示</th></tr>
{''.join(rows)}
</table>

<h2>全局提示（模板/数据/一致层，需人工判断）</h2>
<ul>{gw}</ul>

<script>
function selIds() {{ return Array.from(document.querySelectorAll('.sel:checked')).map(c => Number(c.value)); }}
function setAll(cond) {{ document.querySelectorAll('.sel').forEach(c => {{ c.checked = cond(c); }}); }}
function selectAll() {{ setAll(() => true); }}
function selectP0() {{ const p0 = new Set({p0_ids_json}); setAll(c => p0.has(Number(c.value))); }}
function selectNone() {{ setAll(() => false); }}
function exportSel() {{
  const ids = selIds();
  const mode = ids.length === 0 ? 'none' : (ids.length === document.querySelectorAll('.sel').length ? 'all' : 'ids');
  const data = {{ mode, ids, comment: '客户勾选结果' }};
  const blob = new Blob([JSON.stringify(data, null, 2)], {{ type: 'application/json' }});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob); a.download = 'selection.json'; a.click();
}}
</script>
</body>
</html>"""
    Path(out_path).write_text(html, encoding="utf-8")


def replace_in_run(run_el, old: str, new: str) -> bool:
    """在单个 run 的 w:t 节点内替换文本（保留该 run 的字体/加粗等格式）。"""
    t_els = list(run_el.iter(f"{W}t"))
    if not t_els:
        return False
    combined = "".join(e.text or "" for e in t_els)
    if old not in combined:
        return False
    combined = combined.replace(old, new)
    t_els[0].text = combined
    for e in t_els[1:]:
        e.text = ""
    return True


def cleanup_run_text(text: str) -> str:
    """删除操作后清理标点残留：'。，'→'。'、'，，'→'，'、段首逗号去除。"""
    text = re.sub(r"^[，、]+", "", text)             # 段首逗号
    text = re.sub(r"[，、]\s*[。！？!?]", "。", text)     # ，。→。
    text = re.sub(r"[。！？!?；;][，、]+", "。", text)    # 。，→。
    text = re.sub(r"[，、]{2,}", "，", text)           # ，，→，
    text = re.sub(r"[。]{2,}", "。", text)             # 。。→。
    return text


def cleanup_paragraph(p_info: dict):
    """段落级标点清理（感知 run 边界）：处理'。，'跨 run 的残留。"""
    runs = p_info["runs"]
    prev_end = ""
    for idx, (run_el, _) in enumerate(runs):
        t_els = list(run_el.iter(f"{W}t"))
        if not t_els:
            continue
        text = t_els[0].text or ""
        if not text and len(t_els) == 1:
            continue
        # 段首 run：去段首逗号
        if idx == 0:
            text = re.sub(r"^[，、]+", "", text)
        # 跨 run：本 run 以逗号开头且上一 run 以句号类结尾 → 去逗号
        if text.startswith(("，", "、")) and prev_end in "。！？!?；;":
            text = text[1:]
        text = cleanup_run_text(text)
        if text != (t_els[0].text or ""):
            t_els[0].text = text
        # 记录本 run 结尾字符（取最后一个非空 w:t）
        last_text = t_els[-1].text if t_els else ""
        prev_end = last_text[-1] if last_text else prev_end


def apply_ops_to_paragraph(p_info: dict, ops: list) -> tuple:
    """对段落应用 ops（仅 delete/replace），返回 (applied, skipped)。"""
    applied, skipped = [], []
    for cat, old, new, fix_type in ops:
        if fix_type not in ("delete", "replace"):
            skipped.append(f"{old}（人工改写项，未自动处理）")
            continue
        done = False
        for run_el, _ in p_info["runs"]:
            if replace_in_run(run_el, old, new):
                done = True
                break
        if done:
            applied.append(f"{old} → {new or '删除'}")
        else:
            skipped.append(f"{old}（跨run或未命中，需人工）")
    # 清理标点残留（跨 run 边界感知）
    cleanup_paragraph(p_info)
    return applied, skipped


def write_docx(src_path: str, dst_path: str, document_xml: bytes):
    """复制 docx 并替换 word/document.xml。"""
    with zipfile.ZipFile(src_path, "r") as zin, \
         zipfile.ZipFile(dst_path, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "word/document.xml":
                data = document_xml
            zout.writestr(item, data)


def load_selection(path: str, scan_result: dict) -> dict:
    """读取 selection.json，解析出选中的 finding id 列表。"""
    with open(path, "r", encoding="utf-8") as f:
        sel = json.load(f)
    mode = sel.get("mode", "ids")
    findings = scan_result["findings"]
    auto_ids = [f["id"] for f in findings if f["fix_type"] in ("delete", "replace")]
    p0_ids = [f["id"] for f in findings if f["severity"] == "P0"]
    if mode == "all":
        return {"mode": mode, "ids": auto_ids}
    if mode == "p0":
        return {"mode": mode, "ids": p0_ids}
    if mode == "none":
        return {"mode": mode, "ids": []}
    ids = [int(i) for i in sel.get("ids", [])]
    return {"mode": mode, "ids": ids}


def apply_selection(docx_path: str, selection: dict, out_path: str, doc_type: str) -> dict:
    """按 selection 改写 docx，保留格式。"""
    patterns = load_patterns()
    root, paragraphs = parse_docx_paragraphs(docx_path)
    scan_result = scan_docx(docx_path, doc_type)
    sel_ids = set(selection["ids"])

    # id → ops（同一段落内合并）
    para_ops = {}
    for f in scan_result["findings"]:
        if f["id"] not in sel_ids:
            continue
        para_ops.setdefault(f["para_idx"], []).append(
            (f["category"], f["match"], f["replacement"], f["fix_type"]))

    # 段落 index → 实际 p 元素（paragraphs 只含非空段落，需按原始 index 映射）
    para_by_index = {p["index"]: p for p in paragraphs}

    applied_all, skipped_all, manual_log = [], [], []
    for para_idx, ops in para_ops.items():
        p = para_by_index.get(para_idx)
        if not p:
            continue
        applied, skipped = apply_ops_to_paragraph(p, ops)
        applied_all.extend(applied)
        skipped_all.extend(skipped)
        for op in ops:
            if op[3] == "manual":
                manual_log.append(op[1])

    document_xml = ET.tostring(root, encoding="UTF-8", xml_declaration=True)
    write_docx(docx_path, out_path, document_xml)

    return {
        "output": out_path,
        "selected_count": len(sel_ids),
        "applied": applied_all,
        "skipped": skipped_all,
        "manual": manual_log,
    }


# ---------------------------------------------------------------
# CLI
# ---------------------------------------------------------------
def cmd_scan(args):
    scan_result = scan_docx(args.input, args.doc_type)
    out_dir = Path(args.out_dir or str(Path(args.input).parent))
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = Path(args.input).stem

    findings_path = out_dir / f"{stem}_findings.json"
    html_path = out_dir / f"{stem}_AI味清单.html"
    example_path = out_dir / f"{stem}_selection.example.json"

    findings_path.write_text(json.dumps(scan_result, ensure_ascii=False, indent=2), encoding="utf-8")
    global_warnings = collect_global_warnings(args.input, args.doc_type)
    render_html(scan_result, global_warnings, str(html_path))
    auto_ids = [f["id"] for f in scan_result["findings"] if f["fix_type"] in ("delete", "replace")]
    example_path.write_text(json.dumps(
        {"mode": "all", "ids": auto_ids, "comment": "示例勾选：全部可自动处理项。可按需改为 {mode: ids, ids:[编号]} 或 mode: p0"},
        ensure_ascii=False, indent=2), encoding="utf-8")

    p0 = sum(1 for f in scan_result["findings"] if f["severity"] == "P0")
    auto = len(auto_ids)
    manual = sum(1 for f in scan_result["findings"] if f["fix_type"] == "manual")
    print(f"✅ 扫描完成：命中 {len(scan_result['findings'])} 项（P0={p0}，可自动={auto}，人工={manual}）")
    print(f"   清单报告: {html_path}")
    print(f"   结构化数据: {findings_path}")
    print(f"   示例勾选: {example_path}")
    print(f"\n🔴 下一步（客户确认）：查看清单后回复编号 / 全改 / 只改P0 / 不改，或编辑 selection.json 后执行 apply。")
    return 0


def cmd_apply(args):
    if not Path(args.input).exists():
        print(f"错误：找不到输入文件 {args.input}", file=sys.stderr)
        return 1
    out_path = args.output or str(Path(args.input).with_name(Path(args.input).stem + "_去AI味.docx"))

    scan_result = scan_docx(args.input, args.doc_type)
    if args.selection:
        selection = load_selection(args.selection, scan_result)
    elif args.select_all:
        selection = {"mode": "all", "ids": [f["id"] for f in scan_result["findings"] if f["fix_type"] in ("delete", "replace")]}
    elif args.select_p0:
        selection = {"mode": "p0", "ids": [f["id"] for f in scan_result["findings"] if f["severity"] == "P0"]}
    else:  # select_none / 默认
        selection = {"mode": "none", "ids": []}

    if not selection["ids"]:
        print("ℹ️ 未勾选任何可自动处理项（manual 项需人工改写）。已跳过改写，无输出文件。")
        return 0

    result = apply_selection(args.input, selection, out_path, args.doc_type)

    print(f"✅ 改写完成（勾选 {result['selected_count']} 项）")
    print(f"   输出文件: {result['output']}")
    if result["applied"]:
        print(f"\n📝 已自动处理 {len(result['applied'])} 处：")
        for c in result["applied"][:30]:
            print(f"   • {c}")
        if len(result["applied"]) > 30:
            print(f"   ... 共 {len(result['applied'])} 处")
    if result["skipped"]:
        print(f"\n⚠️ 跳过 {len(result['skipped'])} 处（跨run或需人工）：")
        for s in result["skipped"][:20]:
            print(f"   • {s}")
    if result["manual"]:
        print(f"\n✍️ 人工改写项 {len(result['manual'])} 处（未自动处理）：{', '.join(result['manual'][:10])}")
    print(f"\n💡 建议：对输出文件重跑 detect.py / run_checks.py 验证 AI 味下降。")
    return 0


def main():
    parser = argparse.ArgumentParser(
        description="docx 保留格式改写：先检测出清单 → 客户勾选 → 只改选中项（v8.2）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_scan = sub.add_parser("scan", help="扫描 docx 生成 AI味清单")
    p_scan.add_argument("input")
    p_scan.add_argument("--doc-type", "-t", default="technical",
                        choices=["technical", "implementation", "company", "team", "service", "general"])
    p_scan.add_argument("--out-dir", help="输出目录（默认与输入同目录）")
    p_scan.set_defaults(func=cmd_scan)

    p_apply = sub.add_parser("apply", help="按勾选改写 docx")
    p_apply.add_argument("input")
    p_apply.add_argument("--doc-type", "-t", default="technical",
                         choices=["technical", "implementation", "company", "team", "service", "general"])
    p_apply.add_argument("--selection", help="selection.json 勾选文件")
    p_apply.add_argument("--select-all", action="store_true", help="全改（仅自动可改项）")
    p_apply.add_argument("--select-p0", action="store_true", help="只改 P0")
    p_apply.add_argument("--select-none", action="store_true", help="不改")
    p_apply.add_argument("-o", "--output", help="输出 docx 路径")
    p_apply.set_defaults(func=cmd_apply)

    args = parser.parse_args()
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()
