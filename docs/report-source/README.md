# 系统报告与模型

[系统验收报告（PDF）](../../课程报告/课程报告_张加良_8210241102.pdf)　｜　[岗位入口与阅读顺序](../../课程报告/README.md)　｜　[图集](acceptance/门诊模型.pdf)　｜　[逐图核对](acceptance/逐图核对.md)

现行报告为六章正文，另列用例规约与工程版本索引。正文围绕门诊业务、岗位需求、系统设计和办理结果展开。可通过 PDF 的章节目录和图目录定位正文及全部 47 张模型图。附录 A 至 C 收录 176 项统一六栏的用例规约，附录 D 单列共享校验 SF-01，可按书签查阅前置条件、正常路径、扩展路径和办理结果。

| 查阅内容 | 来源 |
| --- | --- |
| 六章文字、岗位规约与操作结果 | [正文及各专题的源文件](acceptance/README.md#来源与重建) |
| 业务用例、业务序列、系统用例、分析类、分析序列、状态机和物理 ER | [draw.io 可编辑模型](acceptance/门诊模型.drawio) |
| 患者改期、前台同名档案、病历及检查报告复诊实景 | [岗位画面](acceptance/screens/) · [检查报告与复诊核对记录](../evidence_site_examination/chain.json) |
| 各项业务用例编号 | [完整索引](acceptance/用例目录.json) |
| 数据库字段和约束 | [数据库目录](../database/README.md) · [本报告的关系核对](acceptance/核对物理关系.sql) |
| 报告编排、证据范围与 PDF 重建 | [编排说明](acceptance/README.md) |

先前各版的正文、用例详规和分项修订资料在本目录留存，反映各自交付时点。现行 PDF 使用 `acceptance/` 下的正文和图源，用例规约以本目录的[系统用例](REPORT.md)为依据。早期详细设计留存于 [历史源稿](report_source.json)。[逐图核对表](acceptance/逐图核对.md)列出正文图的确切页码和原版图号，并链接 44 张专题物理关系图。

[原课程文稿（封存 Word）](../../history/report/原课程文稿_历史版.docx)保留原文件。现行版本的可编辑来源为上表中的六章正文、业务索引和 draw.io 分页图源。

[历史 299 页版本](https://github.com/Zhang646967/adc-dental-clinic/blob/043b2d633bae7b75f8cb68ea444ec2cffc2653ab/%E8%AF%BE%E7%A8%8B%E6%8A%A5%E5%91%8A/%E8%AF%BE%E7%A8%8B%E6%8A%A5%E5%91%8A_%E5%BC%A0%E5%8A%A0%E8%89%AF_8210241102.pdf)保留各阶段的原图和编排。
