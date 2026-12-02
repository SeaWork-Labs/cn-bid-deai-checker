# scripts/ 目录说明（v1.2.3）

本目录包含 **13 个脚本 + 1 个规则库**（`patterns.json`）。

---

## 单元测试（v1.2.3 起 131 条）

- 测试套件在 `../tests/`（skill 根目录下），**131 条用例**（v1.2.3 由 111 条扩至），纯标准库 `unittest`，零第三方依赖。
- 覆盖：pattern_utils / file_reader / detect / 6 个 check_* / check_cross_chapter / transform / docx_rewrite（三段式端到端）/ CLI 黑盒冒烟（退出码语义 FAIL=2/WARNING=1/PASS=0）。
- 运行方式（在 skill 根目录执行）：

  ```bash
  python -m unittest discover -s tests -v
  ```

- v8.2.2 由测试暴露并修复 3 个 bug：`transform.py` list 词表 `.items()` 崩溃、`\b` 对中文无效、`docx_rewrite.py` BadZipFile 未归一化。
- v1.2.3 新增 20 条用例覆盖 9 项新检测（聊天符号/占位符/emoji、四字格/括号/段首连接词/空话段、排比三连/交叉引用断链、空壳表格）。
- 全版本变更见 `../CHANGELOG.md`。

---

## 统一入口（推荐）

| 脚本 | 功能 |
|------|------|
| `run_checks.py` | **六层检测统一编排器**：黑盒运行 `detect.py` + 全部 6 个 `check_*.py`，一键输出六层报告 |

用法：
- 单文件：`python3 run_checks.py 技术方案.docx --doc-type technical`
- 多文件：`python3 run_checks.py 文件1.docx 文件2.docx`（自动含跨章重复检测）

---

## docx 保留格式改写（先检测 → 客户确认 → 再改写）

| 脚本 | 功能 |
|------|------|
| `docx_rewrite.py` | **docx 三段式工作流**：`scan` 生成 AI味清单（findings.json + HTML 报告 + 示例勾选）→ 客户勾选 → `apply` 只改选中项，保留原格式输出新 docx；scan 全局警告含**空壳表格检测**（XML 层，v1.2.3） |

用法：
- 扫描出清单：`python3 docx_rewrite.py scan 投标方案.docx --doc-type technical`
- 按勾选改写：`python3 docx_rewrite.py apply 投标方案.docx --selection selection.json -o 投标方案_去AI味.docx`
- 快捷勾选：`--select-all`（全改自动项）/ `--select-p0`（只改 P0）/ `--select-none`（不改）
- 人工改写项（manual）**不会**被自动改动，仅提示。

> 🔴 红线：先检测、后批准、再改写。`scan` 只出清单不动原文；只有客户确认后才 `apply`。

---

## 主检测（词汇层 + 内容层）

| 脚本 | 功能 |
|------|------|
| `detect.py` | 词汇/内容层检测，输出标注版/清单版/JSON，按文档类型给阈值评分 |
| `transform.py` | 纯文本改写（.txt/.md 场景；docx 请用 `docx_rewrite.py`） |
| `compare.py` | 改写前后对比分析（AI 得分变化） |
| `file_reader.py` | 文件读取，支持 .txt/.md/.docx |

---

## 校验脚本（黑盒运行）

| 脚本 | 对应层 | 功能 | 命中级别 |
|------|--------|------|----------|
| `check_forbidden.py` | 词汇扩展 | 元叙述 / AI连接词 / 空泛响应 / 自问自答 / 礼貌AI腔 / 聊天符号 / 占位符残留 / emoji（v1.2.3） | FAIL（P0） |
| `check_density.py` | 词汇扩展 | 套话 / "将"字承诺 / 名词化 / "进行"冗余 / 破折号密度 / 四字格堆砌 / 括号夹注 / 段首连接词 / 空话段（v1.2.3） | WARNING |
| `check_structure.py` | 模板层 | 段首雷同 / 句长过匀 / 项目符号过多 / 弱机制段落 / 连接词链条 / 宏大叙事 / 标签化拆解 / 宣讲层文学化表达 / 段尾雷同（v8.2.1） / 排比三连 / 交叉引用断链（v1.2.3） | WARNING（链条/结尾为 P0） |
| `check_data.py` | 数据层 | 无来源数字 / 完美整数 / 资质无证明 / "某"字案例 / "将"字承诺 / 自问自答 / 周期与工作量不匹配 / 人员配置不合理（v8.2.1） | FAIL/P1 |
| `check_consistency.py` | 一致层 | 结构均匀性 / 前后矛盾 / 人类特征缺失 / 过度呼应 / 承诺越界 / 分包联合体（v8.2.1） | WARNING |
| `check_cross_chapter.py` | 跨章 | 多文件相同句子重复检测 | WARNING |

> **执行纪律**：校验脚本黑盒运行，禁止读源码。FAIL 必须修复，WARNING 结合上下文判断。

---

## 规则单源化

- **`patterns.json` 是唯一规则源**：所有检测/校验脚本统一从 `pattern_utils.py` 读取。
- 六层规则集中在 `patterns.json` 的顶层分区：`check_forbidden` / `check_density` / `check_structure` / `check_data` / `check_consistency` / `check_cross_chapter`。
- v1.2.3：`patterns.json` 升 **v2.2.0**，新增 chat_symbols / placeholder_artifacts / four_char_idioms / paragraph_start_connectors / parallel_patterns 词表与阈值、顶层 `docx_table_checks`（空壳表格参数）。
- 改规则只动 `patterns.json` 一处；脚本内硬编码仅作兜底默认（分区缺失时不崩溃）。
- 共享加载工具：`pattern_utils.py`（`load_patterns()` / `section()` / `get()`）。
- 规则库与权威文档的逐条核对结论见 `../references/rules-audit.md`（v8.2.1；v1.2.3 新检测不在该 55 条核对范围内，属独立新增）。
