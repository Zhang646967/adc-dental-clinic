# ADC 口腔门诊系统

**[进入门诊系统](https://lijiahao.duckdns.org/experience/)　｜　[阅读课程项目报告（PDF）](课程报告/课程报告_张加良_8210241102.pdf)　｜　[微信小程序查验](clients/wechat/README.md)**

门诊首页的「全岗位体验中心」提供 **12 个公网入口**：门店接诊 4 岗、门店与连锁管理 3 岗、患者服务与代理 3 岗、双人独立复核 2 岗。

点击「一键直达工作台」可免手工输密，或选「到登录页填充账号」走普通登录。登录后，顶部「切换体验角色」会结束原会话并进入新岗位。公网体验使用虚构资料，且不开放技术维护岗（SYSADMIN）。正式门诊由机构分配个人独立账号。

## 5 分钟推荐查验路线

| 岗位 | 打开页面与查验要点 |
| --- | --- |
| 前台接待 | 打开当日排班的多诊室时间轴，核对同名患者的编号尾八位并试用「隐藏已取消／已改期记录」，按 `Ctrl+K` / `⌘K` 试用快捷跳转。 |
| 接诊医师 | 打开接诊记录，核对安全横幅中的同名、具体过敏原与患者编号尾段，操作随草稿实时更新的 FDI 牙位图、临床短语与椅旁沟通视图；确认版病历支持本地 A4 打印。 |
| 药师与临床护理 | 从待审处方打开 A4 处方核对单，再看发药批次与护理无菌包的连续扫码定位。 |
| 诊所店长、财务、总部与复核岗位 | 查看今日运行与风控速览。切到复核店长或复核财务，核对门店能力启停与日结对账，确认发起人与复核人职责分离。 |
| 患者本人 | 查看首页下一次就诊卡、未读检查报告提醒与「治疗方案」入口，再打开费用卡与 A4 结算单。 |
| 预约代办与医疗代理 | 选择获准的就诊人，核对琥珀色代理横幅、各自授权范围（医疗代理可查阅获授权治疗方案，预约代办仅限授权门店预约）及费用隔离。 |

## 微信小程序（31 页原生端）查验

患者端提供完整的 **31 页原生微信小程序工程**（[`clients/wechat/`](clients/wechat/)），与网站共用同一后端领域服务、预约排班、检查报告与多就诊人权限隔离。因课程项目未申请微信认证发布主体，小程序不提供微信真机体验码，而是通过**实跑截图、云端 569 项自动化验证与一键导出导入包**交付：

| 访客主页与 20 家门店 | 患者本人「我的就诊」 | 已发布检查报告 | 预约代办权限隔离 |
| :---: | :---: | :---: | :---: |
| <img src="docs/wechat-screenshots/01-discovery-directory.png" width="185" alt="小程序主页与20家门店目录" /> | <img src="docs/wechat-screenshots/04-visits-home.png" width="185" alt="小程序患者本人我的就诊" /> | <img src="docs/wechat-screenshots/07-examination-report.png" width="185" alt="小程序已发布检查报告" /> | <img src="docs/wechat-screenshots/08-proxy-delegate-isolation.png" width="185" alt="小程序预约代办权限隔离" /> |

- **免安装查验**：查看全部 8 张微信开发者工具实跑截图与 31 页清单见 [微信小程序查验说明](clients/wechat/README.md)；字号与跨端实测见课程报告第 6.3 节；云端 **569 项小程序检查**见 [ADC validation](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/46920002511)。
- **10 秒命令行复验**（仅需 Node.js）：clone 仓库后执行 `node scripts/verify_wechat.cjs`，即可本地复现全部 569 项页面处理器、权限拦截与传输合约校验。
- **微信开发者工具本地运行**：按 [本地运行与导入步骤](clients/wechat/README.md#本地运行与开发者工具导入) 启动本机演示后端并执行 `python3 scripts/prepare_wechat.py` 导出，即可用微信开发者工具导入体验全部 31 页。

## 课程项目报告

课程项目报告共 **320 页**，锁定于课程定稿 [`v1.0.0-course-final`](https://github.com/Zhang646967/adc-dental-clinic/releases/tag/v1.0.0-course-final)。正文按潘加宇《软件方法》体例编排，共 **6 章（117 页）**，收录 **69 张 Astah 原生矢量 UML／ER 图**（其中 16 张物理 ER 图逐列核对 PostgreSQL 17.8 的 90 条外键）、**14 张经脱敏与像素核验的公网实景截图**、176 项标准系统用例规约及共享校验 SF-01。[全岗位体验指南](docs/TEACHER_WALKTHROUGH.md)

<details><summary>安装、数据设计与源代码</summary>

- [Linux 安装与恢复](deployment/clinic/OPERATIONS.md) · [部署包说明](docs/C5_UNIFIED_DEPLOYMENT.md) · [本机安装](docs/MACOS.md)
- [数据库结构](docs/database/README.md) · [项目文档索引](docs/README.md) · [版本与验收记录](RELEASE_CURRENT.md)
- [预约与排班](scheduling/) · [病历与诊疗](clinical/) · [患者服务](portal/) · [微信小程序（31 页）](clients/wechat/README.md)
- [系统验证记录](https://github.com/Zhang646967/adc-dental-clinic/actions) · [历次版本与 Release](https://github.com/Zhang646967/adc-dental-clinic/releases)
- 当前应用 [`v1.1.0-ux-polish`](https://github.com/Zhang646967/adc-dental-clinic/releases/tag/v1.1.0-ux-polish)（`99698cf9`）全绿记录 · [ADC validation](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/46920002511)（PostgreSQL 17.8 四分片 2,636 项 + 1,242 项静态检查 + 569 项小程序检查）· [ADC document integrity](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/46920001964)

</details>
