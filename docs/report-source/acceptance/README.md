# 报告排版与重建

[固定名 PDF](../../../课程报告/课程报告_张加良_8210241102.pdf) 采用 A4 版式，前置页使用罗马页码，正文及附录连续编号。目录、图目录、表目录和用例书签可点击定位。

## 来源与重建

前六章使用[正文](正文.md)、[领域分析](rb_domain.md)、[系统与数据设计](rb_design.md)和[交付验证](rb_delivery.md)。主干规约和附录规约共享[用例源稿](../REPORT.md)与[编号目录](用例目录.json)。附录 E 使用[工程版本与实测索引](engineering_index.md)。历史文本、图件和实测资料保留在各自来源下。

[图件清单](astah/models.json) 将 69 张单页矢量 PDF 与 7 个 Astah 工程对应。重建时按签收编号植入原始绘制指令和文字。[逐图核对](逐图核对.md)给出对应正文及 PDF 页码。[现场截图清单](screens/rb-public-evidence.json)保存 18 张经裁切与脱敏复核的实景图片（14 张公网 Web 与 4 张 390px 原生微信小程序）的来源和 RGB 摘要。

在仓库根目录运行以下命令。macOS 可使用系统宋体，Linux 可使用仓库提供的 Noto 简体中文字体。

    python3 -m pip install reportlab==4.4.9 'pypdf>=5,<7' 'pypdfium2>=4,<6' 'Pillow>=11,<14'
    python3 docs/report-source/acceptance/verify_report.py
    python3 docs/report-source/acceptance/build_report.py --output /tmp/rebuilt.pdf
    python3 docs/report-source/acceptance/verify_report.py /tmp/rebuilt.pdf

验证覆盖章节与参考文献独立页眉／文内引用闭合、目录目的页、图表与附录表连续编号、单页矢量绘制内容、第 1–4 章与全部 176 项用例规约的代码标识符／英文枚举零泄露门禁、附录字段与分支挂接、PostgreSQL 17.8 的 90 条外键关系及截图像素对应。第 6.3 节通过 `@wechat_gallery` 预留 4 张微信小程序实景截图（`rb-wechat-discovery.png`、`rb-wechat-visits.png`、`rb-wechat-report.png`、`rb-wechat-delegate.png`）双列嵌入结构，待 `screens/rb-public-evidence.json` 登记后自动展开为图 6-15 至图 6-18 并纳入逐像素校验。只复核已签收独立图件可运行 verify_stage1.py。
