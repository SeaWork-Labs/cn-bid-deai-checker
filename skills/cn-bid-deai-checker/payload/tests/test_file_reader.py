# -*- coding: utf-8 -*-
"""file_reader.py 单元测试 — txt/md/docx 读取与格式识别"""
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from file_reader import (  # noqa: E402
    read_file, read_docx_file, read_text_file, is_supported,
    get_supported_formats, file_to_markdown,
)

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W = f"{{{W_NS}}}"


def make_minimal_docx(path, paragraphs_texts):
    """用纯标准库构造最小合法 docx（零第三方依赖）。"""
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
        body = "".join(
            f"<w:p><w:r><w:t>{t}</w:t></w:r></w:p>" for t in paragraphs_texts
        )
        doc = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="{W_NS}"><w:body>{body}</w:body></w:document>"""
        z.writestr("word/document.xml", doc)


class TestReadTextFile(unittest.TestCase):
    def test_read_utf8(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8", delete=False) as f:
            f.write("本方案具有重要意义。")
            path = f.name
        self.assertIn("重要意义", read_text_file(path))
        Path(path).unlink()


class TestReadDocx(unittest.TestCase):
    def test_read_minimal_docx(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "t.docx"
            make_minimal_docx(str(p), ["第一段内容", "第二段内容"])
            text = read_docx_file(str(p))
            self.assertIn("第一段内容", text)
            self.assertIn("第二段内容", text)

    def test_invalid_docx_raises(self):
        with tempfile.NamedTemporaryFile("w", suffix=".docx", delete=False) as f:
            f.write("not a zip")
            path = f.name
        with self.assertRaises(ValueError):
            read_docx_file(path)
        Path(path).unlink()


class TestReadFile(unittest.TestCase):
    def test_unsupported_format_raises(self):
        with tempfile.NamedTemporaryFile("w", suffix=".xyz", delete=False) as f:
            f.write("abc")
            path = f.name
        with self.assertRaises(ValueError):
            read_file(path)
        Path(path).unlink()

    def test_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            read_file("C:/no_such_file_abc_123.txt")


class TestFormats(unittest.TestCase):
    def test_supported_formats(self):
        self.assertEqual(get_supported_formats(), [".txt", ".md", ".docx"])
        self.assertTrue(is_supported("a.txt"))
        self.assertTrue(is_supported("a.docx"))
        self.assertFalse(is_supported("a.pdf"))

    def test_file_to_markdown_output(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "a.txt"
            src.write_text("内容", encoding="utf-8")
            out = Path(d) / "out.md"
            result = file_to_markdown(str(src), str(out))
            self.assertEqual(result, "内容")
            self.assertTrue(out.exists())


if __name__ == "__main__":
    unittest.main()
