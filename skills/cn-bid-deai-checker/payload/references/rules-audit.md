# 六层规则逐条核对报告（v8.2.1）

> 核对基准：`references/detection-rules.md`（权威规则库）  
> 核对对象：`scripts/patterns.json`（唯一规则源） + 全部检测/校验脚本  
> 核对日期：2026-09-01 ｜ 结论版本：v8.2.1
>
> **注记（v1.2.3，2026-09-03）**：本报告核对范围限于 detection-rules.md 的 55 项权威规则。v1.2.3 新增的 9 项检测（聊天符号/占位符/emoji、四字格堆砌/括号夹注/段首连接词/空话段、排比三连/交叉引用断链、docx 空壳表格）**不在本报告范围内**，属独立新增能力，规则与阈值见 `patterns.json`（v2.2.0）对应分区。
>
> 结论摘要：**权威文档规则共 43 项，已落地 34 项，本次补全 9 项（宣讲层 5 项 + 段尾雷同 + 人员配置 + 承诺越界/分包提示 + 绝对化表述消费），其余为语义类规则需人工/大模型判断。**

---

## 一、词汇层（15 项）

| # | 规则 | 优先级 | JSON 分区 | 消费方 | 状态 |
|---|------|--------|-----------|--------|------|
| 1 | AI 引用标记 | P0 | `citation_bugs` | detect.py / docx_rewrite.py | ✅ 落地 |
| 2 | 机器人对话残留 | P0 | `chatbot_artifacts` | detect.py / docx_rewrite.py | ✅ 落地 |
| 3 | Markdown 残留 | P0 | `markdown_artifacts` | detect.py / docx_rewrite.py | ✅ 落地 |
| 4 | 知识截止声明 | P0 | `knowledge_cutoff` | detect.py / docx_rewrite.py | ✅ 落地 |
| 5 | 意义夸大 | P1 | `significance_inflation` | detect.py / docx_rewrite.py | ✅ 落地 |
| 6 | 宣传腔调 | P1 | `promotional_language` | detect.py / docx_rewrite.py | ✅ 落地（v8.2.1 补「万无一失」） |
| 7 | 绝对化表述 | P1 | `superlative_claims` | detect.py / docx_rewrite.py | ✅ 落地（**v8.2.1 补 detect.py 消费**，此前 JSON 有词库但引擎不读） |
| 8 | 公式化结尾 | P1 | `generic_conclusions` | detect.py / docx_rewrite.py | ✅ 落地 |
| 9 | AI 连接词/填充短语 | P2 | `ai_vocabulary` / `filler_phrases` | detect.py 全表；check_forbidden 取 6 个高频 | ✅ 落地 |
| 10 | 自问自答句式 | P0 | `check_forbidden.self_qa_patterns` | check_forbidden / check_data / docx_rewrite | ✅ 落地 |
| 11 | 礼貌性 AI 腔 | P0 | `check_forbidden.polite_ai` | check_forbidden / check_data / docx_rewrite | ✅ 落地 |
| 12 | 「将」字承诺密度 | P1 | `check_density.jiang_verbs` | check_density / check_data / docx_rewrite | ✅ 落地 |
| 13 | 名词化堆砌 | P2 | `check_density.xing_whitelist` | check_density / docx_rewrite | ✅ 落地 |
| 14 | 「进行」冗余动词 | P2 | `check_density.jinxing_verbs` | check_density / docx_rewrite | ✅ 落地 |
| 15 | 破折号/引号密度 | P2 | `check_density.thresholds` | check_density / docx_rewrite | ✅ 落地 |

## 二、模板层（6 项）

| # | 规则 | 优先级 | JSON 分区 | 消费方 | 状态 |
|---|------|--------|-----------|--------|------|
| 16 | 连接词链条 | P0 | `check_structure.frame_connectors` | check_structure | ✅ 落地 |
| 17 | 起句雷同 | P0 | `check_structure.thresholds.paragraph_start_ratio` | check_structure | ✅ 落地 |
| 18 | 结尾雷同 | P0 | `check_structure.ending_patterns`（v8.2.1 新增） | check_structure | ✅ **v8.2.1 补全** |
| 19 | 标签化拆解 | P1 | `check_structure.tag_style_labels` | check_structure | ✅ 落地 |
| 20 | 交叉验证 | P1 | — | — | 📋 语义判断（替换模块名看是否仍成立），无法正则落地，需人工/大模型 |
| 21 | 保形去壳 | P2 | — | — | 📋 语义判断，需人工/大模型 |

