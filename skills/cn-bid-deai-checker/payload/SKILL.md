---
name: cn-bid-deai-checker
version: 1.2.3
description: 投标文件技术方案去AI味六层检测与改写工具。仅适用于投标文件的技术方案章节（不含实施方案、商务标、公司介绍），检测并消除AI写作痕迹（词汇/模板/内容/宣讲/数据/一致六层），含6个校验脚本（check_forbidden/check_density/check_structure/check_data/check_consistency/check_cross_chapter）与docx保留格式改写（docx_rewrite.py：先出AI味清单→客户勾选→只改选中项），输出标注版或改写版报告。触发词：投标文件技术方案去AI味、标书技术方案检测、投标技术方案自查、降AI味、改得像人写的。禁止用于：非投标文件、图片/扫描件、商务标书、公司介绍、合同协议。
allowed_tools: ["Read", "Write", "Edit", "Search", "Grep", "exec"]
slug: cn-bid-deai-checker
displayName: 投标文件去AI味
---

# 投标文件去AI味 v1.2.3

> **v1.2.3 · 2026-09-03** — 版本号主号 8→1 平移 + 检测能力扩充（9 项新检测）
> - **版本号调整：主版本号 8 → 1（仅第一位变更，后两位沿用 8.x 既有编号节奏）**。8.2.2（2026-09-01，skillhub 已发布）为平移前最后一版；平移后编号延续：本版相当于原编号线上的下一版 8.2.3，主号改 1 即为 **1.2.3**。历史版本见下方 CHANGELOG 摘要与 `CHANGELOG.md`，8.x 历史条目不更名、仅作记录。
> - **新增 9 项可落地检测**（正则/统计/XML 可实现，无 LLM/招标原文依赖）：
>   - `check_forbidden.py`（FAIL）：聊天符号/颜文字残留（":-)"、"^_^"、"QAQ"、"Orz" 等）、emoji 残留（1F000-1FAFF/1F600-1F64F/FE0F/2764 区间，排除 2600-27BF 符号区防 ★☆☑ 误报）、编辑/模板占位符残留（【待补充】/【占位】/待插入/TODO/TBD/Lorem ipsum/`{{` 等）
>   - `check_density.py`（WARNING）：四字格堆砌（>1.5/千字）、括号夹注密度（>3.0/千字）、段首连接词占比（≥6 段且 >30%）、空话段（≥80 字且无数字/引用/专名，≥3 段）
>   - `check_structure.py`（WARNING）：机械排比三连（[化性式型] 尾缀词 ≥2 组三连）、交叉引用断链（"见第X章/见X.Y节/图X-Y/表X-Y" 指向不存在的编号标题）
>   - `docx_rewrite.py scan` 全局警告：**空壳表格**（XML 层解析 w:tbl，空/占位单元格 >50% 且总格数 ≥6 → 表头齐但无实质数据的 AI/模板生成特征）
> - **规则库同步**：`scripts/patterns.json` 升 v2.2.0，新增 `check_forbidden` 的 chat_symbols/placeholder_artifacts、`check_density` 的 four_char_idioms/paragraph_start_connectors + 6 项阈值、`check_structure` 的 parallel_patterns + 阈值、顶层 `docx_table_checks` 分区
> - **测试同步**：tests/ 131 条（新增 20 条覆盖 9 项新检测，含空话段/占位符边界数据修正）
> - **v8.2.2 · 2026-09-01** — 工程化补强：单元测试 + CHANGELOG（P2 落地）
> - **新增 `tests/` 单元测试套件（111 条，纯标准库 unittest，零第三方依赖）**：覆盖 pattern_utils / file_reader / detect / 6 个 check_* / check_cross_chapter / transform / docx_rewrite（三段式端到端）/ CLI 黑盒冒烟（退出码语义 FAIL=2/WARNING=1/PASS=0）
> - **修复 transform.py 两个崩溃 bug**：① `filler_phrases`/`bid_specific_jargon` 的 `patterns` 为 list 被当 dict 调 `.items()` → 任何含填充短语/黑话的文本 transform 必崩；新增 `to_delete_map()` 统一转删除映射，黑话仅替换有映射词
> - **修复 transform.py `\b` 中文边界 bug**：`\b` 对 CJK 永远不匹配（"赋能"在"赋能客户"中永不替换）→ 含中文词改直接 re.escape 替换
> - **修复 transform.py 句首标点残留**：删除填充短语后留下句首逗号（"，平台…"）→ `clean_text` 增加句首标点清理
> - **修复 docx_rewrite.py 异常归一化**：`parse_docx_paragraphs` 对损坏 docx 抛 `zipfile.BadZipFile`（CLI 栈溢出）→ 统一转 `ValueError`
> - **新增 `CHANGELOG.md`** 全版本变更记录
> - 运行方式：`python -m unittest discover -s tests -v`（从 skill 根目录）
> - **v8.2.1 · 2026-09-01** — 规则库补全 + 逐条核对（对照 detection-rules.md）
> - **宣讲层补全**：文学化表达 5 子类落地（文学因果链/政策口号/比喻评论/方案宣讲腔/铺陈连接）→ `check_structure.py` 新检测
> - **模板层补全**：段尾雷同（连续≥2段命中同一结尾骨架）→ `check_structure.py` 新检测
> - **数据层补全**：人员配置不合理（人数/模块数 > 8）→ `check_data.py` 新检测
> - **一致层补全**：承诺越界、分包/联合体提示（需人工核对招标）→ `check_consistency.py` 新检测
> - **引擎修正**：detect.py 补消费 `superlative_claims`（绝对化表述此前 JSON 有词库但引擎不读）；移除 `copula_avoidance`/`hedging_phrases` 死类别
> - 宣传腔词库补「万无一失」；新增 `references/rules-audit.md` 逐条核对报告（55 条规则核对结论）
> - **v8.2.0 · 2026-09-01** — 规则单源化 + docx 保留格式改写（三段式：先检测 → 客户确认 → 再改写）
> - **规则单源化**：六层规则全部收敛到 `patterns.json`（`check_forbidden/check_density/check_structure/check_data/check_consistency/check_cross_chapter` 六个分区），改规则只动一处 JSON；共享加载 `pattern_utils.py`
> - **docx 保留格式改写**：新增 `docx_rewrite.py`——`scan` 生成 AI味清单（HTML 报告+JSON）→ 客户勾选 → `apply` 只改选中项，保留字体/加粗/表格原格式
> - 新增落地规则：模板层「标签化拆解」、数据层「周期与工作量不匹配」
> - v8.1.3（2026-08-07）：六层检测体系，测试用例 27→37 条，边界错误提示 12 条

