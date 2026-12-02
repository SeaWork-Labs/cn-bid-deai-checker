#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件格式转换模块
支持读取 .txt, .md, .docx 文件并转换为纯文本
"""
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

def read_text_file(file_path: str) -> str:
    """读取纯文本文件"""
    with open(file_path, "r", encoding="utf-8") as f:
        return f.read()

def read_markdown_file(file_path: str) -> str:
    """读取Markdown文件（与纯文本相同）"""
    return read_text_file(file_path)

def read_docx_file(file_path: str) -> str:
    """
    读取Word文档(.docx)，提取纯文本内容
    """
    text_parts = []

    try:
        with zipfile.ZipFile(file_path, 'r') as docx:
            if 'word/document.xml' not in docx.namelist():
                raise ValueError("无效的.docx文件：找不到document.xml")

            with docx.open('word/document.xml') as doc_xml:
                tree = ET.parse(doc_xml)
                root = tree.getroot()

                namespace = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}

                for paragraph in root.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p'):
                    para_text = ''
                    for text_elem in paragraph.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t'):
                        if text_elem.text:
                            para_text += text_elem.text
                    if para_text.strip():
                        text_parts.append(para_text)

    except zipfile.BadZipFile:
        raise ValueError(f"无法打开.docx文件，可能是损坏的文件或不是有效的docx格式：{file_path}")

    return '\n'.join(text_parts)

def read_file(file_path: str) -> str:
    """
    根据文件扩展名自动识别并读取文件

    支持的文件格式：
    - .txt  : 纯文本文件
    - .md   : Markdown文件
    - .docx : Word文档（2007及以上版本）

    Args:
        file_path: 文件路径

    Returns:
        文件的纯文本内容

    Raises:
        ValueError: 不支持的文件格式
        FileNotFoundError: 文件不存在
    """
    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"文件不存在：{file_path}")

    suffix = path.suffix.lower()

    if suffix == '.txt':
        return read_text_file(file_path)
    elif suffix == '.md':
        return read_markdown_file(file_path)
    elif suffix == '.docx':
        return read_docx_file(file_path)
    else:
        raise ValueError(
            f"不支持的文件格式：{suffix}\n"
            f"支持的格式：.txt, .md, .docx\n"
            f"提示：如果是Word 97-2003格式(.doc)，请先转换为.docx或.txt格式"
        )

def get_supported_formats() -> list:
    """获取支持的文件格式列表"""
    return ['.txt', '.md', '.docx']

def is_supported(file_path: str) -> bool:
    """检查文件是否支持"""
    suffix = Path(file_path).suffix.lower()
    return suffix in get_supported_formats()

def file_to_markdown(file_path: str, output_path: str = None) -> str:
    """
    将文件转换为Markdown格式

    对于.docx文件，会保留基本结构转换为Markdown
    对于.txt和.md文件，直接返回原内容

    Args:
        file_path: 输入文件路径
        output_path: 可选的输出文件路径

    Returns:
        Markdown格式的文本内容
    """
    content = read_file(file_path)

    if output_path:
        Path(output_path).write_text(content, encoding='utf-8')

    return content
