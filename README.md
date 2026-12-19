# ADC 口腔门诊系统

> 中南大学商学院信管 T2401 张加良 · 《系统分析与设计》课程项目｜Django + PostgreSQL 17.8 + 31 页原生微信小程序 + 《软件方法》课程报告

**[进入门诊系统（12 岗位公网体验）](https://lijiahao.duckdns.org/experience/)　｜　[阅读课程项目报告（322 页 PDF）](课程报告/课程报告_张加良_8210241102.pdf)　｜　[Release 资产直下](https://github.com/Zhang646967/adc-dental-clinic/releases)　｜　[微信小程序查验](clients/wechat/README.md)　｜　[5 分钟教师导览](docs/TEACHER_WALKTHROUGH.md)**

| 核心交付与评阅直达 | 实证规模与验证状态 | 直达链接 |
| --- | --- | --- |
| **1. 官方《软件方法》课程报告** | **322 页**终稿（前置 13 + 正文与参考文献 120 + 附录 189；`6,352,615` B）+ **69 张 Astah 原生矢量图**（含 `图 5-19`，16 张物理 ER 核对 PG 17.8 的 90 条外键）+ **18 张逐像素核验实景截图**（14 Web + 4 小程序，`图 6-1..图 6-18`）+ **176 项用例规约 + SF-01**（`SU-01..SU-177`，跳号 `SU-20`）；34 主目录／87 图目录／218 表目录／220 书签 | [仓库直览 PDF](课程报告/课程报告_张加良_8210241102.pdf) · [报告导览](课程报告/README.md) · [最新 Release `v1.2.0-final-polished` 直下](https://github.com/Zhang646967/adc-dental-clinic/releases) · [首次冻结定稿 `v1.0.0`](https://github.com/Zhang646967/adc-dental-clinic/releases/tag/v1.0.0-course-final) |
| **2. 公网 12 岗位实景体验** | 免注册一键切岗（不开放 `SYSADMIN`），每日自动刷新当日排班与满格演示样本，**有效开放至 `2027-01-31 23:59`（北京时间）**；到期可本机 Docker 一键复现 | [公网体验入口](https://lijiahao.duckdns.org/experience/) · [全岗位体验指南](docs/TEACHER_WALKTHROUGH.md) |
| **3. 自动化 CI 全绿验证** | **PostgreSQL 17.8 四分片 `130` 模块 / `2,644` 项（661×4，零跳过）+ 静态与契约检查 `1,251` 项 + 原生微信小程序 `750` 项静态与结构检查 + `22` 组行为套件 `638` 项用例**（合计 `4,645` 项主检 / 含行为套件 `5,283` 项；官方离线编译 31 WXML / 11 WXSS 全过） | [ADC validation (`50341635259`)](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/50341635259) · [ADC document integrity (`50341635167`)](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/50341635167) · [版本与验证基线](RELEASE_CURRENT.md) |
| **4. 数据库与原生小程序工程** | **112 份应用迁移**（+ 15 份 Django 内置迁移 = 127 迁移）、**203 张 SQL 表 / 578 条 SQL 外键**、53 份 PG 触发器迁移；**31 页原生微信小程序**已开通微信真机体验版扫码，并支持 10 秒零依赖复验 | [数据库结构](docs/database/README.md) · [微信小程序扫码查验](clients/wechat/README.md) · [最新 Release](https://github.com/Zhang646967/adc-dental-clinic/releases) |

门诊首页的「全岗位体验中心」提供 **12 个公网入口**：`门店接诊` 4 岗、`门店与连锁管理` 3 岗、`患者服务` 3 岗、`双人复核体验账号` 2 岗。

点击「一键直达工作台」可免手工输密，或选「到登录页填充账号」走普通登录。登录后，顶部「切换体验角色」会结束原会话并进入新岗位。公网体验使用虚构资料，且代码与运维双层禁止开放技术维护岗（`SYSADMIN`）。正式门诊由机构分配个人独立账号。

> **本机入口提示**：仓库根目录 `START_HERE.html` 仅供本机 Docker 启动后（`http://127.0.0.1:18000`）离线打开；在线评阅请直接使用上方公网体验入口与本页导览。

## 5 分钟推荐查验路线

完整分步剧本（含可复制条码与核对要点）见 [门诊全岗位体验指南](docs/TEACHER_WALKTHROUGH.md)。

| 岗位（分组） | 打开页面与查验要点 |
| --- | --- |
| 前台接待（门店接诊） | 打开当日排班的多诊室时间轴，核对同名患者的编号尾八位并勾选「隐藏已取消／已改期记录」观察卡片即时折叠；回工作台按 `Ctrl+K` / `⌘K`（或 `/`）试用快捷跳转。 |
| 接诊医师（门店接诊） | 打开新增在诊未确认草稿患者 **`课程初诊草稿患者`**（免写入直接在检查草稿键入 `#36` 体验实时联动 FDI 牙位图与临床短语抽屉），并查验已确认就诊样本（安全横幅直出同名与 `乳胶（演示目录）`、椅旁视图 `#36` 高亮及确认版病历本地黑白 A4 打印）。 |
| 审方／发药药师与临床护理（门店接诊） | 待审处方 #1 查看含绑定过敏原警示的 A4 处方核对单；已划价待发药处方 #2 输入样本药品批号 **`COURSE-LOT-001`**、护理无菌包输入 **`COURSE-SP-001`** 试用回车连续扫码定位。 |
| 诊所店长、连锁财务、总部运营与双人复核体验账号 | 「诊所店长」看待复核能力启停申请 #1（不可自审）→ 切「复核店长」独立审批；「连锁财务」首页直显店长发起的 `¥450.00` 非零日结与前台发起的待审线下收款／预收抵扣，而其亲自发起的月度成本 `¥1,200.00`（`COURSE-COST-DEMO1-001`）与基金回款 `¥500.00`（`COURSE-TXN-FUND-001`）受四眼原则不可自审 → 切「复核财务」直显独立复核入口；「总部运营」查阅门店汇总与归档办理汇总。 |
| 患者端（患者服务） | 查看首页下一次就诊卡、未读口腔检查报告（含 `#36[O]` 专业所见与复查建议）与「治疗方案」入口；进入费用与预收菜单查验**已结诊历史就诊**的费用卡、预收资金流水与 A4 结算单。 |
| 预约代办与医疗代理（患者服务） | 分别选定获授权就诊人并核对琥珀色代理横幅与权限隔离：**预约代办**（`课程儿童·星沙`）仅限授权星沙门店预约、彻底隐藏临床与费用；**医疗代理**（`门户体验患者1`）可查获授权治疗方案与医疗告知并隔离全部费用账单。 |

## 微信小程序（31 页原生端）查验

患者端提供完整的 **31 页原生微信小程序工程**（[`clients/wechat/`](clients/wechat/)），与网站共用同一后端领域服务、预约排班、检查报告与多就诊人权限隔离。已为评阅教师开通**微信真机体验版扫码**，同时保留实跑截图、自动化验证（`750` 项顶层静态／结构检查 + `22` 组行为套件 `638` 项用例，官方离线编译 31 WXML / 11 WXSS 全过）与一键导出导入包：

| 手机微信扫码体验版（12月25日前有效） | 首次打开与一键体验步骤 |
| :---: | :--- |
| <img src="docs/wechat-screenshots/experience-qr.png" width="200" alt="微信小程序体验版二维码（12月25日前有效）" /> | **1.** 手机微信扫描左侧体验版二维码进入（已为评阅教师开通访问权限；未授权微信扫码会提示无权限，体验码 **`2026-12-25`** 前有效）。<br>**2. 首次打开必点一步**：因演示域名 `lijiahao.duckdns.org` 未做中国大陆 ICP 备案，进入后请先点右上角 **`···` →「开发调试 / 打开调试」**（小程序会自动重启一次以跳过未备案域名校验）。<br>**3.** 重启后即可浏览 20 家门店与可约时段；点「登录 / 注册」→ 在「选择体验角色」下任点 **患者本人 / 预约代办 / 医疗代理** 自动填入账号密码，再点「登录原账号」即可一键体验全部 31 页流程。 |

| 访客主页与 20 家门店 | 患者端「我的就诊」 | 已发布检查报告 | 预约代办权限隔离 |
| :---: | :---: | :---: | :---: |
| <img src="docs/wechat-screenshots/01-discovery-directory.png" width="185" alt="小程序主页与20家门店目录" /> | <img src="docs/wechat-screenshots/04-visits-home.png" width="185" alt="小程序患者端我的就诊" /> | <img src="docs/wechat-screenshots/07-examination-report.png" width="185" alt="小程序已发布检查报告" /> | <img src="docs/wechat-screenshots/08-proxy-delegate-isolation.png" width="185" alt="小程序预约代办权限隔离" /> |

- **免安装查验**：查看全部 8 张微信开发者工具实跑截图与 31 页清单见 [微信小程序查验说明](clients/wechat/README.md)；跨端字号与实测数据见课程报告第 6.3 节；云端自动化验真见最新全绿记录 [ADC validation (`50341635259`)](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/50341635259) 与 [GitHub Actions](https://github.com/Zhang646967/adc-dental-clinic/actions)。
- **10 秒命令行复验**（仅需 Node.js）：clone 仓库后执行 `node scripts/verify_wechat.cjs`，即可本地复现全部 **`750` 项静态／结构校验 + `22` 组行为套件 `638` 项用例**（含页面处理器、权限拦截与传输合约）；若本机已安装微信开发者工具，传入 `ADC_WECHAT_COMPILER_DIR` 还可同步复现 31 页 WXML / 11 份 WXSS 官方离线编译。
- **微信开发者工具本地运行**：按 [本地运行与导入步骤](clients/wechat/README.md#3-本地运行与开发者工具导入) 启动本机演示后端并执行 `python3 scripts/prepare_wechat.py` 导出无凭据工程，即可用微信开发者工具导入体验全部 31 页。

## 课程项目报告与版本基线

- **最新修订终稿（`v1.2.0-final-polished`，应用提交 `832cabfa` / `832cabfaf48c6a808cc2b50663eceb30bfc7e2a4`）**：固定文件名交付于 [课程报告_张加良_8210241102.pdf](课程报告/课程报告_张加良_8210241102.pdf)（最新 GitHub Release `v1.2.0-final-polished` 同步附带 `ADC_Course_Report_8210241102.pdf` 资产直下，详见 [课程报告导览](课程报告/README.md)）。终稿共 **322 页**（前置 13 页 + 六章正文与独立参考文献 120 页 + 附录 A–E 189 页；`6,352,615` 字节；SHA-256 `b432bf47e49027db9f9a5d7afbc5ed7638bf3eafb959f375fabff67e6f882baf`），收录 **69 张原装 Astah 矢量 UML／ER 图**（含迁移归位的 `图 5-19`，16 张物理 ER 图逐列核对 PostgreSQL 17.8 的 90 条外键）、**18 张逐像素核验实景截图**（14 张公网 Web + 4 张 390 px 微信小程序，`图 6-1..图 6-18`）、**176 项系统用例规约**（`SU-01..SU-177`，跳号 `SU-20`）与共享校验 **SF-01**，以及 34 主目录链接（单页）、87 图目录链接、218 表目录链接与 220 项 PDF 书签。
- **历史冻结课程首稿（`v1.0.0-course-final`）**：首次定稿 320 页 PDF 资产（SHA-256 `9bdd1c43f45095613275114d0f95d03a004d7f253c8f9c32a579004675b737a4`，基于 `e309b8ef` 验收快照）永久留档于 [`v1.0.0-course-final`](https://github.com/Zhang646967/adc-dental-clinic/releases/tag/v1.0.0-course-final)；随后 [`v1.1.0-ux-polish`](https://github.com/Zhang646967/adc-dental-clinic/releases/tag/v1.1.0-ux-polish)（`99698cf9`）交付 8 项专业岗位 UX 优化与小程序实跑截图。全部迭代均保持 **112 份应用数据库迁移逐字节零改动**。完整版本演进与校验记录见 [版本与验收基线](RELEASE_CURRENT.md)。

<details><summary>部署、数据库结构与源码导航</summary>

- **安装与运维**：[Linux 机构安装与恢复](deployment/clinic/OPERATIONS.md) · [本机 Docker 快速启动](docs/MACOS.md#first-run) · [历史 C5 部署演练](docs/C5_UNIFIED_DEPLOYMENT.md) · [部署目录说明](deployment/README.md)
- **数据与文档**：[数据库结构（203 表 / 578 外键）](docs/database/README.md) · [字段目录](docs/database/FIELD_CATALOG.md) · [外键清单](docs/database/RELATIONSHIPS.md) · [项目文档索引](docs/README.md) · [版本与验收基线](RELEASE_CURRENT.md)
- **核心代码模块**：[预约与排班](scheduling/) · [病历与诊疗](clinical/) · [财务与对账](finance/) · [耗材与护理](supplies/) · [患者服务](portal/) · [微信小程序（31 页）](clients/wechat/README.md)
- **验证与发布记录**：[GitHub Actions 全部记录](https://github.com/Zhang646967/adc-dental-clinic/actions) · [历次 Release](https://github.com/Zhang646967/adc-dental-clinic/releases) · `v1.2.0-final-polished` 双 CI 全绿记录 [ADC validation (`50341635259`)](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/50341635259) · [ADC document integrity (`50341635167`)](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/50341635167)

</details>