## 三、内容层（3 项）

| # | 规则 | 优先级 | 落地 | 状态 |
|---|------|--------|------|------|
| 22 | 空洞案例 | P0 | 语义判断；数字缺失由 check_data 无来源数字部分覆盖 | 📋 人工/大模型 |
| 23 | 完美方案 | P0 | `check_data.thresholds.perfect_int_*`（完美整数倾向） | ✅ 落地（正则可覆盖部分） |
| 24 | 技术选型空洞 | P1 | — | 📋 语义判断，提示补充选型依据 |

## 四、宣讲层（11 项）

| # | 规则 | 优先级 | JSON 分区 | 消费方 | 状态 |
|---|------|--------|-----------|--------|------|
| 25 | 宏大叙事 | P0 | `check_structure.grand_narrative` | check_structure | ✅ 落地（按密度触发） |
| 26 | 文学因果链 | P0 | `check_structure.literary_expressions.文学因果链` | check_structure | ✅ **v8.2.1 补全** |
| 27 | 政策/产品口号 | P0 | `check_structure.literary_expressions.政策口号` | check_structure | ✅ **v8.2.1 补全** |
| 28 | 比喻评论 | P0 | `check_structure.literary_expressions.比喻评论` | check_structure | ✅ **v8.2.1 补全** |
| 29 | 方案宣讲腔 | P0 | `check_structure.literary_expressions.方案宣讲腔` | check_structure | ✅ **v8.2.1 补全** |
| 30 | 铺陈连接 | P0 | `check_structure.literary_expressions.铺陈连接` | check_structure | ✅ **v8.2.1 补全**（「正是…转化为…」因「转化为」在政务行文极常见、误报率高，未纳入，标注人工判断） |
| 31 | 元叙述 | P0 | `check_forbidden.meta_narrative` | check_forbidden / docx_rewrite | ✅ 落地（FAIL） |
| 32 | 节末总结段 | P0 | `ai_vocabulary` / `filler_phrases`（综上所述/由此可见等） | detect.py / check_forbidden | ✅ 落地 |
| 33 | 万能承诺无执行链路 | P1 | — | — | 📋 语义判断（谁做/做什么/怎么做/留痕） |
| 34 | 抽象优势无评审证据 | P1 | — | — | 📋 语义判断（写配置项/操作步骤/验收材料） |
| 35 | 机制词过度复用 | P2 | `check_density.mechanism_words` + 阈值 | check_density | ✅ 落地 |

## 五、数据层（6 项）

| # | 规则 | 优先级 | JSON 分区 | 消费方 | 状态 |
|---|------|--------|-----------|--------|------|
| 36 | 无来源数字 | P1 | `check_data.number_unit_regex` | check_data | ✅ 落地（不自动删除，标注来源状态） |
| 37 | 完美整数倾向 | P1 | `check_data.thresholds.perfect_int_*` | check_data | ✅ 落地 |
| 38 | 资质证书无证明 | P1 | `check_data.cert_keywords` / `cert_proof` | check_data | ✅ 落地 |
| 39 | 「某」字头编造案例 | P2 | `check_data.mou_heuristics` | check_data | ✅ 落地 |
| 40 | 周期与工作量不匹配 | P2 | `check_data.workload_heuristics` + 阈值 | check_data | ✅ 落地（v8.2 起） |
| 41 | 人员配置不合理 | P2 | `check_data.staffing_heuristics` + 阈值 | check_data | ✅ **v8.2.1 补全**（人数/模块数 > 8 → 提示） |

## 六、一致层 + 真实感（11 项）

