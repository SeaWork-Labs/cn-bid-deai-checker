# -*- coding: utf-8 -*-
"""docx_rewrite.py 单元测试 — 三段式工作流（scan → 勾选 → apply 保留格式）"""
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import docx_rewrite  # noqa: E402

W_NS = docx_rewrite.W_NS
W = docx_rewrite.W


def make_docx(path, paragraphs, bold_indexes=()):
    """构造带格式的最小 docx。bold_indexes 指定段落内加粗的 run 索引。"""
    body_parts = []
    for i, text in enumerate(paragraphs):
        if i in bold_indexes:
            body_parts.append(f'<w:p><w:pPr><w:rPr><w:b/></w:rPr></w:pPr><w:r><w:rPr><w:b/></w:rPr><w:t xml:space="preserve">{text}</w:t></w:r></w:p>')
        else:
            body_parts.append(f'<w:p><w:r><w:t xml:space="preserve">{text}</w:t></w:r></w:p>')
    doc = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="{W_NS}"><w:body>{''.join(body_parts)}</w:body></w:document>"""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>""")
        z.writestr("_rels/.rels", """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>""")
        z.writestr("word/document.xml", doc)


def docx_text(path):
    """提取 docx 纯文本（验证改写结果）。"""
    from file_reader import read_docx_file
    return read_docx_file(path)


def _cell(text: str) -> str:
    return f"<w:tc><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:tc>"


def _row(cells) -> str:
    return "<w:tr>" + "".join(_cell(c) for c in cells) + "</w:tr>"


def make_docx_with_tables(path, paragraphs, tables):
    """构造含表格的最小 docx。tables: list[list[list[str]]]（表 → 行 → 单元格文本）。"""
    body_parts = [f'<w:p><w:r><w:t xml:space="preserve">{t}</w:t></w:r></w:p>' for t in paragraphs]
    for tbl in tables:
        body_parts.append("<w:tbl>" + "".join(_row(r) for r in tbl) + "</w:tbl>")
    doc = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="{W_NS}"><w:body>{''.join(body_parts)}</w:body></w:document>"""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>""")
        z.writestr("_rels/.rels", """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>""")
        z.writestr("word/document.xml", doc)


class TestBuildParagraphOps(unittest.TestCase):
    def test_significance_inflation_manual(self):
        ops = docx_rewrite.build_paragraph_ops(docx_rewrite.load_patterns(), "本方案具有重要意义。")
        self.assertTrue(any(op[0] == "significance_inflation" and op[3] == "manual" for op in ops))

    def test_polite_ai_delete(self):
        ops = docx_rewrite.build_paragraph_ops(docx_rewrite.load_patterns(), "竭诚为您服务，感谢您的信任。")
        self.assertTrue(any(op[0] == "polite_ai" and op[3] == "delete" for op in ops))

    def test_clean_paragraph_no_ops(self):
        ops = docx_rewrite.build_paragraph_ops(docx_rewrite.load_patterns(), "系统部署后，运维人员每日巡检。")
        self.assertEqual(ops, [])

    def test_jargon_replace_or_manual(self):
        ops = docx_rewrite.build_paragraph_ops(docx_rewrite.load_patterns(), "平台将为客户赋能。")
        jargons = [op for op in ops if op[0] == "bid_specific_jargon"]
        self.assertTrue(jargons)
        # 赋能 有映射 → replace
        types = {op[1]: op[3] for op in jargons}
        self.assertEqual(types.get("赋能"), "replace")
        # 无映射黑话 → manual（动态取词表里第一个无映射词，避免词表漂移）
        import json as _json
        p = _json.loads((Path(__file__).resolve().parent.parent / "scripts" / "patterns.json")
                        .read_text(encoding="utf-8"))
        repls = (p.get("bid_specific_jargon") or {}).get("replacements", {})
        no_map_word = next((w for w in (p.get("bid_specific_jargon") or {}).get("patterns", [])
                            if w not in repls), None)
        if no_map_word:
            ops2 = docx_rewrite.build_paragraph_ops(docx_rewrite.load_patterns(), f"提供{no_map_word}服务")
            t2 = {op[1]: op[3] for op in ops2 if op[0] == "bid_specific_jargon"}
            self.assertEqual(t2.get(no_map_word), "manual")


