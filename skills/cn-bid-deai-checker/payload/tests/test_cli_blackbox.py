# -*- coding: utf-8 -*-
"""CLI 黑盒冒烟测试 — 遵守黑盒纪律（只运行脚本、不读源码）

覆盖：detect.py --json、各 check_*.py 退出码语义（FAIL=2/WARNING=1/PASS=0）、
run_checks.py 统一编排、docx_rewrite.py scan 产物完整性。
"""
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
PY = sys.executable

CLEAN_TEXT = ("系统部署后，运维人员每日巡检，记录日志并提交报告，异常时启动应急预案，"
              "必要时升级处理，详见附件说明。")
DIRTY_TEXT = ("本章旨在阐述架构。值得注意的是，如何保证系统高可用？通过双活架构实现。"
              "竭诚为您服务，本方案具有重要意义，采用业界领先的技术。")

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def run_script(name, *args):
    r = subprocess.run([PY, str(SCRIPTS_DIR / name), *args],
                       capture_output=True, text=True, encoding="utf-8")
    return r


def write_tmp(content, suffix=".txt"):
    f = tempfile.NamedTemporaryFile("w", suffix=suffix, encoding="utf-8", delete=False)
    f.write(content)
    f.close()
    return f.name


def make_docx(path, paragraphs):
    body = "".join(f'<w:p><w:r><w:t xml:space="preserve">{t}</w:t></w:r></w:p>' for t in paragraphs)
    doc = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="{W_NS}"><w:body>{body}</w:body></w:document>"""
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


class TestDetectCLI(unittest.TestCase):
    def test_json_output(self):
        p = write_tmp(DIRTY_TEXT)
        try:
            r = run_script("detect.py", p, "--json")
            self.assertEqual(r.returncode, 0, r.stderr)
            data = json.loads(r.stdout)
            self.assertIn("ai_score", data)
            self.assertIn("breakdown", data)
            self.assertIn("superlative_claims", data["breakdown"])
        finally:
            Path(p).unlink()

    def test_clean_text_low_risk(self):
        p = write_tmp(CLEAN_TEXT)
        try:
            r = run_script("detect.py", p, "--score-only")
            self.assertEqual(r.returncode, 0)
            self.assertIn("AI概率", r.stdout)
        finally:
            Path(p).unlink()


class TestCheckExitCodes(unittest.TestCase):
    """退出码语义：FAIL=2 / WARNING=1 / PASS=0。"""

    def test_forbidden_dirty_fail_2(self):
        p = write_tmp(DIRTY_TEXT)
        try:
            self.assertEqual(run_script("check_forbidden.py", p).returncode, 2)
        finally:
            Path(p).unlink()

    def test_forbidden_clean_pass_0(self):
        p = write_tmp(CLEAN_TEXT)
        try:
            self.assertEqual(run_script("check_forbidden.py", p).returncode, 0)
        finally:
            Path(p).unlink()

    def test_data_clean_pass_0(self):
        p = write_tmp(CLEAN_TEXT)
        try:
            self.assertEqual(run_script("check_data.py", p).returncode, 0)
        finally:
            Path(p).unlink()

    def test_structure_clean_pass_0(self):
        p = write_tmp(CLEAN_TEXT)
        try:
            self.assertEqual(run_script("check_structure.py", p).returncode, 0)
        finally:
            Path(p).unlink()

    def test_density_clean_pass_0(self):
        p = write_tmp(CLEAN_TEXT)
        try:
            self.assertEqual(run_script("check_density.py", p).returncode, 0)
        finally:
            Path(p).unlink()

    def test_consistency_clean_pass_0(self):
        p = write_tmp(CLEAN_TEXT)
        try:
            self.assertEqual(run_script("check_consistency.py", p).returncode, 0)
        finally:
            Path(p).unlink()


class TestRunChecksCLI(unittest.TestCase):
    def test_clean_file_exit_0(self):
        p = write_tmp(CLEAN_TEXT)
        try:
            r = run_script("run_checks.py", p)
            self.assertEqual(r.returncode, 0, r.stdout[-2000:])
            self.assertIn("六层统一检测报告", r.stdout)
        finally:
            Path(p).unlink()

    def test_dirty_file_exit_2(self):
        p = write_tmp(DIRTY_TEXT)
        try:
            r = run_script("run_checks.py", p)
            self.assertEqual(r.returncode, 2)
        finally:
            Path(p).unlink()

    def test_no_args_usage(self):
        r = run_script("run_checks.py")
        self.assertEqual(r.returncode, 1)


class TestDocxRewriteCLI(unittest.TestCase):
    def test_scan_produces_artifacts(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "sample.docx"
            make_docx(str(src), ["本方案具有重要意义，竭诚为您服务。"])
            r = run_script("docx_rewrite.py", "scan", str(src), "--doc-type", "technical")
            self.assertEqual(r.returncode, 0, r.stderr)
            findings = Path(d) / "sample_findings.json"
            html = Path(d) / "sample_AI味清单.html"
            example = Path(d) / "sample_selection.example.json"
            self.assertTrue(findings.exists())
            self.assertTrue(html.exists())
            self.assertTrue(example.exists())
            data = json.loads(findings.read_text(encoding="utf-8"))
            self.assertGreater(len(data["findings"]), 0)


if __name__ == "__main__":
    unittest.main()