| # | 规则 | 优先级 | JSON 分区 | 消费方 | 状态 |
|---|------|--------|-----------|--------|------|
| 42 | 章节篇幅均衡 | P1 | `check_consistency.thresholds.section_len_cv_limit` | check_consistency | ✅ 落地 |
| 43 | 小节数量均匀 | P1 | `check_consistency.thresholds.subsection_var_limit` | check_consistency | ✅ 落地 |
| 44 | 段落长度均匀 | P1 | `check_consistency.thresholds.para_len_cv_limit` | check_consistency | ✅ 落地 |
| 45 | 标题层级完美 | P2 | 逻辑内嵌（仅二级标题无三级） | check_consistency | ✅ 落地 |
| 46 | 表格密度异常 | P2 | `check_consistency.thresholds.table_ratio_limit` | check_consistency | ✅ 落地 |
| 47 | 前后矛盾 | P1 | 逻辑内嵌（系统/平台混用） | check_consistency | ⚠️ 部分落地（仅系统/平台/模块等专名比对，跨章数字比对依赖 check_cross_chapter） |
| 48 | 承诺越界 | P1 | `check_consistency.commitment_overreach`（v8.2.1 新增） | check_consistency | ✅ **v8.2.1 补全**（提示需人工核对招标年限/要求） |
| 49 | 忽略招标约束 | P1 | `check_consistency.subcontract_keywords`（v8.2.1 新增） | check_consistency | ✅ **v8.2.1 补全**（提示需人工核对招标分包条款） |
| 50 | 模板残留跑题 | P1 | — | — | 📋 需已知本项目名/系统名做频率比对，无法通用正则落地 |
| 51 | 缺约束表达 | P1 | `check_consistency.constraint_words` | check_consistency | ✅ 落地 |
| 52 | 缺风险意识 | P1 | `check_consistency.risk_words` | check_consistency | ✅ 落地 |
| 53 | 缺引用习惯 | P1 | `check_consistency.reference_words` | check_consistency | ✅ 落地 |
| 54 | 过度呼应招标 | P2 | `check_consistency.over_respond` + 阈值 | check_consistency | ✅ 落地 |
| 55 | 跨章重复句 | — | `check_cross_chapter.min_dup_len` | check_cross_chapter | ✅ 落地 |

---

## 七、本次补全明细（v8.2.1）

| 变更 | 文件 | 说明 |
|------|------|------|
| `promotional_language.patterns` +「万无一失」 | patterns.json | 文档列出的宣传腔漏词 |
| `severity_weights.superlative_claims = 3` | patterns.json | 绝对化表述权重（与意义夸大同级） |
| `check_structure.literary_expressions`（5 子类 17 词条） | patterns.json | 宣讲层 P0 文学化表达全量落地 |
| `check_structure.ending_patterns`（5 骨架正则）+ `ending_consecutive_min: 2` | patterns.json | 模板层 P0 结尾雷同落地 |
| `check_data.staffing_heuristics`（2 正则）+ `staffing_ratio_limit: 8` | patterns.json | 数据层 P2 人员配置不合理落地 |
| `check_consistency.commitment_overreach`（8 词）+ `subcontract_keywords`（6 词） | patterns.json | 一致层 P1 承诺越界/分包提示落地 |
| check_structure.py 新增检测 #8 文学化表达、#9 段尾雷同 | check_structure.py | 从 JSON 读新分区 |
| check_data.py 新增检测 #9 人员配置 | check_data.py | 从 JSON 读新分区 |
| check_consistency.py 新增检测 #9 承诺越界、#10 分包 | check_consistency.py | 从 JSON 读新分区 |
| detect.py 补消费 `superlative_claims` | detect.py | 此前 JSON 有词库但引擎不读，属隐性缺口 |
| detect.py 移除 `copula_avoidance`/`hedging_phrases` 死类别 | detect.py | 引擎引用但 JSON 无规则的悬空类别，恒为 0 无意义 |
| 修复 literary_expressions 内 `description` 键被当作词表遍历的 bug | check_structure.py | 字符串被逐字拆开导致「宣」「讲」等单字误报 |

## 八、需人工/大模型判断的规则（📋，无法正则落地）

以上标注 📋 的 6 项：交叉验证、保形去壳、空洞案例、技术选型空洞、万能承诺无执行链路、抽象优势无评审证据、模板残留跑题。均为语义/上下文级判断，建议在 AI 改写环节（docx_rewrite 的人工改写项）由大模型结合招标原文处理，脚本侧只做提示。

## 九、已知噪声与注意事项

- `check_data.cert_keywords` 含「一级/二级」，在「一级部署」「二级标题」等场景可能误报，命中后仍按 WARNING 提示，人工确认即可。
- 宣讲层文学化表达按文档列为 P0，但脚本按 WARNING 输出（与宏大叙事一致），原因：部分词（如「本质上」）在真实标书可能出现，硬 FAIL 风险高；命中后人工确认是否删除。
- 「正是…转化为…」铺陈连接未纳入词库（「转化为」政务行文高频，误报率高），依赖人工/大模型判断。
- 段尾雷同按「连续 ≥2 段命中同一结尾骨架」判定，同一章内非连续出现不告警。