class TestScanDocx(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self._docx = str(Path(self._dir.name) / "sample.docx")
        make_docx(self._docx, [
            "本方案具有重要意义，采用业界领先的架构。",
            "竭诚为您服务。",
            "系统部署后，运维人员每日巡检。",
        ], bold_indexes=(2,))

    def tearDown(self):
        self._dir.cleanup()

    def test_scan_findings(self):
        result = docx_rewrite.scan_docx(self._docx, "technical")
        self.assertEqual(result["doc_type"], "technical")
        self.assertGreater(len(result["findings"]), 0)
        self.assertEqual(result["paragraph_count"], 3)
        # 每条 finding 都有完整字段
        for f in result["findings"]:
            for k in ["id", "para_idx", "layer", "category", "severity", "fix_type",
                      "match", "replacement", "count", "suggestion"]:
                self.assertIn(k, f)
        # 命中"具有重要意义"（manual）
        sig = [f for f in result["findings"] if f["category"] == "significance_inflation"]
        self.assertEqual(len(sig), 1)
        self.assertEqual(sig[0]["fix_type"], "manual")
        # 命中"竭诚为您服务"（delete）
        polite = [f for f in result["findings"] if f["category"] == "polite_ai"]
        self.assertEqual(len(polite), 1)
        self.assertEqual(polite[0]["fix_type"], "delete")

    def test_invalid_docx_raises(self):
        bad = Path(self._dir.name) / "bad.docx"
        bad.write_text("not a zip", encoding="utf-8")
        with self.assertRaises(ValueError):
            docx_rewrite.scan_docx(str(bad), "technical")


class TestApplySelection(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self._docx = str(Path(self._dir.name) / "sample.docx")
        # 段落0 含"具有重要意义"（manual）+ 段1 含"竭诚为您服务"（delete）
        make_docx(self._docx, [
            "本方案具有重要意义，采用业界领先的架构。",
            "竭诚为您服务，感谢您的信任与支持。",
        ], bold_indexes=(0,))

    def tearDown(self):
        self._dir.cleanup()

    def test_apply_delete_only(self):
        """只勾选全部 delete 项 → polite_ai 全删，manual 项（具有重要意义）不动。"""
        scan = docx_rewrite.scan_docx(self._docx, "technical")
        del_ids = [f["id"] for f in scan["findings"] if f["fix_type"] == "delete"]
        self.assertGreaterEqual(len(del_ids), 1)
        out = str(Path(self._dir.name) / "out.docx")
        result = docx_rewrite.apply_selection(self._docx, {"mode": "ids", "ids": del_ids}, out, "technical")
        self.assertEqual(result["selected_count"], len(del_ids))
        text = docx_text(out)
        self.assertNotIn("竭诚为您服务", text)
        self.assertNotIn("感谢您的信任", text)
        self.assertIn("具有重要意义", text)  # manual 未自动改
        self.assertTrue(Path(out).exists())

    def test_apply_all_skips_manual(self):
        """--select-all 等价：delete/replace 全处理；manual 项不选中、不处理、不入 manual 日志。"""
        scan = docx_rewrite.scan_docx(self._docx, "technical")
        auto_ids = [f["id"] for f in scan["findings"] if f["fix_type"] in ("delete", "replace")]
        out = str(Path(self._dir.name) / "out2.docx")
        result = docx_rewrite.apply_selection(self._docx, {"mode": "all", "ids": auto_ids}, out, "technical")
        text = docx_text(out)
        self.assertNotIn("竭诚为您服务", text)
        self.assertIn("具有重要意义", text)
        # manual 项未被选中 → manual 日志不应含它（它会被保留由人工处理）
        self.assertNotIn("具有重要意义", result["manual"])

    def test_apply_none_no_change(self):
        scan = docx_rewrite.scan_docx(self._docx, "technical")
        out = str(Path(self._dir.name) / "out3.docx")
        docx_rewrite.apply_selection(self._docx, {"mode": "none", "ids": []}, out, "technical")
        text = docx_text(out)
        self.assertIn("竭诚为您服务", text)
        self.assertIn("重要意义", text)


class TestLoadSelection(unittest.TestCase):
    def test_modes(self):
        scan = {"findings": [
            {"id": 1, "fix_type": "delete", "severity": "P0"},
            {"id": 2, "fix_type": "manual", "severity": "P1"},
            {"id": 3, "fix_type": "replace", "severity": "P0"},
        ]}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "sel.json"
            p.write_text(json.dumps({"mode": "all", "ids": []}), encoding="utf-8")
            self.assertEqual(docx_rewrite.load_selection(str(p), scan)["ids"], [1, 3])
            p.write_text(json.dumps({"mode": "p0", "ids": []}), encoding="utf-8")
            self.assertEqual(docx_rewrite.load_selection(str(p), scan)["ids"], [1, 3])
            p.write_text(json.dumps({"mode": "none", "ids": []}), encoding="utf-8")
            self.assertEqual(docx_rewrite.load_selection(str(p), scan)["ids"], [])
            p.write_text(json.dumps({"mode": "ids", "ids": [2]}), encoding="utf-8")
            self.assertEqual(docx_rewrite.load_selection(str(p), scan)["ids"], [2])


class TestWriteDocx(unittest.TestCase):
    def test_output_valid_zip(self):
        with tempfile.TemporaryDirectory() as d:
            src = str(Path(d) / "s.docx")
            dst = str(Path(d) / "d.docx")
            make_docx(src, ["内容"])
            with zipfile.ZipFile(src) as z:
                xml_bytes = z.read("word/document.xml")
            docx_rewrite.write_docx(src, dst, xml_bytes)
            with zipfile.ZipFile(dst) as z:
                self.assertIn("word/document.xml", z.namelist())


class TestEmptyTables(unittest.TestCase):
    """v1.2.3 新增：docx 空壳表格检测（XML 层，scan 全局警告）。"""

    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self._dir.cleanup()

    def _path(self, name="t.docx"):
        return str(Path(self._dir.name) / name)

    def test_empty_table_detected(self):
        # 5 行 × 4 列 = 20 格，16 格为空 → 空壳
        empty = [["模块", "接口", "状态", "备注"],
                 ["", "", "", ""], ["", "", "", ""], ["", "", "", ""], ["", "", "", ""]]
        p = self._path()
        make_docx_with_tables(p, ["表1-1 模块清单"], [empty])
        ws = docx_rewrite.find_empty_tables(p)
        self.assertEqual(len(ws), 1)
        self.assertIn("空壳表格", ws[0])
        self.assertIn("16/20", ws[0])

    def test_placeholder_cells_counted(self):
        # 占位符（…/待定/TBD/-/N/A）也计为空：8 格中 6 格占位 → 75% > 50%
        empty = [["名称", "说明"],
                 ["", "…"],
                 ["待定", "TBD"],
                 ["-", "N/A"]]
        p = self._path("ph.docx")
        make_docx_with_tables(p, ["表1-2 指标"], [empty])
        ws = docx_rewrite.find_empty_tables(p)
        self.assertEqual(len(ws), 1)
        self.assertIn("空壳表格", ws[0])
        self.assertIn("6/8", ws[0])

    def test_full_table_not_detected(self):
        full = [["模块", "接口数", "状态"],
                ["用户管理", "12", "已上线"],
                ["权限中心", "8", "已上线"]]
        p = self._path("full.docx")
        make_docx_with_tables(p, ["表1-3 接口统计"], [full])
        self.assertEqual(docx_rewrite.find_empty_tables(p), [])

    def test_small_table_skipped(self):
        # 单元格数 < min_total_cells(6) 不判定
        small = [["a", "b"], ["1", "2"]]
        p = self._path("small.docx")
        make_docx_with_tables(p, ["表1-4"], [small])
        self.assertEqual(docx_rewrite.find_empty_tables(p), [])

    def test_bad_file_returns_empty(self):
        bad = self._path("bad.docx")
        Path(bad).write_text("not a zip", encoding="utf-8")
        self.assertEqual(docx_rewrite.find_empty_tables(bad), [])

    def test_collect_global_warnings_includes_empty_table(self):
        empty = [["模块", "接口", "状态", "备注"], ["", "", "", ""], ["", "", "", ""],
                 ["", "", "", ""], ["", "", "", ""]]
        p = self._path("scan.docx")
        make_docx_with_tables(p, ["表1-1 模块清单"], [empty])
        ws = docx_rewrite.collect_global_warnings(p, "technical")
        self.assertTrue(any("空壳表格" in w for w in ws))


if __name__ == "__main__":
    unittest.main()
