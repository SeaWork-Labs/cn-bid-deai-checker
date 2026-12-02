#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
check_cross_chapter.py — 跨章重复句检测（v8.2 规则单源化）
多文件传入时，检测≥N字符的相同句子出现在多个文件中 → WARNING

规则来源：patterns.json → "check_cross_chapter" 分区（v8.2 规则单源化）。
"""
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
sys.path.insert(0, str(SCRIPT_DIR))
from file_reader import read_file
from pattern_utils import load_patterns

# 重复句最小长度（兜底默认，JSON 分区优先）
DEFAULT_MIN_DUP_LEN = 12


def get_min_dup_len() -> int:
    patterns = load_patterns()
    sec = patterns.get("check_cross_chapter") or {}
    val = sec.get("min_dup_len", DEFAULT_MIN_DUP_LEN)
    return int(val) if isinstance(val, (int, float)) else DEFAULT_MIN_DUP_LEN


def extract_sentences(text: str, min_len: int) -> set:
    """提取去重后的句子集合（长度>=min_len）"""
    sentences = set()
    for s in re.split(r"[。！？!?\n]", text):
        s = s.strip()
        if len(s) >= min_len:
            sentences.add(s)
    return sentences


def check_files(filepaths: list, min_dup_len: int = DEFAULT_MIN_DUP_LEN) -> dict:
    all_sentences = {}
    duplicate_sentences = []

    for filepath in filepaths:
        text = read_file(filepath)
        sentences = extract_sentences(text, min_dup_len)
        all_sentences[filepath] = sentences

    # 两两比较
    keys = list(all_sentences.keys())
    seen_pairs = set()
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            common = all_sentences[keys[i]] & all_sentences[keys[j]]
            if common:
                for s in common:
                    pair = (keys[i], keys[j], s)
                    if pair not in seen_pairs:
                        seen_pairs.add(pair)
                        duplicate_sentences.append(
                            f"WARNING 跨章重复句: '{s}'\n"
                            f"        出现于 {keys[i]} 与 {keys[j]}"
                        )

    return {
        "file_count": len(filepaths),
        "min_dup_len": min_dup_len,
        "duplicates": duplicate_sentences,
        "status": "WARNING" if duplicate_sentences else "PASS",
    }


def main():
    if len(sys.argv) < 3:
        print("用法: python3 check_cross_chapter.py <file1> <file2> [file3...]")
        sys.exit(1)

    filepaths = sys.argv[1:]
    min_dup_len = get_min_dup_len()
    result = check_files(filepaths, min_dup_len)

    print(f"\n=== check_cross_chapter.py ===")
    print(f"文件数: {result['file_count']} | 最小重复句长: {result['min_dup_len']}字符")

    for d in result["duplicates"]:
        print(f"  {d}")

    if result["duplicates"]:
        print(f"\n结果: WARNING — 发现 {len(result['duplicates'])} 处跨章重复句")
        sys.exit(1)
    else:
        print(f"\n结果: PASS — 无跨章重复句")
        sys.exit(0)


if __name__ == "__main__":
    main()
