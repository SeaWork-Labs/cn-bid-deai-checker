# -*- coding: utf-8 -*-
"""生成 AI 味样本 docx（供 docx_rewrite.py 端到端测试）"""
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

doc = Document()

# 标题（Heading 样式 + 加粗）
h = doc.add_heading("某省政务云项目技术方案", level=1)
for run in h.runs:
    run.bold = True

# 段1：意义夸大 + 宣传腔 + AI连接词
doc.add_paragraph("本方案具有重要意义，采用业界领先的微服务架构。值得注意的是，通过容器化部署技术，我们能够有效保障系统的高可用性。")

# 段2：黑话 + 礼貌AI腔
doc.add_paragraph("平台将为客户赋能，形成全方位服务闭环。竭诚为您服务，感谢您的信任与支持。")

# 段3：自问自答（P0）
doc.add_paragraph("如何保证系统高可用？通过双活架构实现。")

# 段4：破折号滥用 + 完美整数
doc.add_paragraph("系统可用性达99.9%，支撑5000并发用户——这是破折号滥用——运行稳定。")

# 段5：加粗 run + 跨 run 短语（"值得注意的"+"是" 分属两个 run，验证跳过路径）
p = doc.add_paragraph()
r1 = p.add_run("本方案")
r1.bold = True
r2 = p.add_run("值得注意的")
r3 = p.add_run("是，我们相信本方案能圆满成功。")

# 段6：填充短语 + 公式化结尾
doc.add_paragraph("综上所述，本方案具有可行性，未来可期。")

# 表格（验证表格保留）
table = doc.add_table(rows=3, cols=3)
table.style = "Table Grid"
headers = ["序号", "模块", "说明"]
for j, htxt in enumerate(headers):
    table.rows[0].cells[j].text = htxt
for i in range(1, 3):
    table.rows[i].cells[0].text = str(i)
    table.rows[i].cells[1].text = f"模块{i}"
    table.rows[i].cells[2].text = f"实现{i}功能"

doc.save(r"C:\Users\张奎\.workbuddy\skills\@user_37b3d0df\cn-bid-deai-checker\test_data\AI味样本.docx")
print("样本已生成")
