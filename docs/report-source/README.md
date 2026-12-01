# 课程报告与模型源文件

[课程报告（PDF）](../../课程报告/课程报告_张加良_8210241102.pdf)　｜　[阅读路线](../../课程报告/README.md)　｜　[逐图核对](acceptance/逐图核对.md)

报告按愿景、业务建模、需求规约、领域分析、系统与数据设计、实现与交付验证六章编排。目录、图目录、表目录和书签均可定位。正文使用 69 张已复审的 Astah 原生矢量模型图，其中包括 16 张物理 ER 图。附录 A 至 C 保留 176 项编号规约，附录 D 收录共享校验 SF-01。附录 E 给出版本、实测和历史资料的索引。

| 查阅内容 | 源文件 |
| --- | --- |
| 愿景、业务建模与用例 | [第一至三章](acceptance/正文.md) |
| 分析、设计与交付 | [第四章](acceptance/rb_domain.md) · [第五章](acceptance/rb_design.md) · [第六章](acceptance/rb_delivery.md) |
| 图、工程及对应关系 | [Astah 工程](acceptance/astah/) · [原生模型清单](acceptance/astah/models.json) · [单页矢量图](acceptance/figures/) |
| 规约与编号 | [用例源稿](REPORT.md) · [编号索引](acceptance/用例目录.json) |
| 实测来源与截图 | [附录 E](acceptance/engineering_index.md) · [历史观察数据](acceptance/验收记录.json) · [公网截图索引](acceptance/screens/rb-public-evidence.json) |
| 物理数据与外键 | [PostgreSQL 17.8 目录快照](acceptance/astah/pg17.8-schema.json) · [16 张关系图的逐列范围](acceptance/astah/er-views.json) |
| 排版与重建 | [重建和核验说明](acceptance/README.md) |

历次图件和证据按交付时点留存。[旧版图集](acceptance/门诊模型.pdf)、[历史源稿](report_source.json)和[原课程文稿](../../history/report/原课程文稿_历史版.docx)用于追溯。旧版 286 页 PDF 可查阅 fd60494d 的版本记录。
