# ADC 口腔门诊系统

**[进入门诊系统](https://lijiahao.duckdns.org/experience/)　｜　[阅读课程项目报告（PDF）](课程报告/课程报告_张加良_8210241102.pdf)**

门诊首页的「全岗位体验中心」提供 **12 个公网入口**。门店接诊 4 岗、门店与连锁管理 3 岗、患者服务与代理 3 岗、双人独立复核 2 岗。

点击「一键直达工作台」可免手工输密，或选「到登录页填充账号」走普通登录。登录后，顶部「切换体验角色」会结束原会话并进入新岗位。公网体验使用虚构资料，且不开放技术维护岗（SYSADMIN）。正式门诊由机构分配个人独立账号。

## 5 分钟推荐查验路线

| 岗位 | 打开页面与查验要点 |
| --- | --- |
| 前台接待 | 打开当日排班的多诊室时间轴，核对同名标识，试用 `⌘K` 快捷跳转。 |
| 接诊医师 | 打开接诊记录，核对安全横幅中的同名、已知过敏与患者编号尾段，操作 FDI 牙位图、临床短语与椅旁沟通视图。 |
| 药师与临床护理 | 从待审处方打开 A4 处方核对单，再看发药批次与护理无菌包的扫码定位。 |
| 诊所店长、财务、总部与复核岗位 | 查看今日运行与风控速览。切到复核店长或复核财务，核对门店能力启停与日结对账，确认发起人与复核人职责分离。 |
| 患者本人 | 查看首页下一次就诊卡与未读检查报告提醒，再打开治疗计划进度卡、费用卡与 A4 结算单。 |
| 预约代办与医疗代理 | 选择获准的就诊人，核对琥珀色代理横幅、各自授权范围及费用隔离。 |

课程项目报告共 **320 页**。正文按潘加宇《软件方法》体例编排，共 **6 章（117 页）**。报告收录 **69 张 Astah 原生矢量 UML／ER 图**，其中 16 张物理 ER 图逐列核对了 PostgreSQL 17.8 的 90 条外键。另有 **14 张经脱敏与像素核验的公网实景截图**、176 项标准系统用例规约及共享校验 SF-01。[全岗位体验指南](docs/TEACHER_WALKTHROUGH.md)

<details><summary>安装、数据设计与源代码</summary>

- [Linux 安装与恢复](deployment/clinic/OPERATIONS.md) · [部署包说明](docs/C5_UNIFIED_DEPLOYMENT.md) · [本机安装](docs/MACOS.md)
- [数据库结构](docs/database/README.md) · [项目文档索引](docs/README.md)
- [预约与排班](scheduling/) · [病历与诊疗](clinical/) · [患者服务](portal/) · [微信小程序](clients/wechat/)
- [系统验证记录](https://github.com/Zhang646967/adc-dental-clinic/actions) · [历次版本](https://github.com/Zhang646967/adc-dental-clinic/tags)
- 应用 `e309b8ef` 的全绿记录 · [ADC validation](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/46420108375) · 320 页定稿复核 · [ADC document integrity](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/46634107573)

</details>
