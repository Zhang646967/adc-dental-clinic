# ADC 口腔门诊系统 · 版本与验收基线

> 本页顶部为**当前唯一有效口径**；历史里程碑与过程日志折叠收纳于下方「历史归档交付」，供追溯查验。

## 当前有效基线总表

| 基线层级 | 版本 / 提交标识 | 数据库迁移与规模 | 公网实机与自动化验证状态 |
| --- | --- | --- | --- |
| **当前主线终稿（推荐评阅）** | **`v1.2.0-final-polished`**（应用提交 `832cabfa` / `832cabfaf48c6a808cc2b50663eceb30bfc7e2a4`；最新 GitHub Release 附带 `ADC_Course_Report_8210241102.pdf` 直下资产） | **112 份应用迁移 + 15 份 Django 内置迁移 = 127 项迁移**（零新迁移）；**203 张 SQL 表 / 578 条 SQL 外键**（与 [`pg17.8-schema.json`](docs/report-source/acceptance/astah/pg17.8-schema.json) 与 [`docs/database/`](docs/database/README.md) 完全对齐） | 香港公网运行于 **`154.201.84.74`**（[https://lijiahao.duckdns.org/experience/](https://lijiahao.duckdns.org/experience/)），12 岗位满格演示样本**有效开放至 `2027-01-31 23:59`（北京时间）**；终稿 PDF **322 页**（前置 13 + 正文与参考文献 120 + 附录 189；`6,352,615` B；SHA-256 `b432bf47e49027db9f9a5d7afbc5ed7638bf3eafb959f375fabff67e6f882baf`；69 张矢量图含 `图 5-19` + 18 张实景截图 `图 6-1..图 6-18` + 34/87/218 目录链接 + 220 书签）；**PostgreSQL 17.8 四分片 `130` 模块 / `2,644` 项（661×4）+ 静态与契约检查 `1,251` 项 + 小程序 `750` 项静态与结构检查 + `22` 组行为套件 `638` 项用例**（合计 `4,645` 项主检 / 含行为套件 `5,283` 项；官方离线编译 31 WXML / 11 WXSS 全过）；双 CI 全绿 [ADC validation (`50341635259`)](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/50341635259) · [ADC document integrity (`50341635167`)](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/50341635167)；清单双向完整性门禁（`scripts/verify_update.py`） |
| **已发布 UX 增强基线** | [`v1.1.0-ux-polish`](https://github.com/Zhang646967/adc-dental-clinic/releases/tag/v1.1.0-ux-polish)（`99698cf9`） | 同上（112 份应用迁移逐字节一致） | 8 项专业岗位 UX 优化 + 8 张 390 px 微信开发者工具实跑截图；[ADC validation (`46920002511`)](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/46920002511)（2,636 PG + 1,242 静态 + 569 小程序）· [ADC document integrity (`49231712733`)](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/49231712733) |
| **历史冻结课程首稿** | [`v1.0.0-course-final`](https://github.com/Zhang646967/adc-dental-clinic/releases/tag/v1.0.0-course-final)（`edf2591f`） | 同上（112 份应用迁移逐字节一致） | 首次定稿冻结 320 页 PDF（SHA-256 `9bdd1c43f45095613275114d0f95d03a004d7f253c8f9c32a579004675b737a4`），第六章历史实机截图与 1,239 项静态检查定格于 `e309b8ef` 验收快照；[ADC validation (`46420108375`)](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/46420108375) · [ADC document integrity (`46634107573`)](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/46634107573) |

### 口径关键说明

- **数据库迁移口径（112 vs 127）**：仓库业务应用共含 **112 份应用迁移**，施用于 PostgreSQL 17.8 加上 **15 份 Django 内置框架迁移**（`auth`、`contenttypes`、`sessions` 等）合计 **127 项已应用迁移**。自 `v1.0.0-course-final` 经 `v1.1.0-ux-polish` 至 `v1.2.0`，全部 112 份应用迁移保持逐字节不变。
- **公网体验实例升级与有效期**：香港公网体验实例（`154.201.84.74`，域名 `lijiahao.duckdns.org`）由 `v1.0.0`（`e309b8ef`）与 `v1.1.0`（`99698cf9`）平滑演进至 **`v1.2.0`**，开放有效期由原 `2026-12-30` 顺延至 **`2027-01-31 23:59`（北京时间）**。
- **核心交付入口**：[仓库首页](README.md) · [5 分钟教师体验指南](docs/TEACHER_WALKTHROUGH.md) · [课程项目报告导览](课程报告/README.md) · [微信小程序查验](clients/wechat/README.md) · [数据库结构（203 表 / 578 外键）](docs/database/README.md)

## 当前主线 `v1.2.0` 终极精修摘要

- **临床安全与后端纵深加固**：A4 处方核对单强制打印医师复核过敏原与同名提醒、检查页椅旁视图补齐 `#36` 高亮、财务待办纳入待复核收款与日结单、代码层硬编码拒绝公网 `SYSADMIN`、统一受信任代理 IP 校验与 MFA 会话 ID 轮换、补齐中文 `404.html` 与 `Permissions-Policy`。
- **公网 Nginx 加固与 12 岗位满格演示库**：香港网关（`154.201.84.74`）落地默认拒绝非法 `Host`（`444`）、去重安全头、HSTS `max-age=31536000` 及静态资源安全头；演示库补齐患者历史结诊结算单与预收流水、已划价待发药处方 #2（批次 `COURSE-LOT-001` / `COURSE-LOT-002`）、无菌包 `COURSE-SP-001`、店长发起的 `¥450.00` 非零待复核日结与前台发起的待审线下收款／预收抵扣、`finance_demo` 发起的月度成本 `¥1,200.00`（`COURSE-COST-DEMO1-001`）与基金回款 `¥500.00`（`COURSE-TXN-FUND-001`）四眼样本、未确认草稿患者 `课程初诊草稿患者` 及专业口腔检查报告正文。
- **原生微信小程序与文档门禁同步**：修复 31 页小程序导航标题与搜索框大字缩放、代约页统一接入琥珀色受托横幅、增强 `scripts/verify_wechat.cjs` 与 `scripts/verify_update.py`（新增受管生产 Python 模块反向完整性门禁）、统一 `docs/database/` 至 203 表 / 578 外键基线，并完成 **322 页**终稿课程报告（SHA-256 `b432bf47e49027db9f9a5d7afbc5ed7638bf3eafb959f375fabff67e6f882baf`，69 张原生矢量图含 `图 5-19` + 18 张逐像素核验实景截图 `图 6-1..图 6-18`）与最新 Release `v1.2.0-final-polished`（应用提交 `832cabfa`）发布同步。

---

## 历史归档交付

> 以下内容完整保留历次里程碑与早期开发阶段的原始交付日志及证据链接，所有原历史标题已统一标注为「历史归档交付」，已停用的历史临时隧道链接已去链化处理。

<details><summary>展开近期里程碑归档（v1.1.0-ux-polish、v1.0.0-course-final 及 C4–C6 阶段，2026-11 至 2026-12）</summary>

### 历史归档交付：专业岗位 UX 增强与纯仓库评委查验优化 · 2026 年 12 月

当期主线应用基线为 [`v1.1.0-ux-polish`](https://github.com/Zhang646967/adc-dental-clinic/releases/tag/v1.1.0-ux-polish)（提交 `99698cf9753fe5faa00ee14b4171bd84a2559081`）；320 页课程项目报告与 112 份数据库迁移仍与课程定稿 [`v1.0.0-course-final`](https://github.com/Zhang646967/adc-dental-clinic/releases/tag/v1.0.0-course-final)（`edf2591fa9a5ec24af99dd1e03d1ebf0dfd52718`）保持逐字节一致。

- **8 项专业岗位 UX 优化**（`99698cf9`）：临床安全横幅直出有效过敏原、FDI 牙位图随草稿实时联动与临床短语自动绑定、确认版门诊病历本地黑白 A4 打印、前台排班同名尾八位与释放卡折叠、护理/药师连续扫码定位与卡片留白、店长/财务/总部高频入口重排、跨平台 `Ctrl+K` / `⌘K` 与 390 px 账号菜单防裁切、患者与医疗代理治疗方案入口及双端权限隔离。
- **应用全绿验证**：PostgreSQL 17.8 四分片 **2,636 项（零跳过）**、**1,242 项静态检查**及 **569 项微信小程序检查**全部通过。[ADC validation](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/46920002511) · [ADC document integrity](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/46920001964)
- **微信小程序纯仓库查验补强**：基于当前主线 `99698cf9` 在本机隔离 PostgreSQL 17.8 合成演示库通过官方微信开发者工具（iPhone 12/13 Pro 390 px、基础库 3.18.1）实跑截取 **8 张脱敏原生界面截图**（[`docs/wechat-screenshots/`](docs/wechat-screenshots/)），并更新根目录 [README.md](README.md)、[微信小程序查验说明](clients/wechat/README.md) 与 [全岗位体验指南](docs/TEACHER_WALKTHROUGH.md)。本次文档补强零业务代码变更、零迁移变更、零报告 PDF 变更。

### 历史归档交付：UMLChina B 档课程报告定稿 · 2026 年 12 月 1 日

本次仅修订课程报告与仓库文档。当期应用代码和香港公网体验实例的运行基线为 `e309b8effcc7268ce77fc2be82dbebd4a483ffca`（公网现已升级至 `v1.2.0`，见顶部当前有效基线总表）。

- 正式报告共 **320 页**，包括六章正文 117 页、附录 189 页及前置页。[课程报告（PDF）](课程报告/课程报告_张加良_8210241102.pdf)
- 正式 PDF 的 SHA-256 为 `9bdd1c43f45095613275114d0f95d03a004d7f253c8f9c32a579004675b737a4`。
- 69 张 Astah 原生矢量 UML／ER 图来自 7 份可编辑的 `.asta` 工程。16 张物理 ER 图逐列核对 PostgreSQL 17.8 的 90 条外键。[逐图核对](docs/report-source/acceptance/逐图核对.md) · [Astah 图源清单](docs/report-source/acceptance/astah/README.md)
- 14 张公网实景截图经脱敏与像素核验。正文展示关键用例规约，附录收录 176 项标准系统用例规约及共享校验 SF-01。

320 页定稿的归档校验、正式 PDF 核验和 Ubuntu 独立重建均已通过。[ADC document integrity](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/46634107573)

下方保留 `fd60494d` 的 286 页报告及应用 `e309b8ef` 的当期验收记录。

### 历史归档交付：全岗位公网体验与课程定稿验收 · 2026 年 11 月 30 日

已验证应用提交 `e309b8effcc7268ce77fc2be82dbebd4a483ffca`。

- PostgreSQL 17.8 的 4 个分片、1,239 项静态检查及 569 项微信小程序检查全部通过。[ADC validation](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/46420108375)
- 发布归档校验与 286 页报告的 Linux 重建全部通过。[ADC document integrity](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/46420108650)

当期香港公网体验实例升级至 `e309b8ef`（现已升级至 `v1.2.0`）。已应用 127 项迁移（112 份应用迁移 + 15 份 Django 内置迁移），共享缓存表 `adc_shared_cache` 已就位，独立 PDF 工人正常运行。公网 Chrome 核验的 42 项 CSS／JS 资源均返回 200。当期原定开放至 2026 年 12 月 30 日（现已顺延至 **`2027-01-31 23:59`（北京时间）**），员工与患者间的顶栏切岗会结束原会话。直接请求技术维护岗返回 404，使用有效原密码提交共享账号改密请求返回 403。正式门店使用机构分配的个人独立账号。[进入门诊系统](https://lijiahao.duckdns.org/experience/) · [全岗位体验指南](docs/TEACHER_WALKTHROUGH.md)

处方核对单与患者结算单通过 Chrome A4 打印核验。当前医师样本未触发独立确认版病历文书的打印入口。

#### 课程定稿资产

- 正式报告共 286 页，6 章正文，含 176 条编号系统用例与共享校验 SF-01。[课程报告（PDF）](课程报告/课程报告_张加良_8210241102.pdf)
- 报告 PDF 的 SHA-256 为 `d36b4d1ac3e8f55f333fbaba1c4a665bf6acfc98619b909123ab649470634a1d`。
- 60 张 Astah 原生矢量 UML／ER 图与 7 份可编辑 `.asta` 工程。物理数据图核对了 PostgreSQL 17.8 中的 90 条外键。[定稿图源清单](docs/report-source/acceptance/astah/README.md)

### 历史归档交付：公开门诊岗位体验 · 2026 年 11 月 28 日

仓库首页提供门诊系统和正式报告两个入口。香港服务器上的岗位体验实例运行应用 `e27c0601`，使用独立数据库和虚构就诊资料。患者本人、前台、医师、护理、药房、财务、门店主管和总部管理均已从公开入口选岗填入账号，经过普通登录进入各自工作台。办理本店业务时按提示选店，换岗前退出。正式安装使用机构分配的独立账号。

[进入门诊系统](https://lijiahao.duckdns.org/experience/) · [阅读验收报告](课程报告/课程报告_张加良_8210241102.pdf) · [岗位办理指南](docs/TEACHER_WALKTHROUGH.md)

#### 门店检查报告与复诊预约（前次验收）

应用 `49c12740` 在正式运行配置下完成两次独立验收。一次经 HTTPS 浏览器办理，另一次在租用的香港服务器使用隔离数据库和门诊业务接口核对。两次均由独立审核人与负责医师先后审核、发布，患者本人取得站内提醒并确认预约。前台从原就诊查到同一复诊安排，报告正文按岗位限制。验收资料使用虚构的岗位和就诊记录。当次核对使用独立入口。

[正式验收报告，第 5.8–5.10 节](课程报告/课程报告_张加良_8210241102.pdf) · [岗位网页与数据核对](docs/evidence_site_examination/chain.json) · [香港服务器核对](docs/evidence_site_examination/server.json) · [机构项目开通](deployment/clinic/OPERATIONS.md#开通本店检查报告及复诊)

### 历史归档交付：C5 统一部署包与上线门槛复审

应用 `6cc624d` 完成二十店空库、80→93 受控升级和独立加密恢复。原 167 张表的 9,913 条记录保留。临床、权限、患者端和恢复互斥整改通过完整回归。 [验收与目标机门槛](docs/C5_UNIFIED_DEPLOYMENT.md) · [准确 CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/42440196486)

### 历史归档交付：C5 批次库存、护理执行与召回追溯

门店批次连接实际发药和耗用，护理按本次实际来源记录给药、无菌包使用和异常。库存与药费按各自事实核对。医师可回查护理交接和混合账单。 [业务设计](docs/decisions/ADR_C5_BATCH_AND_NURSING_TRACE.md) · [验收](docs/evidence_c5/README.md)

准确应用提交 `6f3de62` 通过完整验证，包含 1,169 项源检查、2,344 项 PostgreSQL 测试及 339 项小程序源码与传输检查。 [GitHub CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/42401919126)

### 历史归档交付：C4.2 发退药、费用版本与独立记账

合成实例中按当前通过的处方划价，实际发药可分次登记。退药保留原发药事实，关闭后由负责医师申请、独立财务审核更正。同一单号保留历史费用。 [岗位与状态](docs/decisions/ADR_C42_DISPENSING_AND_CHARGES.md) · [验收](docs/evidence_c42/README.md)

准确应用提交 `3869a5d` 通过完整验证，包含 1,169 项源检查、2,336 项 PostgreSQL 测试及 339 项小程序源码与传输检查。 [GitHub CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/42393013779)

患者小程序客户端 `6f3de62` 连接 C4.2 合成后端，在 390 px 微信开发者工具通过 27 页编译、当前与历史药费、当前收退款、返回就诊及跨账号拒绝。历史账单通过页面路径读取，原生版本选择手势和真机另验。 [复测与只读对账](docs/evidence_c42/README.md#患者小程序只读复测)

### 历史归档交付：C4.1 处方与独立审方

在单店合成演练中，负责医师从确认病历提交处方，药师在本店工作台审核。退回后追加版本，原版与决定可查。Chrome 正常办理、PostgreSQL 权限和并发验证以及独立加密恢复已执行。课程 PDF 补充第二批小程序实测及 C4.1 设计页。 [岗位规则](docs/decisions/ADR_C41_PRESCRIPTION_REVIEW.md) · [验收记录](docs/evidence_c41/README.md)

应用提交 `4c7fc2b` 的完整验证包含 1,169 项源检查、2,327 项 PostgreSQL 测试及 339 项小程序源码与传输检查。 [GitHub CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/42391010814)

### 历史归档交付：双端患者服务闭环

#### 第二批商用整改

患者查号与回查 → 运行故障识别 → 重启与异地恢复演练 → 设备及目标机验收。

源提交 `8bf9ecd` 增加外部患者探测及连续观测回执。使用二十店合成环境验证正常预约及回查、查号故障、告警恢复、进程重启和独立空库恢复。小程序专项已提供本机可导入工程、双账号样本与私有指南。 [验收记录](docs/evidence_commercial_batch2/README.md) · [WorkBuddy 任务](docs/WORKBUDDY_COMMERCIAL_BATCH2_TASK.md)

#### 第一批一致性整改

应用 `6f10ce4` 已通过完整 CI 并更新本机。网页复选框、二十店介绍发布、课程 PDF 第 5.1 节及加密恢复已验收。小程序预约详情可打开本单门店联系方式，WorkBuddy 的两项修复已合入 `e379642`，390 宽开发者工具专项复测通过。[分项证据](docs/evidence_consistency1/README.md)

网页预约 → 小程序接续 → 前台核实 → 原记录可查 → 授权变化后重新选择。

390 宽官方工具的跨端改期与到诊、邀约接受、取消结果、资源冲突和真实代约撤销已收口。Codex 核对业务状态、对应日志、网页及前台待办。应用 `46eb6bc` 的完整 CI 通过 1,169 源规则／2,310 PostgreSQL／339 原生基础检查；本机保护更新、七角色检查和原库加密恢复通过。详见[当前证据](docs/evidence_patient_service_loop/README.md)。课程报告仅更新 PDF 第 5.18 节，保留其余页面与实际 ER。

以下保留前批原时点记录。

### 历史归档交付：患者小程序结果与返回路径

当前状态 → 已办结果 → 原办理入口。

统一候补、治疗方案与告知、医疗授权、本人结算、病历副本的反馈和结果查询。撤销授权后重新读取状态，副本文件打开异常时保留已经确认的办理结果。使用原患者权限和业务接口。

客户端 `902143a7952e90bb0855d97243e6199c8959a1c1` 通过 1,169 项源码检查、2,306 项 PostgreSQL 回归和 332 项小程序源码与传输检查。本机官方离线编译覆盖 27 页及全部 WXSS，18472 的到期邀约清单和详情通过真实 HTTP 核对。WorkBuddy 使用现有合成后端按五条路径只读复测，实际操作与设备结论单列。[完整 CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/41777021512) · [复测任务](docs/WORKBUDDY_PATIENT_RESULTS_TASK.md)

修复提交 `d6573b8` 已通过完整 CI。WorkBuddy 工具实测通过医疗告知单入口返回、历史治疗方案切换、预约成功页打开同一条预约，以及登录后的候补到期展示。后两项使用独立合成副本 18473。[专项回传](docs/WORKBUDDY_PATIENT_RESULTS_REVIEW.md) · [修复版 CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/41789365281)

### 历史归档交付：患者小程序四入口

主页找店选医 → 预约核对 → 就诊待办与历史 → 就诊人和账号管理。

客户端 `f021868a750e4ed9e96f3133bd72a793f88f65d3` 完整 CI 和 390 宽官方工具业务复测通过。拒绝定位、断网、设备及平台仍按各自场景验证。课程 PDF 更新第 5.18 节。[验收收口](docs/WORKBUDDY_PATIENT_CORE_UX_CLOSURE.md) · [准确版本 CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/41764131794)

### 历史归档交付：D2.3 独立运行本机验收

服务恢复 → 证书重载 → 加密备份回读 → 独立恢复。

D2.3 已完成本机运行验收和对应提交的完整 CI。AppSecret 文件由 Web 专用的只读挂载提供。服务和通知恢复、证书更换、加密备份回读及独立空库恢复通过。目标机 SSH、真实对象存储、公有 CA 续期、备份定时任务及连续运行等待目标环境验收。

[操作说明](docs/D23_INDEPENDENT_OPERATIONS.md) · [验收清单](docs/evidence_d23/release.json)

### 历史归档交付：D2.2 追加迁移升级

旧库保留 → 加密备份 → 77→80 → 失败后继续 → 独立恢复。

应用 `4e135e91c372d3d5140156eaa4ec44d9a0d3d3e7` 及固定 amd64 镜像已通过[准确CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/41581164502)和[实际升级验收](docs/evidence_d22/README.md)。25,147 条旧行保留；实际迁移后候选失败时网关关闭，同一检查点继续后保留新的业务写入。加密检查点另库恢复通过。原运行服务、80份迁移、小程序、报告PDF和ER保持。下一步D2.3独立运行，实际云端另验。

以下保留各批原时点状态。

### 历史归档交付：D2.1 统一系统最新版部署包

固定提交 → 二十店空库 → 记录与密码保留 → 加密恢复 → 服务器待验收。

应用`6c26235b4ff6174a2528793e7a2a3906e3379660`／amd64镜像`sha256:fd11250c6080922387c3e26aad871067acfda6c9c07df1dceb5f2186e0223ba1`通过[准确完整CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/41479742467)：1165源检查／2306PostgreSQL。20店、80基础服务组合、60名医师、200份图片及未来14天排班核对，重复初始化及部署保留164组记录；33项浏览器和167表／9913行独立加密恢复通过。

[完整执行结果](docs/evidence_d21/README.md) · [部署范围](docs/D21_DEPLOYMENT_PACKAGE.md) · [下一批计划](docs/SERVER_DEPLOYMENT_PLAN.md)。仅更新本机源码工具，原18000／18382业务后端保留；80迁移和27页原生源码不变，无需WorkBuddy重复操作。293页PDF及44ER保持，历史Word不更新。D2.2追加迁移、实际云端和手机／平台分别待验收。

以下保留各批原时点状态；旧“仅规划／待验证”按当时范围解释。

</details>

<details><summary>展开早期研发里程碑归档（C0–C3、P1、R2 与 v1.0.0-rc.1，2026-10 至 2026-11）</summary>

### 历史归档交付：统一系统服务器部署方向

2026-11-02用户取消单独教师上线版。后续维护统一ADC系统，GitHub首页集中提供正式地址、入口和登录说明。当前仅更新规划与导航，尚未执行云部署或清理旧实例。[下一阶段计划](docs/SERVER_DEPLOYMENT_PLAN.md)。

以下保留各期功能交付及其原时点范围。

### 历史归档交付：C3.3B 正常申请入口官方工具验收收口

原始回传 → 固定工程 → 普通点击与预览 → 只读对账 → PDF同步。

四项专项结果通过，原生picker手势另行待验收；实际回传和六张截图已审阅，92项校验及164组记录摘要独立核对一致，无新增申请、办理事件、固定文件、治疗、账单或资金。客户端4225691与后端0b7bf873分别保留准确CI和版本。后端、冻结包及认证不变，无需重新导入编译；报告只更新PDF验收结论。手机、设备矩阵、平台和PDF实际阅读不由本次证明。[完整收口记录](docs/WORKBUDDY_C33B_ENTRY_CLOSURE.md)。

以下历史状态保留其观察时点。

入口修复客户端`4225691bc7366a5e9496b7cae36fba52040dead2`的[准确完整CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/41421548856)现已成功；日志确认源码一致，1,164项源规则、2,304项PostgreSQL及315项原生源码／传输检查通过，9项副本页面场景另列。此前记录的“运行中”保留为观察时点；本段为后续结果。冻结包与运行后端不变，无需因CI状态补充重新编译。正常入口官方工具仍待实测，不以CI替代。

### 历史归档交付：C3.3B 回传收口与正常申请入口修复

回传核对 → 页面冲突修复 → 正常入口专项复测 → PDF交付。

患者端修复提交`4225691bc7366a5e9496b7cae36fba52040dead2`；后端及运行镜像继续保持下方已验收的`0b7bf873`。本轮315项原生源码／传输、9项副本Page场景及4项真实HTTP联调通过，未提交确认或新增业务事实。官方普通入口尚待[WorkBuddy专项复测](docs/WORKBUDDY_C33B_ENTRY_RETEST.md)，不将原型链绕行写为正常入口通过。[审核与数据核对](docs/WORKBUDDY_C33B_REVIEW.md)保留其他已通过操作。

报告从本次起仅更新PDF，文件名不变；293页中仅修订一页，其他292页内容流及44ER保持。旧Word作为历史版本不再更新。以下保留应用交付的原时点和完整CI范围。

### 历史归档交付：C3.3B 病历副本申请与受控领取

申请范围 → 身份用途核验 → 独立医务审核 → 固定电子副本 → 原账号确认领取。

准确应用`0b7bf8739f25422a365eafe7e2c0b15c1e3a006f`／镜像`sha256:39477e47aa1e8ede6c235bffb1f5c2ce31dc3105e96c468e4483863fe07889d9`通过[完整CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/41403199301)，1,164源规则与2,304项PostgreSQL回归。原18000与独立18382已保护更新，三套加密独立恢复及77→80追加迁移演练通过。原160组旧行、账号密码、微信绑定、配置、数据库容器和卷及RC标签保持。新职责默认关闭，原库不批量补造复制依据。

[执行清单](docs/evidence_c33b/release.json) · [业务指南](docs/C33B_RECORD_COPY_GUIDE.md) · [WorkBuddy新27页工程任务](docs/WORKBUDDY_C33B_TASK.md)。正式报告293页、147业务用例加SF01、44实际ER，Word/PDF名称不变。官方工具与原生PDF查看器、设备矩阵、手机和云端各自验收；本批没有新的三十分钟容量结论。

以下为各期交付时点历史，当前状态以上方为准。

### 历史归档交付：C3.3A：病历归档、独立医务审核与追加补正

准确文书 → 指定独立审核 → 固定文件 → 审批准确补正 → 临床追加与补充包。

本地PostgreSQL、浏览器和加密恢复已经通过，准确应用为`37d9bb24908d9f4c03553c39c4be913c48cb50f3`。[准确完整CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/41392528064)已通过1,164源规则与2,272项PostgreSQL回归；原18000和独立18372已使用不可变镜像保护更新。以[当前执行清单](docs/evidence_c33a/release.json)及[证据说明](docs/evidence_c33a/README.md)为准，不用在跑的结果代替通过。

实际77迁移／163SQL表／476外键／135触发器／41ER；原75迁移字节保持。正式报告281页／140业务＋SF01，文件名不变。[业务指南](docs/C33_ARCHIVE_GUIDE.md)；WorkBuddy目前无需新的重复操作，患者受控复制下一批另交冻结工程。

以下历史记录保留原时点与范围。

### 历史归档交付：患者收退款展示与C3.3设计准备

本人费用构成 → 逐笔与分页 → 历史版本 → 原权限保持 → 验证交付 → 归档规格。

应用`0106de1f7c26a3ba1840865149de872943ca93f5`及本机冻结镜像通过[准确完整CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/41372429038)，1,164源规则／2,234PG；原18000和新独立18362已更新。已记账收款／退款总额、逐笔和日期、20笔分页及当前资金／历史收费说明在网站与小程序对齐；保留医保分担与待处理说明。全程只读，不改变原收退款审批、账单金额或权限。

75迁移字节与158SQL表／451外键／128触发器／38实际ER保持；155组原业务／密码／绑定／私有配置／DB卷／RC标签保留。冻结浏览器及原生真实HTTP10项、更新后七角色17项及三套加密独立恢复通过。报告保持266页／133业务＋SF01，扩展SU-113并完成视觉检查。[本轮证据](docs/evidence_patient_cash/README.md) · [WorkBuddy只读任务](docs/WORKBUDDY_C32C1_TASK.md)。

旧医疗六个工具场景及新费用数据／分页／隔离工具回传已收口，390宽通过；历史版本以受支持深链核对，原生picker手势未覆盖，留设备验收。[本轮回传审核](docs/WORKBUDDY_C32C1_REVIEW.md)。不重复原医疗决定、编译或非认证微信重登。375／430小程序设备矩阵、字体放大、手机、第二真实身份、平台体验及实际云端继续独立待验收；旧18315／18332／18342／18352及教师实例不变。本轮无新三十分钟容量声明。

下一阶段[C3.3归档与受控复制规格](docs/C33_ARCHIVE_IMPLEMENTATION_PLAN.md)为设计草案：A批独立归档及追加补正，B批本人申请和受控领取。本轮未建归档表、未赋权、未冒充已实现。以下为原交付时点历史，顶部状态优先。

### 历史归档交付：医疗代理与治疗前核对

最新工具收口（用户回传日期2026-11-02）：部署／26页编译及患者六个场景报告PASS，答复后的明确代理决定已闭环。Codex只读核对唯一新增决定、全部原医疗历史不变及无治疗／账单／资金副作用；原回传关联编号已更正，准确编号与问答全文保存在本机私有归档。[收口汇总](docs/evidence_c32bc/workbuddy-closure-20261102.json) · [完成说明](docs/WORKBUDDY_C32BC_CLOSING.md)。应用、镜像、报告与原业务基线保留。

本店专项前台核资料、负责医师确认适用性；患者或获准代理分别选择方案、处理医疗问答与决定。医师保存准确开治依据后再执行；已发生治疗如实补记并由另一医师复核。所有环节保留版本与实际责任人，不将预约代办、微信登录或纸件登记等同于医疗授权／可靠电子签名。

应用`7cd2de16c0632897dcee6e2774e289f012441f65`通过[完整CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/41306611538)，1,164源规则／2,223PG；本机18000和新独立18352使用冻结镜像，二十账号三十分钟容量及加密独立恢复通过，原账号／绑定／业务／配置保留。旧18315、18332、18342与教师实例未更新。

[证据与范围](docs/evidence_c32bc/README.md) · [业务合同](docs/C32BC_MEDICAL_PROXY_PREFLIGHT.md) · [WorkBuddy原冻结任务](docs/WORKBUDDY_C32BC_TASK.md)。报告266页／133业务＋SF01／38实际ER，固定文件名不变。官方工具本轮六场景已收口；手机／设备矩阵、平台体验和实际云端仍待条件。后续先补患者收退款展示，再按C3.3推进归档与受控复制，均不提前标为已实现。

C3.2B1步骤6已由用户回传闭环：4→20→22→23。以下保留各旧版本交付时点，旧“待步骤6收尾”不再表示当前待办。

### 历史归档交付：本人医疗决定

2026-10-31工具回传接续：已报告版本、当前微信重登、医疗决定与隔离PASS；Codex已在18342答复步骤6问题20，新增答复22，仅待[同一记录答复后继续](docs/WORKBUDDY_C32B1_CLOSING.md)。[来源与后端核对](docs/evidence_c32b1/README.md)分别保留；文档收尾不改应用、数据库结构或报告文件。非认证更新不重复要求真实微信重登。

应用`c40c2dd84a9ab0142c7a6e5dfc4ea8e30f9e4392`通过[准确完整CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/41177999254)，1,164源检查／2,180PG。本机18000与独立18342均为冻结镜像`sha256:90ecd8c5ae558957639dee279f239d9c25c5cb1c0a8492d5d815d76baa8d825a`；保护更新及更新后加密独立恢复通过。旧66迁移、原143组业务、账号密码、微信绑定、配置和数据库卷保留；新增3表在原库为空，不向原库造新临床案例。

[业务合同](docs/C32B1_MEDICAL_DECISIONS.md) · [执行证据](docs/evidence_c32b1/README.md) · [WorkBuddy交接](docs/WORKBUDDY_C32B1_TASK.md)。报告250页／125业务＋SF01／35ER，与实际149表／414SQL外键／117触发器一致。患者医疗代理、完整开治核对、归档、可靠电子签名、设备矩阵、手机和目标云端仍各自待验收；官方工具本批状态见顶部接续。

以下记录保留其交付时点和原范围。

### 历史归档交付：C3.2A：具体治疗说明与版本查阅

准确应用`08ba78183aba364865df57800c3df28684f7004b`通过[完整CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/41169142568)，1164规则／2154PG。18000及新独立18332已更新，旧18315保留原版，65份旧迁移追加到66，旧账号、绑定、配置与143组旧业务保留；加密独立恢复通过。正式报告240页，扩展原SU72／73，实际ER与JSONB字段一致。

[完整证据](docs/evidence_c32a/README.md) · [WorkBuddy新页工具回归](docs/WORKBUDDY_C32A_TASK.md) · [下一批规格](docs/C32_NEXT_INCREMENT.md)。P4工具已收口，P3本机由Codex验证；新方案页工具、第二真实微信、手机、固定HTTPS及平台体验分别待验收。医疗同意、医疗代理、开治与归档未实现。

以下保留前版本交付时点。

### 历史归档交付：WorkBuddy反馈收口与系统本体接续

应用`64ddf8100933ef8c9439e91bdccdd30f61d6ebcd`通过[准确完整CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/41156516935)，1,164规则／2,139PG；同提交arm64镜像`sha256:cda0c64396f7e8ac3829dc7aff69b4fa418df30335efb802d72e46ae4ed37393`完成本地验证，已保护更新18000和独立18315。前台发布入口、接受／拒绝／真实十五分钟到期、七角色、密钥文件及加密独立恢复通过。原143组业务、密码、绑定、数据库卷和65份迁移字节保留。原生客户端f402047不变；P1官方工具反馈已按用户回传归档。

[逐项证据](docs/evidence_wb_p4/README.md) · [WorkBuddy复测单](docs/WORKBUDDY_P4_PUBLISHING.md) · [C3.2任务](docs/NEXT_STAGE_C32_TASKS.md)。正式报告240页／120业务+SF01／33实际ER，修正候补发布岗位，文件名不变。P4小程序工具、第二微信、正向关联、固定HTTPS、手机及体验资格分别待验收；教师旧实例未更新。C3.2尚未实现。

---

### 历史归档交付：患者端跟进：登录反馈修复与独立业务联调

原生源码`f4020475277daa5d0d7eaac45594d85bcacb62ea`通过[准确完整CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/41065280427)，267原生检查／28账号处理场景及12项真实页面处理函数＋HTTP检查通过。后端仍为下方已验收C3.1应用，未切换镜像或改数据库；原微信绑定与密码保留。

[WorkBuddy接续](docs/WORKBUDDY_FOLLOWUP_20261030.md) · [证据](docs/evidence_wb_followup/README.md)。新双工程包含18000真实微信测试和18315独立合成业务测试，专用账号私下交付。工具／平台、手机、第二身份、固定HTTPS和密钥文件化分别保留未完成状态。以下C3.1继续是当前运行后端。

---

### 历史归档交付：C3.1既有文书能力交付

实际接诊 → 完整文书 → 医师确认 → 历史比较／追加更正 → 责任待办。

应用`90ddb5c7ca5f6dfbc4357ef958f37715a8867719`、镜像`sha256:3b17edf500e0f90b7e0ac71470179227d0f8579227b3d7729d32de75bd8a9d43`已保护更新本机18000；[准确完整CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/41015873261)通过。[分项结果](docs/evidence_c31/README.md)记录1,158规则、2,132PG、34专项、35精确镜像Chrome及21项原安装检查。

65份迁移，原64份保持字节；146表／402外键／114触发器／33实际ER。两次加密独立恢复与原系统副本升级通过。原139组数据、密码、私有配置、数据库卷和RC标签保留；正式报告240页、120业务用例加SF-01，文件名不变。

[病历业务合同](docs/C31_CLINICAL_DOCUMENT_CONTRACT.md) · [C3后续路线](docs/C3_RECORD_CONSENT_ARCHIVE_PLAN.md) · [WorkBuddy部署任务](docs/WORKBUDDY_C31_TASK.md)。小程序业务源码和独立教师实例未更新；真实微信一个账号的既有本地结果保留，手机／第二账号／体验版由部署方分别验收。C3.2治疗知情同意、可靠电子签名及C3.3归档尚未完成，不据此标记临床商用资格。

---

### 历史归档交付：WX1：本机真实微信与网站确认已交付

下一阶段系统本体开发见[C3规划](docs/C3_RECORD_CONSENT_ARCHIVE_PLAN.md)：病历文书→医疗同意→归档与受控副本；原制定时状态PLANNED；C3.1当前交付见本页顶部，C3.2及后续尚待实施。WorkBuddy继续只负责小程序部署。

真实微信登录 → 同一ADC账号 → 原患者权限 → 部署专责交接。

应用`379286ecedafe334ae821886c53fc2e51bbe2c2b`、镜像`sha256:17e868bae12944d6ad5dc13af964d615b8ca8dd2836c59cb6c7208c3cdd390ec`已保护更新本机；[准确提交完整CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/40999423309)通过。真实微信首次／重复登录及网站小程序码确认已使用一个真实账号在官方开发者工具完成，网站通过实际本机网关复测；未使用模拟手机号、验证码或平台响应。实际手机、第二微信账号、教师体验版和固定云端仍待验收。真实短信保持关闭。

原账号密码、业务历史、64份迁移和RC标签保留。142表／388外键／110启用触发器保持不变；加密独立恢复核对139组业务与认证记录，恢复后再使未完成认证挑战失效。原生客户端与交接c6d1e15的代码相同；独立教师实例未在本轮更新。正式课程报告文件保留，当前更新是认证运行及交接材料。

[WorkBuddy后端就绪回传](docs/WX1_BACKEND_READY.md) · [分项证据](docs/evidence_wx_live/README.md) · [机器可读结果](docs/evidence_wx_live/release.json)。历史D1及其他交付如下，按其原时点解释。

---

### 历史归档交付：D1：独立上线准备已交付

应用`b6a8169ec62a18926b18171b98165a657b205c1d`，准确[完整CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/40694177966)通过1,156规则／2,096PG。arm64与amd64镜像见[发布包身份](docs/evidence_d1/builds.json)。本机及独立教师实例已保护更新。报告228页，文件名不变。

[当前分项证据](docs/evidence_d1/README.md) · [部署／升级／备份／恢复](docs/D1_CLOUD_RELEASE.md)。二十店空库初始化及重复调用、80能力组合、同卷升级回退、142表加密恢复及ER一致性已通过；实际服务器、真实COS／微信／短信、手机和24小时持续观察仍未通过。服务器尚未购买。原Windows数据恢复UNRESOLVED。

后续文档变更保持准确应用字节／镜像不变，文档CI不替代完整CI。

### 历史归档交付：P1.5 小程序患者入口与完整画像

二十店实际能力 → 选店选医 → 患者授权 → 统一预约与就诊 → 本人结算 → 验证交付。

本地软件已完成交付：准确应用`5eea097b31874fd08258a02296cb24f10b0cce4c`、[完整CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/40437905634)通过1,127项源码规则／2,092项PostgreSQL测试；原系统与独立合成教师实例运行同一镜像。二十店四类基础服务共80组有实际医师／资源，60名课程医师及各店三幅图经版本审核；前台继续维护排班。

小程序24页，统一主页、预约、就诊、我的。轻量索引约58.2KiB；网站／小程序筛选和替代一致，医师／服务／实际日期贯通登录及患者切换，新增本人结算与历史版本；监护代约不扩大临床或账单权限。教师HTTPS真实工具82项筛选及42项二十店预约检查通过，21条新测试预约全部为取消或改期前身，原诊疗财务不变；隔离候选工具82／56／11项另存。两套系统各60项真实浏览器及七角色登录通过。

二十店二十账号30分钟9,000请求／1,800合法写入，p95为0.513秒，零失败、重复效果或OOM。明确同版本迁移来源的142表25,846行加密空库恢复14.358秒；首次等价DDL摘要停止及比较限制保留。原139组数据、70份配置、密码、数据卷与RC标签保留；新增配置单列，测试后再次加密备份核验。两套实例64迁移、142表、388外键、110触发器与31幅实际ER一致。

正式报告227页、113业务用例加SF-01、132表67图，Word／PDF文件名固定。可见小程序工程、ZIP、私有账号说明及当前开发预览码已交付。**手机实机按用户安排后置，不标全部验收通过。** 真实微信／短信、正式体验版、独立云端、大陆无代理与24小时观察分别待验收；历史UNKNOWN／UNDETERMINED和Windows恢复UNRESOLVED保留。

[患者办理与小程序位置](docs/P15_MINIPROGRAM_GUIDE.md) · [业务合同及追踪](docs/P15_PATIENT_ALIGNMENT.md) · [逐项证据](docs/evidence_p15/README.md) · [机器可读交付](docs/evidence_p15/release.json)。最后文档提交保持已验证应用代码和镜像不变。

---

### 历史归档交付：P1 画像、选诊与月度经营

资料完善 → 独立审核 → 二十店选诊预约 → 成本复核与经营分析 → 验证交付。

P1.1–P1.4本地交付完成。准确应用 `793a3ef61e19501d8f9a06e9a184293e49173645` 已通过[完整CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/40312653209)：1,127项规则、2,071项PostgreSQL测试及255项原生基础检查；同镜像运行在原本机与独立合成教师实例。

八城二十店均可选诊，新增60名医师、80项服务、40椅位及十四天排班；长沙包含轮诊。医师本人提交、各店主管审核版本；前台维护排班。月度成本独立复核、直接归属、工时分摊、缺失/零费用区分与修订月报已贯通，成本不产生付款。原业务及账号密码保留，课程新增配置单独列明。

五店和二十店均通过20账号、30分钟、9000请求及1800合法写入测试，p95分别0.326秒、0.753秒，无意外失败、重复效果或OOM。142表11962行加密独立恢复及原62→64迁移演练通过。两套实际实例各27项浏览器及七角色登录通过。

报告224页、112项业务用例及SF-01、131表67图；31幅实际ER对应142表、388外键、110触发器。原62迁移字节与RC标签保留。23页小程序开发联调包、固定名称Word/PDF及私有账号说明已放下载目录。

[试用路线](docs/P1_TRIAL_GUIDE.md) · [设计与指标合同](docs/P1_PROFILE_MANAGEMENT.md) · [分项证据](docs/evidence_p1/README.md) · [机器可读状态](docs/evidence_p1/release.json)。

真实微信/短信平台配置、独立云主机、大陆无代理访问及24小时观察仍待条件；课程测试不等同临床或商业资格。旧UNKNOWN/UNDETERMINED与Windows数据恢复UNRESOLVED保留。此前WX1及其他发布记录如下，按其时点解释。

---

### 历史归档交付：WX1 微信与患者账号协同

小程序登录 → 网站扫码确认 → 手机核验 → 原授权业务 → 保护更新与真实平台待验收。

准确应用`117e9d7ca3d7066e352f5264d067636c4719f0b4`已通过[完整CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/40279432272)，1,122项规则及2,005项PostgreSQL测试通过；同一镜像已安装到原本机18000和独立合成教师 HTTPS（`https://waves-heath-jason-chamber.trycloudflare.com`，历史临时隧道，已停用）。原账号密码、70份私有配置、数据卷和RC标签保留。

20页小程序已更新到可见下载目录并保留用户AppID及工具私有设置。正式报告202页、101业务用例加SF-01、27幅实际ER，与131表、356外键、103触发器一致。原库副本、含扫码与短信历史的演练库及教师131表2,073行加密独立恢复均通过。

**WX1真实平台总目标尚未全通过**：AppSecret、本人开发工具操作及CloudBase免费短信条件仍待补齐；真实微信、真机扫码和实际短信均未执行。临时Mac隧道、独立云端、正式体验版和商用资格分别验收。[分项证据](docs/evidence_wx1/README.md) · [联调指南](docs/WX1_GUIDE.md)。

### 历史归档交付：患者入口与可见试用包

准确应用 `99aa4b4920f8e99b743aea04f6c303a688b635e2` 已安装到原本机18000和独立合成教师实例。手机号验证码是同页登录／注册主入口；密码登录同页展开，患者页没有员工入口或独立大字模式，门店卡片删除重复联系／位置按钮。[使用与小程序位置](docs/PATIENT_ENTRY_GUIDE.md) · [实际证据](docs/evidence_patient_entry/README.md) · 当时教师网站（`https://ordering-designed-sports-salaries.trycloudflare.com`，历史临时隧道，已停用）。

完整CI1,122规则／1,972PG通过；两套系统真实Chrome与七角色登录通过。126组原业务记录和密码保留；原60迁移、数据库卷和RC标签不变，显式启用本地合成验证码。当前130表／353外键／103启用触发器。更新后教师130表／1996行加密空库恢复13.156秒。

19页原生小程序已交付到可见下载目录，官方离线编译通过；工具首次扫码和服务端口设置待所有者完成。真实微信、真实短信、IDE／真机／体验版、独立云端与24小时验收保持未完成。正式课程报告保持C6.1版，本次专项说明独立交付。

### 历史归档交付：教师试用：患者快捷登录与独立公网环境

准确应用`fb4fe431d49aa8c6b808770218c2fe1491314f40`已在独立合成教师实例交付；完整CI1120规则／1970PG、33项公网浏览器、130表加密恢复通过。当时试用入口（`https://courier-block-salon-festival.trycloudflare.com`，历史临时隧道，已停用） · [办理及真实配置](docs/WECHAT_SMS_TEACHER_TEST.md) · [执行记录](docs/evidence_patient_auth/README.md)。

当前可用合成验证码注册／换绑及原患者、排班、预约业务；真实微信和短信待实际平台条件。此实例依赖Mac临时隧道，用户明确不设置邮箱门槛，业务账号授权保留。原18000系统、193页C6.1报告及历史验收分别保持原范围，当前登录ER与专项说明已更新。

### 历史归档交付：C6.1B/C 本地结算与基金清算

原费用 → 唯一模拟结算 → 独立复核 → 基金分配与差异责任 → 原单撤销 → 保护交付。

准确应用`bc9d02837eba0c5f4b987b893d9f6af1ad577aff`已在本机交付，完整CI、1,117项规则／1,935项PG、359项浏览器、五店二十账号三十分钟9,000请求，以及129表加密恢复与原库副本升级通过。原112组业务、70份私有配置、账号密码、数据库卷和RC标签保留。193页报告、96业务用例加SF-01及26幅实际ER同步。[交付证据](docs/evidence_c61bc/README.md) · [办理指南](docs/C61BC_LOCAL_GUIDE.md)。

C0.4、C1-WX、C6.1A/B/C的既定本地流程已完成。真实微信、医保机构、云端、二十店业务容量、24小时及专业验收仍待对应条件；历史UNKNOWN、UNDETERMINED与Windows恢复UNRESOLVED保留。

### 历史归档交付：C6.1A

官方目录原件 → 独立资料复核 → 本店安排与收费适配 → 患者待遇版本 → 原费用结算准备。

准确应用6db99688fca0ff4be1e049360c3ab8eeddc03f73已在原本机交付，CI、1,106项规则／1,826项PG、53项同镜像Chrome及14项七角色HTTP、115表2739行加密恢复、原库副本升级及保护更新通过。原106组数据、70配置、旧密码、数据库容器卷和RC标签保留；课程配置与新审计单独列明。183页正式报告、90项业务用例加SF-01与22幅实际ER同步。[交付证据](docs/evidence_c61a/README.md) · [本地办理](docs/C61A_LOCAL_GUIDE.md)。

C6.1B/C资金闭环继续开发。真实微信、医保机构、云端、专业、新容量及24小时分别验收；历史UNKNOWN、UNDETERMINED及Windows资料未恢复状态保留。


### 历史归档交付：C1-WX

本地账号 → 联络来源 → 本人申请 → 独立前台核验 → 明确进入 → 原预约、改期与候补。

应用d0a05fe准确CI通过1,104项规则及1,765项PostgreSQL／HTTP／并发；同镜像67项跨端与权限、109表1,932行加密恢复、原库副本升级、本机保护更新及175页报告通过。原100组业务、70份配置、账号密码和数据库卷保留，三处前台核验职责正常维护。见[完整证据](docs/evidence_c1wx/README.md)、[本地使用](docs/C1WX_LOCAL_GUIDE.md)。

C6.1本地医保继续实施。真实微信、医保机构、云端、专业、二十店容量及24小时分别验收；历史UNKNOWN与Windows资料恢复状态保留。


### 历史归档交付：C0.4

公开找店 → 按需登录 → 授权患者 → 原统一预约 → 数据保护与恢复。

本地合成软件已交付：应用f9df57d、准备工具ba611d4的准确CI通过，应用镜像保持不变；77项隔离跨端、42项原系统检查、103表加密恢复、原库副本升级与保护更新完成。八省会二十店展示，长沙四店可约；原诊疗财务及70份配置保持。169页正式报告、82业务用例及18幅实际ER已同步。见[完整证据及边界](docs/evidence_c04/README.md)、[本地使用](docs/C04_LOCAL_GUIDE.md)。

C1-WX和C6.1继续实施；微信平台、实际医保、云端、专业、二十店容量及24小时另行验收，历史UNKNOWN与Windows资料恢复状态保留。


### 历史归档交付：C2.2–C2.3

确认检查 → 方案与本人决定 → 分阶段实际治疗与唯一开单 → 复诊责任与加工就绪 → 收退款、对账与保护交付。

C1.1—C2.3分批本地软件开发与交付已完成。最新应用`021a2183f52ff2170298134e610aea5d30fe28e7`通过准确CI、1,104项源码规则、1,688项真实数据库／请求／并发、五诊所610项跨端／财务检查，以及新的二十账号三十分钟9000请求容量。加密101表恢复、原库副本升级、本机保护更新和164页正式报告通过；原83组记录、70份私有配置、数据库容器卷和RC标签保留。见[完整证据](docs/evidence_c23/release.json)。

此次完成的是有明确业务合同的合成软件范围。真实专业审定、微信平台／体验版、云端、24小时及二十诊所容量仍单独验收；更宽的牙周、质控队列、签署归档、药事与材料保持后续计划。历史UNKNOWN和Windows资料未恢复状态保留。

以下保留原日期与范围。

### 历史归档交付：C1.2

专业证据与期限 → 独立审核 → 限定门店／服务／动作 → 跨店身份核对 → 指定医师接收 → 本人终止披露。

C1.2已在合成本机环境交付，准确应用提交、五诊所跨端验收、加密独立恢复、原库副本升级及原系统更新通过。报告为134页、67项业务用例加SF-01，九幅ER与本机80表／205条外键／50项触发器一致。详见[执行证据](docs/evidence_c12/release.json)及[C1.1–C2.3进度](docs/C1_C2_PROGRESS.md)。

C2.1、C2.2、C2.3继续开发；真实专业、微信平台、云端、新临床容量及24小时运行不由合成验收推定。历史UNKNOWN与Windows资料未恢复状态保留。

---

### 历史归档交付：C1.1 患者关系与预约代办 2026-10-23

前台关系受理与核验、明确职责和有效期授权、网站与小程序就诊人切换已实现。共用预约、改期、取消和候补，代约不扩大病历、账单或临床同意权限。[业务说明](docs/C11_PATIENT_RELATIONSHIPS.md) · [执行证据](docs/evidence_c11/README.md)。本地完整回归、准确提交CI、同镜像五店衔接、加密独立恢复、原数据库复制升级及本机更新均通过。应用提交 `edcb6eb2b89ee54375afd24ea7cff364df7b87a2`，原数据与70份配置保留。三份追加迁移保留原40份；真实ER为73表、181条外键、43项触发器，报告新增SU-60—63。

以下历史保留原日期和范围。

### 历史归档交付：C0.3 patient-channel acceptance 2026-10-23

[Executed regression and protected delivery contract](docs/C03_RELEASE_ACCEPTANCE.md) · [Evidence](docs/evidence_c03/README.md). C0/C0.2 now have actual local PostgreSQL and browser evidence. Clinical workspace route shadowing is fixed. [Exact application CI](docs/evidence_c03/application_ci.json), [restore](docs/evidence_c03/encrypted_restore.json) and [protected installation](docs/evidence_c03/delivery.json) passed. The final documentation commit leaves the tested application code/image unchanged; the historical candidate records below keep their original execution limits.

### 历史归档交付：C0 patient service implementation 2026-10-22

Patient needs → published service scope and fees → clinic/team → available time → explicit booking.

[C0 implementation and release status](docs/C0_SERVICE_RELEASE.md) records the customer service pages, clinic-owned publication/preview, multi-role continuation and visit reason. 1,090 local rule/source checks pass. Forty-one new Django cases and five updated entry cases are authored but unrun. Docker access and dependency-network restrictions block framework/database execution here; the running local system has not been updated. This is a source candidate, not a commercial release. All 39 historic migrations remain unchanged; one additive migration is pending execution.

### 历史归档交付：Commercial V2 product program 2026-10-22

The user selected independent deployment per dental chain and full clinical
replacement, including electronic records and prescriptions. The
[master plan](docs/COMMERCIAL_V2_MASTER_PLAN.md),
[inspected baseline](docs/COMMERCIAL_V2_BASELINE.md) and
[acceptance backlog](docs/COMMERCIAL_V2_BACKLOG.json) now govern development.
Customer experience, professional authority, structured dental care, signatures,
prescribing/fulfilment, traceability, financial integration and supported
production operation are explicit release requirements.

This increment changes planning/instructions only. Application behavior,
migrations and the running Mac are unchanged. The preceding local entry
increment and its unexecuted/deployment limits remain recorded below.

### 历史归档交付：B1.6 系统入口与本人核验 2026-10-22

加入公开只读入口、同源业务导航、六条带预期和异常的跨岗位路线、岗位筛选及仅在本页保留的人工核对记录。便携入口替换旧Windows说明，复用相同目录连接本机系统。未新增迁移或业务权限。

本地1,060项源码/规则与JavaScript语法检查通过；新增Django检查尚未运行；GitHub上传因自动审批无法核实目标仓库授权而被拒绝，本阶段CI未运行。当前会话的Docker、本地监听与文件浏览器权限受限，原运行实例未更新，本阶段浏览器及原实例新页面验收仍待执行。已有员工登录页已实际打开。见[业务与验证边界](docs/B16_ENTRY_AND_VERIFICATION.md)。

本人反馈修复 → 目标环境回归及保护更新 → 微信IDE与真机 → 教师HTTPS云端，按各自条件推进。下文保留已交付历史。

### 历史归档交付：B1.5.3 患者页面与小程序候补衔接 2026-10-21

患者服务中心集中展示下一次就诊、候补进展与待确认邀约，网站和原生渠道使用一致的办理层级。小程序支持候补登记、邀约新增／替换、拒绝、退出及历史；前台继续在网站明确发布。修复跨店服务误用、邀约改期表单衔接和服务名称快照显示；原39份迁移、69表和六幅ER保持一致。

已通过1,052项规则、1,402项PostgreSQL／HTTP／并发、五店258项跨端联调、48项独立事实及九页官方离线语法编译。见[业务说明](docs/B153_PATIENT_SERVICE_CENTRE.md)与[证据](docs/evidence_b153/README.md)。课程报告保留固定文件名与完整规约，本机更新先加密保护资料、配置和历史。

准确应用提交CI已通过，本机已使用同一验证镜像更新；原66组业务资料、70份配置和数据库容器保留。加密备份独立恢复69表、30,196条记录及42项触发器；详见本阶段交付证据。

原B1.5.2微信平台试用仍等待注册AppID、IDE实际预览、真机、体验成员与合适域名；云服务器尚未购买。既有容量、观察和历史恢复按原证据保留，当前页面改进不构成商用认证。以下为原阶段记录。

### 历史归档交付：B1.5.1 原生患者小程序与教师交付准备 2026-10-21

已加入原生工程 `clients/wechat` 和受控患者接口 `/api/mini/v1/`，支持课程账号登录、服务时段、预约、普通改期、取消、历史及人工协助。所有写入复用现有业务命令；网站／小程序并发争用同一椅位只能保留一个有效预约。39份既有迁移、69表结构和历史记录保留。

已执行32项真实接口与并发、60项源代码／传输、6项独立导入包、五店65项实际Page逻辑联调、35项真实Chrome网站读回及48项独立业务事实。完整既有回归通过，准确应用提交CI与本机交付证据已追加至[本阶段记录](docs/evidence_b15/README.md)。本机更新先加密保护原数据和配置，固定课程报告文件名。

教师使用原生患者小程序和完整员工网站；后续云端仅分配课程账号使用。小程序账号尚未注册，服务器尚未购买，微信工具编译／真机／体验版以及独立云端验收未完成。[交付顺序与域名要求](docs/COURSE_TEACHER_DELIVERY.md)已经单独列明。既有容量结果和未完成事项保留原状态。

以下内容是前一阶段记录。

### 历史归档交付：ADC v1.0.0-rc.1：批次A/B交付与范围冻结

#### B1.4 患者自助改期 — 2026-10-21

患者本人从待就诊清单选择本店同服务候选，核对原新医师、时间与时长后明确确认。普通改期、本人有效邀约、资源占用、唯一后继及确认回执同事务保存；失败保留原约，真正取消继续原因跟进。前台仍负责排班，历史接待和接受事实保留。[业务合同](docs/B14_PATIENT_RESCHEDULING.md) · [执行证据](docs/evidence_b14/README.md)。

1046项规则、1345项数据库／HTTP／并发、五店173项浏览器、两店68项临床收款及45项独立业务核算通过。五店20患者三十分钟9000请求，900次实际改期，p95 0.453秒；零意外失败、重复、可见OOM或重启。加密恢复69表36349行和42项触发器一致。最终应用`428070b`已通过[准确提交CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/39536764923)并更新本机；[交付证据](docs/evidence_b14/delivery.json)记录66组原记录和70份配置保留。

课程报告保留58业务用例与1共享核验，将SU-40标为已实现，新增改期序列及第六幅实际ER；原39份迁移不变。小程序、公开注册、跨店自助改期、独立公网与真实24小时观察仍单独推进。以下按日期保留历史事实。

#### B1.3.1 前台排班与数据库关系优化 — 2026-10-20

前台当前店负责出诊新建／调整、接收控制及候补发布，新增日周排班和调班跟进期限；主管继续资源目录与独立复核。修复维修页旧权限依赖及非整点空档取整，追加同店、科室、双来源及完整区间约束，原37份迁移不变。[业务与后续](docs/FRONT_DESK_SCHEDULING_PLAN.md) · [执行证据](docs/evidence_b131/README.md)。

1046项规则、1299项真实数据库／HTTP／并发、五店293项浏览器及42项独立业务核算通过。三十分钟五店20账号9000请求p95 0.349秒、零意外失败／重复／OOM；四处显示修正另有范围明确的源码等价核对。加密恢复69表32356行及42项触发器一致。最终应用`2c45d6d`已通过[准确提交CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/39464670340)并更新本机；[交付证据](docs/evidence_b131/delivery.json)记录66组原记录、70份配置与原卷保留。

正式报告新增SU-58日周排班及第五幅ER，并同步五幅旧岗位图、职责和验证。患者自助改期、小程序、公网和真实24小时继续按后续门槛推进。以下按日期保留历史事实。

#### 前台排班与数据库设计规划 — 2026-10-20

用户明确日常排班由前台负责，下一实施改为[B1.3.1前台排班与数据库设计优化](docs/FRONT_DESK_SCHEDULING_PLAN.md)，其后再做B1.4患者自助改期。当前出诊维护、接收控制及候补发布仍要求主管；本次交付规划及报告，没有把权限迁移写成已实现。

新增[真实数据库ER](docs/database/README.md)、完整字段／170条实际外键目录和可复现源文件，结构基线为当前69表。正式报告113页、76表32图、57项业务用例及1项共享核验；第4.13节补充ER，第4.14节细化排班职责，第6.2节调整开发顺序。当前运行应用及B1.2＋B1.3验收边界保持原记录。以下按交付日期保留历史事实。

#### B1.2＋B1.3 电话接待与诊疗资源协同 — 2026-10-19

核心业务`43b5037`验收后，最后界面及报告版本`63c2733`通过[准确提交完整CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/39235771285)并更新本机。交付独立接待及沟通历史、完整建档与明确同意、统一服务／资源核验、邀约暂占转正、维修影响、同时间兼容替换和到诊实际占用核验。[业务合同](docs/B12_B13_RECEPTION_RESOURCES.md) · [完整证据](docs/evidence_b12_b13/README.md)。

1,046项源码、1,256项真实PostgreSQL／HTTP／并发检查通过，新增56项；五店真实Chrome办理及41项独立业务核算、992项容量事实核算通过。三十分钟容量实测`a313aef`，9,000请求p95 0.352秒，无意外失败／重复效果／OOM；最终两处显示和负面输入修复通过有效路径等价核对，未声称另测三十分钟。最终加密独立恢复69表32,527行、空库就绪后3.459秒。

本机原51组记录、70份配置、原数据库容器／卷和RC标签保留；两店通过正常业务命令新增10台合成设备、8项服务和12个未来时段，复用2原时段。九个原有账号七角色189项授权读取检查通过，含已发布课程服务的可行候选与只读确认。一次时钟不一致造成监测退出，旧观察加密保留，明确重置及主机事件处置后恢复六项健康，连续24小时仍未通过。

正式报告108页、57业务用例＋1共享核验、75表28图；SU-39／54已实现，新增SU-57资源目录规约，教师文件名保持不变。保留原31份迁移，追加6份。下一阶段B1.4患者移动网站与自助改期；小程序、公网、安全与历史Windows原数据恢复继续保留各自未完成状态。以下为历史交付。

#### B1.1 取消分析与服务改进 — 2026-10-19

已交付本机并同步GitHub。应用 `75056a7` [CI通过](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/39210907593)，新增本店星期×开始时段分析、原因跟进、实际另约凭据、措施执行及另一主管复核。修复长编号手机溢出、本地化日期默认值和未完整观察窗口；负责人失效可重新分配。

[完整证据](docs/evidence_b11/README.md)：1,046源码规则、1,200数据库/请求/并发（45项新增），五店Chrome114项、42项独立核算及54表加密独立恢复；本机9账号7角色149项只读检查。48组原业务、70份配置、原数据库容器/卷及RC标签保留，仅新增3个空业务表和相应权限元数据。旧监测观察加密保留，新应用及主机观察健康；不作24小时结论。

[正式报告](课程报告/README.md)为102页、56业务用例及1共享核验，新增原因跟进和措施复核规约；重绘两张领域关系和两张独立状态图。原历史报告不修改。当前合成示例不证明真实取消规律或实际改善；独立恢复的等价SQL结构比较限制见[恢复方法](docs/evidence_b11/recovery.md)。

下一步[预约业务B1.2电话接待](docs/APPOINTMENT_BUSINESS_PLAN.md)：咨询、资源核对、候选协商、联系责任、明确同意和转正式预约。自助改期、科室资源、小程序后续实施。真实24小时、安全、公网以及Windows原始数据恢复均保留未完成状态。

#### 已交付应用与工程记录


历史记录（2026-10-18）：R2.4.3 等价容量与 UX2 已交付 Mac。五诊所、二十账号、30分钟9,000次、1,800合法写入，p95 0.3090秒；有界财务导入与通知单独核对。优化预约编号/清单、接诊错误定位和财务分组，原30份迁移不改。[执行及交付](docs/evidence_r243/README.md) · [UX2](docs/evidence_ux2/README.md) · [课程报告](课程报告/README.md)。下一步R2.4.4真实24小时与安全复核；服务器未购买，R2.5公网及Windows原数据恢复未完成。下文保留历史交付。

#### R2.4.2 业务依赖恢复与UX1界面更新 — 2026-10-18

应用 `1977b4b` 已通过[准确提交CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/39184693082)并更新Mac镜像。完整回归1,046项源码/规则、1,152项真实PostgreSQL/HTTP/并发通过；四类真实依赖中断28项、应用换址7项、三种网关语法及真实浏览器60项通过。[执行证据](docs/evidence_r242/README.md)与[处置手册](docs/R242_DEPENDENCY_DRILLS.md)保留影响、责任、恢复及独立事实核对。

修复应用重建换址后网关沿用旧地址的502。界面更新统一登录与工作范围、手机导航、前台预约/患者入口和财务待审/对账/日结入口；沿用原业务权限、预览与独立复核。[研究、测量及截图](docs/evidence_ux1/README.md)区分工程检查与尚未开展的用户访谈。

Mac更新前后验证加密备份，48项原业务摘要、70份配置、原卷及RC标签一致。计划更新应用、worker、observer与网关，数据库容器保留。旧观测和主机事件加密保留，新身份建立六项健康观察；原库无故障注入或测试业务提交。Mac九账号、七角色授权读取通过93项检查。课程报告更新为81页，文件名不变。

下一步R2.4.3等价容量与UX2清单/表单细化；真实24小时、安全复核和公网另验。服务器尚未购买，Windows原始数据恢复仍未解决。以下为历史交付记录。


#### R2.4.1 主机事件与故障处置 — 2026-10-18

主机工具 `837a834` 已通过[准确提交 CI](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/39180157857)并更新 Mac。
[执行记录](docs/evidence_r241/README.md)包括 1,042 项源码/规则、1,152 项真实 PostgreSQL/HTTP/并发回归及 21 项独立主机检查，含真实 48 MiB 容器 OOM。
[私有工具与手册](docs/R241_HOST_EVENTS.md)区分停止、重启、OOM、采集不可达和观察缺口，保留认领、处置、新采样验证及关闭历史。备份结果另记，不代替恢复点凭据。

Mac 加密备份已核验，48 项业务摘要、70 份配置、原卷和 RC 标签保持一致；五个原服务未重建，应用仍是 `02a9dbc`。主机采集进程已显式启动，未安装新的定时任务，Mac 睡眠或失联仍形成观察缺口。课程报告维持固定文件名和 78 页大学课程版式。

更新时发现原监测器因时钟不一致退出：已加密保留历史、显式恢复同一监测器，并在新主机事件簿中认领、处置和验证关闭。该处置不证明24小时连续运行。

下一步为 R2.4.2 真实业务依赖故障演练。等价容量、真实 24 小时、安全复核和公网门槛仍独立；服务器尚未购买，Windows 原始数据恢复未解决。


#### R2.3 independent recovery tools — 2026-10-18

Host tool `20961ba` adds a shared PostgreSQL snapshot for dump/facts, full-table
comparison before runtime startup, and authenticated restore receipts bound to
source ciphertext, original point, application, key and distinct target storage.
Encrypted monitoring history is retained as history; it never becomes current
health. Older archives remain readable without invented verification.

[Executed evidence](docs/evidence_r23/restore_acceptance.json) records 1,016 rule
checks, 1,152 PostgreSQL/HTTP/concurrency regressions and 24 real-age/PG restore
success/refusal checks. An independent empty target matched 51 tables/29,144 rows;
restore, comparison and startup took 15.868 seconds after replacement readiness.
Transport was simulated locally, not SSH/cloud protection. Exact tool CI and
protected Mac delivery are recorded [separately](docs/evidence_r23/restore_delivery.json).
The current [78-page course report](课程报告/README.md) preserves its stable name,
complete specifications and university format. All 30 migrations and business
runtime `02a9dbc` remain unchanged. [R2.4 local operational acceptance](docs/R24_ACCEPTANCE_PLAN.md)
is next; capacity/24-hour/security and real cloud readiness remain unverified.


#### R2.3 first recovery-tool increment historical record — 2026-10-18

Repository navigation now separates the current [course report](课程报告/README.md),
editable report sources, business/operations documentation and historical evidence.
The teacher-facing PDF and Word use stable student-name/number filenames.

[Recovery tools](docs/R23_RECOVERY_FRESHNESS.md) now record created and
current-key-verified downloaded copies separately; complete batches are checked
before publication/pruning. Recovery age uses the original source point, and
stale server observations remain UNKNOWN. Independent restore receipts are still
unimplemented/UNKNOWN. This first tool increment does not complete R2.3 or R2.
[Executed scope](docs/evidence_r23/README.md) distinguishes synthetic real-age
checks from PostgreSQL regression and the pending restore/cloud gates.

No business migration, UI change, new grant or runtime restart is required for
this host-tool update. Running Mac application remains the accepted R2.2 image.

#### R2.2 progress and condition observation — 2026-10-18

Application `02a9dbc` adds private worker/collector state and independent
observer-failure detection, preserving all 30 migrations and existing permissions.
Due work excludes future retry; responsibility acknowledgement does not erase a fault.
[Executed evidence](docs/evidence_r22/README.md) records 978 source checks,
1,145 PostgreSQL/HTTP/concurrency tests, 32 live fault checks, 869 isolated browser
assertions and a 50-model encrypted empty-target restore. [Exact application CI passed](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/39134681755).
Protected Mac delivery preserves 48 durable fingerprints and 70 private files;
437 authorized-read browser assertions pass. The current report follows the
supplied university course format: bilingual abstracts, six chapters, original
models, SU-01—38 and SF-01 appendices, and executed evidence. Frozen RC files remain.

Next is R2.3 recovery freshness. Full R2 load/24-hour/security acceptance and
independent cloud remain pending; original Windows-data recovery is unresolved.

#### R2.1 diagnosis and logging — 2026-10-18

Server request IDs, safe errors/logs and measured size rotation are implemented.
[R2.1 contract](docs/R21_SAFE_DIAGNOSTICS.md) and
[local acceptance](docs/evidence_r21/README.md) record unchanged permissions,
independent financial facts and encrypted restoration. Exact-commit CI and
protected Mac rollout are completed in [the delivery record](docs/evidence_r21/delivery.json).
Application `ccdcdcd` preserves 48 durable fingerprints and 70 private files;
410 Mac browser assertions pass. No migrations are added.

#### Historical planning update — 2026-10-18

The application baseline is delivered R1 financial evidence at `6a06f35`.
[Current report: Word/PDF/Markdown](docs/report-source/README.md) records its
executed local acceptance and the next [R2 operational assurance plan](docs/R2_OPERATIONAL_ASSURANCE_PLAN.md).
The first coding batch is safe request correlation and structured operational
logging, followed by worker/backlog and backup/download/restore freshness.
This update changes documentation only. R2 implementation and cloud acceptance
remain pending; dated sections below retain their historical scope.

#### macOS development — 2026-10-12

Source migration was resumed by the user. `v1.0.0-rc.1` preserves the supplied
Windows ZIP; `main` contains the Mac launcher and verified fixes. Use
`RC_MACOS.sh` and `docs/MACOS.md`. The Windows host was reset and no database
backup was supplied, so the Mac demo starts with synthetic data. The release
account below describes the original archive; current validation is recorded in
`docs/evidence_macos/`.

#### Runtime reliability — 2026-10-13

The notification worker now shuts down at the current event's transaction
boundary on SIGTERM/Ctrl+C and checks its stop flag before admitting further
events. Real PostgreSQL child-process tests verify restart, deduplication,
termination during insertion, and rollback after SIGKILL before commit.
Mac `start` builds the current checkout before stopping the previous runtime,
so a build failure does not stop the existing demo. Business scope and all
existing models/migrations are unchanged. Worker evidence is recorded in
`docs/WORKER_PROCESS_ACCEPTANCE.md` and
`docs/RC_ACCEPTANCE_RECORD.json`.

#### G3 browser acceptance — 2026-10-13

Both real browser routes passed with PostgreSQL facts and independent financial
oracles. Repairs correct care/finance control labels, permission/read-only
recovery, and READY task wording. No models or migrations changed. Seven roles,
stale/revoked contexts, lost responses, narrow Chrome layouts and keyboard
confirmation boundaries are recorded in `docs/G3_BROWSER_ACCEPTANCE.md`.
G2 original-backup recovery and G4 public deployment remain NOT_RUN.

#### Course online deployment preparation — 2026-10-14

The selected next target is a one-month Hong Kong Ubuntu server, a fixed free
hostname, writable synthetic business operations and Mac backup synchronization.
New tooling provides explicit access mode, pinned builds/SSH publication,
encrypted backup/recovery and a bounded mixed workload. Existing Mac read-only
deployment and all 16 migrations remain separate. See docs/COURSE_ONLINE.md.
The server is not purchased; cloud acceptance remains NOT_RUN. The G3 status
above records its date; current G4 is PARTIAL in docs/RC_ACCEPTANCE_RECORD.json.

#### Business follow-up development — 2026-10-14

The user requested improvement across the business chain after deployment
preparation. Role-specific work lists now surface overdue appointment outcomes,
unclosed care, coordination ownership/review, patient offer deadlines and
quarterly financial blockers. Appointment/correction filters retain pagination.
All links return to existing permission-checked confirmation workflows; GET
never performs a business operation. No models or migrations changed. See
docs/BUSINESS_FOLLOW_UP.md for current local evidence, separate from G3/G4 history.

#### Replacement appointment workflow — 2026-10-14

Current-clinic front desk staff can find bounded replacement intervals using the
original duration, compare both arrangements and explicitly confirm. Patient and
dentist conflicts across clinics and live waitlist holds are checked. The original
is released only inside the successful transaction that creates its unique
successor. Signed previews bind the workspace, source version and admission
revision; repeat confirmation returns the saved successor's current state.
No models or migrations changed. Local validation passed 884 source checks,
793 PostgreSQL/HTTP tests, 57 complete-flow and 14 recovery-page Chrome checks,
plus an independent database oracle. See docs/RESCHEDULING_OPTIMIZATION.md.
These are local development results; historical G3/G4 and Windows recovery
statuses remain separate.

#### Care, finance and equipment development — 2026-10-14

The user authorised business-process refinement and the addition of finance and
equipment functions. The assigned dentist can save draft care facts and check
completion blockers. Closed-care review shows the published treatment record and
existing bill. Receipts/refunds and equipment-fee requests require a different
finance account to approve or reject; pending requests never count as received
money. Current receivables retain the distinction between billed revenue, posted
cash and a refund balance after bill correction.

Current-clinic managers can register equipment and retain maintenance, service and
retirement history. Device changes do not automatically change appointments or
post costs. Four additive migrations create three tables and source/history
guards; the original 16 migration files remain unchanged. The existing seven
roles and quarterly cost/income policy remain intact. See
docs/CARE_FINANCE_EQUIPMENT_WORKFLOWS.md and its separate local execution evidence.
This business increment does not complete the pending cloud course acceptance.

#### Historical account from the supplied Windows RC archive

候选源码基于完整alpha.10重建；中断目录中的图像不作为代码完成证据。运行基线仍为Windows v0.7，Mac暂停。此次不新增大型业务模块，而是整合可核对、可启动、可验收的课程候选。

#### A：运营核对与交互
固定数据中的预期值独立保存，不调用生产算法生成expected。两行0.500×0.01分别舍入为0.01，总0.02；收入199.98与全体两位牙医成本130给出利润69.98/基金7.00；更正后收入99.99、利润-30.01，旧版本保留199.98。确认零、未填写成本、成本但无收入者、未知状态分母、季度半开区间各有明确反例。
跨模块测试定义覆盖实际治疗与发布账单、目录调价不覆盖旧账单、数字更正与季度重算，以及暂停、任务、原预约取消、通知、独立复核与出诊维护。自动服务链不等于全部界面已经操作；完整手动路线单独提供。
全局UI在原有角色工作台上增加字段错误摘要与焦点入口、只读说明，并统一“逐步操作指南/操作问答”。不自动提交、不修改用户字段值、不通过隐藏按钮替代权限。

#### B：三种互不混淆的运行路径
|路径|目的|保护|
|---|---|---|
|verify|临时空库运行集中G1|独立配置/随机项目，不挂载旧卷，不读原.env；记录真实依赖|
|new-demo|新建持久合成演示|新.rc/新项目，拒绝已有RC数据卷；仅空库初始化，密码仅进私密文件|
|import-copy|演练旧合成数据升级|只接受可信私密备份；只恢复到新空RC库；不seed、不改密码，不连接原数据库|
|start/stop|管理已经准备的RC|按顺序准备schema再启Web/worker；只停止本RC服务；无删除卷操作|

导入先用pg_restore单事务恢复，然后核对一组明确旧表的稳定行摘要，应用迁移后再次比较。覆盖账号凭据及激活/牙医绑定、患者核心资料、预约、账单、版本、候补、邀约和审计。摘要没有覆盖所有表/字段，也没有取代源备份完整性、金额或授权人工核验；MD5用于同一可信副本的差异定位，不是来源认证。
所有恢复均是新副本，不进行原地降级。正式交接前必须人工冻结所有旧写入端并重新导出最终备份；演练备份不包含导出之后新增的数据。回退不能忽略新版本新增业务。

#### 冻结范围与延期
保留核心接诊/结算/更正/运营、七角色与范围、资料登记维护、候补有限最大匹配、出诊维护及接收控制、责任任务、站内任务消息与有限重试、手动指南及限定候补结果核对。
多资源/CP-SAT、通勤优化、专业资格认证、真实收款/医保税务、临床AI、短信邮件、通用代理操作、Mac迁移延期。站内消息仅覆盖任务事件。

#### 开发检查与未验收项
本轮799个基础方法、候补18/出诊16条JavaScript、全角色UI672/通知756/任务888条静态断言实际通过。680个PostgreSQL测试方法已编写（新增7），没有执行。16份迁移和11份模型文件保持父版字节。
当前缺少Docker/Django/psycopg/PostgreSQL；依赖获取失败。RC命令只经源合同和纯配置测试，未在Windows/Docker真正启动。真实回归、恢复、浏览器、worker故障恢复和公网仍分别属于G1/G2/G3/G4。

#### 课程报告
R5是由已纠正字体/UML的R4.4继承并合并SU-26—38的完整整合稿。38份系统用例、1份共享子功能、19幅模型和2幅历史观察图；保留案例事实/分析假设/项目决定/验证状态的区分。不把微信通知恢复为编号[16]参考文献。实际日志和报告只是候选证据，不能称为部署认证。

#### Finance/equipment handoffs — 2026-10-14

Receipt/refund screens now expose pending amounts and one-candidate balance effects.
Obsolete requests are identified before review, with rejection preserving history.
Equipment fees are reconciled from source events, including unrequested, unknown
and explicit-zero facts; maintenance offers an explicit manager-selected path to
existing intake, coordination and availability commands. Native date defaults use
ISO widget values. All 20 migrations remain unchanged; no schema or role expansion.
See `docs/FINANCE_EQUIPMENT_HANDOFFS.md` and
`docs/evidence_finance_equipment_followup/acceptance.json`. Independent cloud
readiness and historical Windows-data recovery retain their separate status.

#### Commercial foundation — 2026-10-14

The user requested continued development toward commercial use. Equipment source
costs can now be supplemented/corrected through a manager request and independent
finance review, preserving original events and every decision. Pending cash must
be resolved and posted expense reversed before a cost amendment; a pending cost
amendment blocks new fee requests. Cash retains its exact approved cost basis.
Three additive migrations preserve all original 20 migrations. No roles, care,
bill or scheduling semantics expand. See docs/EQUIPMENT_COST_AMENDMENTS.md and
docs/COMMERCIAL_DEVELOPMENT.md for responsibilities, evidence and staged gates.
Independent cloud/course acceptance and large commercial readiness remain separate.

#### Daily reconciliation — 2026-10-15

Clinic managers can prepare four-category daily cash reconciliations with explicit
evidence and discrepancy responsibility. Independent finance review requires equal
gross amounts, no pending cash and current facts. Rejected or reviewed days reopen
as retained new versions; late facts never silently rewrite earlier approvals.
Two additive migrations preserve all previous 23 migrations. See
[Daily reconciliation](docs/DAILY_RECONCILIATION.md) and its executed evidence.
Bank/payment channels, sealed accounting periods, independent cloud deployment and
commercial-scale acceptance are separate outstanding work.

#### Maintenance responsibility — 2026-10-15

Clinic managers can assign stopped-equipment work orders, follow deadlines, submit
repair evidence and obtain another manager's acceptance. Every action is retained.
Acceptance creates one exact service event; fee posting and scheduling changes
remain explicit separate workflows. Cancelled managed cases cannot bypass review
through the legacy status command. Three additive migrations preserve the prior 25.
See [Maintenance work orders](docs/MAINTENANCE_WORK_ORDERS.md) for role boundaries,
legacy declaration scope, verification and remaining commercial requirements.

Maintenance local acceptance: 884 source / 1,042 PostgreSQL-HTTP-concurrency / 704 browser / 89 independent database assertions. All 45 model and association fingerprints match after an encrypted empty-target restore. See [maintenance evidence](docs/evidence_maintenance/acceptance.json). Cloud/commercial acceptance remains incomplete.

</details>
