#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pattern_utils.py — 规则库统一加载工具（v8.2 规则单源化）

所有检测/校验脚本统一从这里读 patterns.json：
- load_patterns()  加载规则库（缺失即报错退出）
- section()        取顶层分区（如 check_density），缺失返回 {}
- get()            取 分区.键 的标量/列表，缺失返回默认值

规则单源化原则：
- 规则的"权威副本"在 patterns.json 各分区内。
- 脚本内保留的硬编码仅作兜底默认（分区缺失时不至于崩溃），
  一旦 patterns.json 有值，一律以 JSON 为准。
"""
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
PATTERNS_FILE = SCRIPT_DIR / "patterns.json"


def load_patterns():
    """加载规则库，失败即退出。"""
    if not PATTERNS_FILE.exists():
        print(f"错误：找不到规则库文件 {PATTERNS_FILE}", file=sys.stderr)
        sys.exit(1)
    try:
        with open(PATTERNS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        print(f"错误：规则库 JSON 解析失败 {PATTERNS_FILE}: {e}", file=sys.stderr)
        sys.exit(1)


def section(patterns: dict, name: str) -> dict:
    """取顶层分区字典，缺失返回 {}。"""
    if not isinstance(patterns, dict):
        return {}
    val = patterns.get(name)
    return val if isinstance(val, dict) else {}


def get(patterns: dict, name: str, key: str, default=None):
    """取 分区.键 的值，缺失或类型不对返回 default。"""
    return section(patterns, name).get(key, default)
