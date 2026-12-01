# 报告排版与重建

[固定名 PDF](../../../课程报告/课程报告_张加良_8210241102.pdf) 采用 A4 版式，前置页使用罗马页码，正文及附录连续编号。目录、图目录、表目录和用例书签可点击定位。

## 来源与重建

前六章使用[正文](正文.md)、[领域分析](rb_domain.md)、[系统与数据设计](rb_design.md)和[交付验证](rb_delivery.md)。主干规约和附录规约共享[用例源稿](../REPORT.md)与[编号目录](用例目录.json)。附录 E 使用[工程版本与实测索引](engineering_index.md)。历史文本、图件和实测资料保留在各自来源下。

[图件清单](astah/models.json) 将 69 张单页矢量 PDF 与 7 个 Astah 工程对应。重建时按签收编号植入原始绘制指令和文字。[逐图核对](逐图核对.md)给出对应正文及 PDF 页码。[现场截图清单](screens/rb-public-evidence.json)保存 14 张经裁切与脱敏复核的实景图片的来源和 RGB 摘要。

在仓库根目录运行以下命令。macOS 可使用系统宋体，Linux 可使用仓库提供的 Noto 简体中文字体。

    python3 -m pip install reportlab==4.4.9 'pypdf>=5,<7' 'pypdfium2>=4,<6' 'Pillow>=11,<14'
    python3 docs/report-source/acceptance/verify_report.py
    python3 docs/report-source/acceptance/build_report.py --output /tmp/rebuilt.pdf
    python3 docs/report-source/acceptance/verify_report.py /tmp/rebuilt.pdf

验证覆盖章节、目录目的页、图表编号、单页矢量绘制内容、附录字段与分支挂接、PostgreSQL 17.8 的 90 条外键关系和截图像素对应。只复核已签收独立图件可运行 verify_stage1.py。
