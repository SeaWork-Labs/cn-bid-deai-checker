# 变更记录（CHANGELOG）

本项目（cn-bid-deai-checker · 投标文件去AI味）所有版本的变更记录。

版本规则：**规则/检测逻辑变更 → 升 minor**（如 1.2.3 → 1.3.0）；**工程化/文档/修复不新增规则 → 升 patch**（如 1.2.3 → 1.2.4）。**主版本号 8→1 平移说明**：8.x 系列（v8.1.0～v8.2.2）仅将首位改为 1、后两位编号延续（v8.2.2 之后即 v1.2.3），8.x 历史条目原名保留作记录、不更名。

---

## v1.2.3（2026-09-03）— 主版本号 8→1 平移 + 检测能力扩充（9 项新检测）

### 版本号平移说明
- **仅首位变更：8 → 1，后两位沿用 8.x 编号节奏**。v8.2.2（2026-09-01，skillhub 已发布）为平移前最后一版；本版相当于原编号线顺延的 v8.2.3，主号改 1 即为 **v1.2.3**。8.x 历史条目（v8.1.0～v8.2.2）原名保留于下文，不更名。
- 同步变更：`SKILL.md`、`_meta.json`、`scripts/README.md` 全部改为 v1.2.3。

### 新增（9 项检测能力）
- **`check_forbidden.py`（FAIL，词汇层）**：
  - 聊天符号/颜文字残留：`chat_symbols`（":-)"、":("、"^_^"、"QAQ"、"Orz" 等 15 个），re.escape 全词匹配
  - emoji 残留：仅检 1F000-1FAFF/1F600-1F64F/FE0F/2764 区间（**排除 2600-27BF 符号区**，避免与标书 ★☆☑ 冲突误报）
  - 编辑/模板占位符残留：`placeholder_artifacts`（【待补充】/【待插入】/【待完善】/【占位】/此处插入/待插入/TODO/TBD/Lorem ipsum/`{{` 等）
- **`check_density.py`（WARNING，词汇/宣讲层）**：
  - 四字格堆砌：42 个公文/宣讲四字格（多措并举/精准发力/统筹推进/走深走实/见行见效/久久为功…），密度 >1.5/千字
  - 括号夹注密度：中文/英文括号夹注计数，>3.0/千字
  - 段首连接词占比：同时/此外/另外/其次…17 词，≥6 段且 >30% 段落以此开头
  - 空话段：≥80 字但无数字/无引号/无书名号/无括号的长段，≥3 段
- **`check_structure.py`（WARNING，模板/结构层）**：
  - 机械排比三连：[化性式型] 尾缀词三连（如"标准化、规范化、精细化"），≥2 组
  - 交叉引用断链："见第X章/见X.Y节/图X-Y/表X-Y" 指向不存在的编号标题（仅当文档存在编号标题时启用，防无编号散文误报）
- **`docx_rewrite.py scan` 全局警告（模板层）**：
  - **空壳表格**：XML 层解析 w:tbl/w:tc，空/占位单元格 >50% 且总格数 ≥6 → 表头齐但无实质数据的 AI/模板生成特征

### 规则库
- `scripts/patterns.json` **v2.1.0 → v2.2.0**：新增 `check_forbidden.chat_symbols/placeholder_artifacts`、`check_density.four_char_idioms/paragraph_start_connectors`（+6 项阈值：four_char_density_limit/paren_density_limit/para_connector_ratio/para_connector_min_paragraphs/empty_para_chars/empty_para_min）、`check_structure.parallel_patterns`（+parallel_triad_min）、顶层 `docx_table_checks` 分区（empty_cell_ratio/min_total_cells/placeholder_cells）
- 所有新增检测均从 patterns.json 读取（规则单源），脚本内硬编码仅兜底