## 适用范围（Scope）

**仅限投标文件技术方案章节。**

| 适用 | 不适用 |
|------|--------|
| 投标技术方案正文各章节 | 实施方案、商务标、价格分 |
| 系统架构设计、功能方案 | 公司介绍、项目团队 |
| 技术选型、项目案例 | 售后服务、质量保障 |
| 投标自查、投后改写 | 合同协议、图片扫描件 |

> 商务/资质/财务章节含法定格式用语（投标人声明、法定代表人等），**不检测**。

---

## 何时触发

当用户说（或包含）以下内容时激活本技能：
- "投标文件技术方案去AI味"、"标书技术方案去AI味"
- "检测标书里的AI痕迹"、"技术方案自查"
- "降AI味"、"改得像人写的"
- 上传投标技术方案文件要求检测或改写

---

## 核心检测体系

**六层 × 三级优先级 = 42类AI痕迹**

| 层面 | P0（直接暴露AI）| P1（空洞/模板化/编造）| P2（建议优化）|
|------|----------------|-----------------|--------------|
| 词汇层 | AI引用标记、机器人残留、Markdown残留、自问自答、礼貌AI腔 | 空洞夸大、宣传腔调、绝对化、"将"字承诺 | 填充短语、名词化堆砌、"进行"冗余 |
| 模板层 | 连接词骨架×2段、起句/结尾雷同 | 标签化拆解、交叉验证失败 | 保形去壳 |
| 内容层 | 空洞案例、完美方案 | 技术选型无理由 | — |
| 宣讲层 | 文学化/元叙述/节末总结段 | 万能承诺无链路 | 机制词过度复用 |
| 数据层 | — | 无来源数字、完美整数、资质无证明、"某"字案例 | 周期人员不匹配 |
| 一致层 | 前后矛盾 | 章节篇幅均衡、段落长度均匀、缺约束/风险/引用 | 标题层级完美、表格空洞、过度呼应 |

> **P0 必须处理。P1 结合招标上下文判断。P2 建议优化，用户决定。**

> 🔴 **硬性红线：先检测，后批准，再改写。**
> 第一轮只做检测并输出修改意见（标注版/清单版），**绝对不得直接修改原文**。
> 只有用户明确说"可以改/允许修改"后，才进入改写。

> **v8.1 核心升级：从"抓 AI 痕迹"到"验人类特征"**
> - 新增数据层：检测编造数字、完美整数、无证明资质
> - 新增一致层：检测结构过度均匀、前后矛盾、人类特征缺失
> - 词汇层扩展："将"字承诺、自问自答、礼貌 AI 腔、名词化堆砌

详细规则见 [references/detection-rules.md](references/detection-rules.md)。
逐条核对结果见 [references/rules-audit.md](references/rules-audit.md)。

---

## 工作流（Workflow）