### 测试
- tests/ 111 → **131 条**：新增 `TestChatAndPlaceholderDetections`（4）、`TestNewDensityDetections`（5）、`TestParallelAndXrefDetections`（5）、`TestEmptyTables`（6）+ docx 表格构造 helpers
- 修正 2 条测试数据边界：空话段文本须 ≥80 字、占位符表占位比须 >50%（均因初版测试数据不够阈值而误 FAIL，非实现 bug）

### 变更文件
`scripts/patterns.json`、`scripts/check_forbidden.py`、`scripts/check_density.py`、`scripts/check_structure.py`、`scripts/docx_rewrite.py`、`tests/test_check_forbidden.py`、`tests/test_check_density.py`、`tests/test_check_structure.py`、`tests/test_docx_rewrite.py`、`SKILL.md`（版本 1.2.3）、`_meta.json`（1.2.3）、`CHANGELOG.md`、`scripts/README.md`

### 未落地（需 LLM 或招标上下文，明确裁剪）
- 语义层 7 项（原 rules-audit.md 待 LLM 项：逻辑自洽/承诺兑现度/技术真实度等）
- 招标文件比对类检测（需提供招标原文）
- 人味锚点评分（需人工标注样本）

---

## v8.2.2（2026-09-01）— 工程化补强（P2）

### 新增
- **`tests/` 单元测试套件，111 条用例**，纯标准库 `unittest`、零第三方依赖，覆盖全部核心模块：
  - `test_pattern_utils.py`：规则库加载 / section / get 缺失语义
  - `test_file_reader.py`：txt/md/docx 读取、损坏 docx、不支持格式、文件不存在
  - `test_detect.py`：16 个分类命中、superlative_claims 消费（v8.2.1 修复回归）、死类别移除、权重、严重度边界
  - `test_check_forbidden.py` / `test_check_density.py` / `test_check_structure.py`（含文学化表达+段尾雷同回归）/ `test_check_data.py`（含人员配置+工作量）/ `test_check_consistency.py`（含承诺越界+分包）/ `test_check_cross_chapter.py`
  - `test_transform.py`：替换/删除/引用清除/引号/破折号 + list 词表防崩溃回归
  - `test_docx_rewrite.py`：三段式端到端（scan → 勾选 → apply 保留格式）、selection 模式解析、坏 docx
  - `test_cli_blackbox.py`：黑盒冒烟——detect.py --json 结构、6 脚本退出码语义（FAIL=2/WARNING=1/PASS=0）、run_checks.py 编排、docx_rewrite scan 产物完整性
- **`CHANGELOG.md`**：全版本变更记录（本文件）
- 运行方式：skill 根目录执行 `python -m unittest discover -s tests -v`

### 修复（均由测试暴露）
- **`transform.py` 崩溃 bug（P0）**：`filler_phrases` / `bid_specific_jargon` 的 `patterns` 在 patterns.json 中是 **list**，但 `transform()` 把它当 dict 传给 `apply_replacements()`（内部调 `.items()`）→ **任何包含填充短语/黑话的文本调用 transform 必然崩溃**。新增 `to_delete_map()` 统一将词列表转为删除映射；招投标黑话仅替换 `replacements` 中有映射的词，无映射词不自动动。
- **`transform.py` 中文边界 bug（P1）**：`replace_bounded()` 对无空格/无标点结尾的词用 `\b` 边界，但 **`\b` 对 CJK 字符永远不匹配**（"赋能"出现在"赋能客户"中时永不替换）→ 含中文的词改为直接 `re.escape` 替换（与含空格分支语义一致）。
- **`transform.py` 句首标点残留（P2）**：删除填充短语后留下句首逗号（"，平台…"）→ `clean_text` 增加句首标点清理（行首/句号类标点后的逗号顿号分号）。
- **`docx_rewrite.py` 异常归一化（P1）**：`parse_docx_paragraphs()` 对损坏 docx 抛 `zipfile.BadZipFile`（CLI 直接栈溢出）→ 统一转 `ValueError`，与 `file_reader` 行为一致。

### 变更文件
`scripts/transform.py`、`scripts/docx_rewrite.py`、`SKILL.md`（版本 8.2.2）、`_meta.json`（8.2.2）、新增 `tests/`（10 文件）、新增 `CHANGELOG.md`

---

## v8.2.1（2026-09-01）— 规则库补全 + 逐条核对 + 发布

### 新增
- 宣讲层补全：文学化表达 5 子类（文学因果链/政策口号/比喻评论/方案宣讲腔/铺陈连接）→ `check_structure.py` 检测 #8
- 模板层补全：段尾雷同（连续 ≥2 段命中同一结尾骨架，5 类骨架）→ `check_structure.py` 检测 #9
- 数据层补全：人员配置不合理（人数/模块数 > 8）→ `check_data.py` 检测 #9
- 一致层补全：承诺越界（8 词）、分包/联合体提示（6 词）→ `check_consistency.py` 检测 #9/#10
- 宣传腔词库补「万无一失」
- `references/rules-audit.md`：以 detection-rules.md 为权威的 55 条规则逐条核对报告

### 修复
- **detect.py 引擎缺口**：`superlative_claims` 此前 JSON 有词库但引擎不消费 → 补 `find_matches` + breakdown + 显示名「绝对化表述」；权重 severity_weights=3
- **detect.py 死类别**：移除 `copula_avoidance` / `hedging_phrases`（JSON 无此分区）
- **check_structure.py 误报**：`literary_expressions` 的 `description` 键被当词表逐字扫描（"宣""讲"单字误报）→ 非 list 键跳过
- 发布前清理：删除 `test_data/AI味样本.docx`（skillhub 拒绝 .docx 二进制），保留 `make_sample.py` 可再生成

### 发布
- v8.2.1 已发布到 skillhub（skillId 89322，versionId 280411）

---

## v8.2.0（2026-09-01）— 规则单源化 + docx 保留格式改写

### 规则单源化（P0-2）
- 六层规则全部收敛到 `scripts/patterns.json`（新增 6 个 check 分区：`check_forbidden/check_density/check_structure/check_data/check_consistency/check_cross_chapter`）
- 共享加载器 `scripts/pattern_utils.py`：`load_patterns()` / `section()` / `get()`；脚本内硬编码仅作兜底默认
- 6 个 check_*.py 全部改读 JSON，输出/退出码不变，run_checks.py 回归无变化

### docx 保留格式改写（P1）
- 新增 `scripts/docx_rewrite.py`（纯标准库 zipfile+ElementTree，零第三方依赖）
- 三段式工作流：`scan` 生成 AI味清单（findings.json + HTML 报告 + selection.example.json）→ 客户勾选（编号/全改/只改P0/不改）→ `apply` 只改选中项
- 三类 fix_type：`delete`（自动删除）/ `replace`（自动替换）/ `manual`（人工改写，不自动）
- 跨 run 短语自动跳过记录；格式保留（字体/加粗/表格）

### 新增规则
- 模板层「标签化拆解」（定位是/能力包括/价值是）
- 数据层「周期与工作量不匹配」（人天/月 > 200）

---

## v8.1.3（2026-08-07）— 六层检测体系

- 六层检测：词汇 / 模板 / 内容 / 宣讲 / 数据 / 一致
- 6 个校验脚本拆分：check_forbidden / check_density / check_structure / check_data / check_consistency / check_cross_chapter
- 统一编排器 `run_checks.py`：黑盒 subprocess 调度，一键输出六层报告
- 测试用例 27→37 条，边界错误提示 12 条
- 修复 detect.py 发布版两个崩溃 bug（find_dict_matches vs list、print_report KeyError）

---

## v8.1.0 及更早

- v8.1.x：词汇层 + 内容层检测（detect.py），transform.py 自动改写，支持 txt/md/docx
- 本机旧版 v4.0 残卷已归档为 `投标文件去AI味skill_archive_v4/`，以 skillhub 版为唯一源