```
用户输入技术方案
    ↓
STOP-1：确认检测范围（章节/优先级/输出格式）— 未确认不得开始
    ↓
按章节白名单过滤（商务/资质/财务跳过）
    ↓
文件大小检查：>100页 → 自动按章节分段，每段≤30页
    ↓
六层检测（词汇→模板→内容→宣讲→数据→一致）
    ↓
STOP-2：P0命中数/总段数 > 30% → 暂停，等用户确认
    ↓
CHECK-2：输出检测报告（标注版 / 清单版）
    ↓
🔴 暂停 —— 提交修改意见，等用户批准
    ├─ 用户未批准 → 只交付检测报告，流程结束
    └─ 用户批准 "可以改" → 进入改写
    ↓
CHECK-2b：确认输出格式（标注版 / 改写版 / 清单版）
    ↓
改写：仅改标记句，保留正常句
    ↓
CHECK-4：用户中途变更需求？→ 列出影响，等确认
    ↓
CHECK-5：运行校验脚本（6个脚本全部运行）
    ↓
STOP-3：脚本FAIL → 必须修复，不得宣称完成
    ↓
输出报告
```

---

## 改写方法（Rewrite）

见 [references/rewrite-guide.md](references/rewrite-guide.md)。

**核心：招标响应锚定**

改写后，评委要能拿着这段话对照招标要求打分。量化指标只搬招标已有数字，不编造。

---

## 校验与自检

见 [references/self-check.md](references/self-check.md)。

校验脚本执行黑盒纪律：运行 `scripts/check_forbidden.py`、`scripts/check_density.py`、`scripts/check_structure.py`、`scripts/check_data.py`、`scripts/check_consistency.py`、`scripts/check_cross_chapter.py`，禁止读源码。FAIL 必须修，WARNING 结合上下文判断。

**统一入口（推荐）：** 用 `scripts/run_checks.py <file> [--doc-type technical]` 一键跑完 `detect.py` + 全部 6 个校验脚本，并汇总六层报告，避免分别手动执行。多文件场景：`run_checks.py 文件1 文件2`（自动含跨章重复检测）。

**规则单源：** 六层规则统一存于 `scripts/patterns.json`（`check_*` 六个分区 + `docx_table_checks`），由 `scripts/pattern_utils.py` 统一加载。改规则只动 JSON 一处，不要改脚本内的兜底默认值。

---

## docx 保留格式改写

对 .docx 投标方案直接改写并**保留原格式**（字体/加粗/表格/样式），流程强制三段式：

```
python scripts/docx_rewrite.py scan 投标方案.docx --doc-type technical
    ↓ 生成：AI味清单.html（客户可读）+ findings.json + selection.example.json
🔴 暂停 —— 把 AI味清单 交给客户/用户确认
    ├─ 客户回复编号（如：改 1,3,5）或 全改 / 只改P0 / 不改
    └─ 写入 selection.json（mode: all|p0|ids）
python scripts/docx_rewrite.py apply 投标方案.docx --selection selection.json -o 投标方案_去AI味.docx
    ↓ 只改勾选项，人工改写项（manual）不自动动
```

要点：
- `scan` **只出清单，绝不动原文**（红线）。
- 自动处理三类：`delete`（直接删除 AI 残留/填充短语）、`replace`（黑话替换/破折号）、`manual`（仅提示，需人工改写）。
- 跨 run 短语（一个词被 Word 拆到多个格式片段）自动跳过并记录，提示人工。
- 改写后建议对输出文件重跑 `run_checks.py` 验证 AI 味下降。

---

## 检查点速查

| 编号 | 触发条件 | 动作 |
|-----|---------|------|
| 🔴 STOP-1 | 未确认检测范围 | 必须先问3个问题 |
| 🔴 STOP-2 | P0占比 > 30% | 暂停，等用户确认 |
| 🟡 CHECK-2 | 输出报告前 | 确认格式（标注/改写/清单）|
| 🔴 APPROVE | 检测完成、未获授权 | **只交付检测报告，不得改写** |
| 🟡 CHECK-2b | 用户授权改写后 | 确认输出格式 |
| 🟡 CHECK-4 | 用户中途变更需求 | 列出影响，等确认 |
| 🟡 CHECK-5 | 改写完成后 | 运行校验脚本 |
| 🔴 STOP-3 | 脚本FAIL | 必须修复后才算完成 |

---

## AI味的六个本质（前三个：废话/模板/修辞）

1. **废话填充**：删掉后读者没少知道任何信息
2. **句式骨架**：换掉模块名后这段话仍成立 → 模板化
3. **修辞外壳**：去掉包装后几乎没有实质内容

## AI味的后三个本质（验人类特征）

4. **编造数据**：数字无出处、资质无证明 → 数据层
5. **过度完美**：结构均匀、数字整数、无矛盾无风险 → 一致层
6. **人类特征缺失**：无约束、无风险、无引用 → 一致层

判断法：**换掉对象名，这段话还能用吗？能 → 模板化。
这段数字有出处吗？没 → 数据层。这段像不像真人写的？太完美 → 一致层。**

