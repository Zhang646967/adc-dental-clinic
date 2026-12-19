# ADC 口腔患者小程序（查验与运行说明）

这是原生微信小程序项目，包含 31 个页面，与网站共用账号体系、患者授权、资源排班、诊疗记录和预约数据。患者从「主页 / 预约 / 就诊 / 我的」四个底部标签进入全部患者侧业务；门诊员工使用独立的网站工作台。

> **说明**：已为评阅教师开通**微信真机体验版扫码**（仅限授权成员访问，体验码 `2026-12-25` 前有效；详见下方扫码步骤），同时完整保留**微信开发者工具实跑截图 + CI 云端自动化验证（750 项静态/结构/传输检查 + 22 组行为套件 638 项用例）+ 本机微信开发者工具官方 `wcc`/`wcsc` 离线编译 + 本地开发者工具一键导出包**。同源患者与代理业务亦可在[公网体验入口](https://lijiahao.duckdns.org/experience/)免安装核验。

## 手机微信真机扫码体验（已为评阅教师开通权限）

| 手机微信扫码体验版（12月25日前有效） | 首次打开与一键体验步骤 |
| :---: | :--- |
| <img src="../../docs/wechat-screenshots/experience-qr.png" width="200" alt="微信小程序体验版二维码（12月25日前有效）" /> | **1.** 手机微信扫描左侧体验版二维码进入（已为评阅教师开通访问权限；未授权微信扫码会提示无权限，体验码 **`2026-12-25`** 前有效）。<br>**2. 首次打开必点一步**：因演示域名 `lijiahao.duckdns.org` 未做中国大陆 ICP 备案，进入后请先点右上角 **`···` →「开发调试 / 打开调试」**（小程序会自动重启一次以跳过未备案域名校验）。<br>**3.** 重启后即可浏览 20 家门店与可约时段；点「登录 / 注册」→ 在「选择体验角色」下任点 **患者本人 / 预约代办 / 医疗代理** 自动填入账号密码，再点「登录原账号」即可一键体验全部 31 页流程。 |

## 实跑界面截图（微信开发者工具 390 px · 基础库 3.18.2）

以下 8 张截图基于 `832cabfa`（`v1.2.0-final-polished`）在公网 12 岗位实机（PostgreSQL 17.8 合成演示库，8 城 20 家虚构门店、60 名虚构医师）中通过官方微信开发者工具实跑截取，全部数据为虚构演示资料：

| 1. 访客主页与 20 家门店目录 | 2. 接诊医师名录与选医筛选 | 3. 预约选时段（按日期／按医师） | 4. 患者端「我的就诊」 |
| :---: | :---: | :---: | :---: |
| <img src="../../docs/wechat-screenshots/01-discovery-directory.png" width="185" alt="访客主页与20家门店目录" /> | <img src="../../docs/wechat-screenshots/02-dentists-directory.png" width="185" alt="接诊医师名录与选医筛选" /> | <img src="../../docs/wechat-screenshots/03-booking-slots.png" width="185" alt="预约选时段" /> | <img src="../../docs/wechat-screenshots/04-visits-home.png" width="185" alt="患者端我的就诊" /> |

| 5. 预约与到诊详情 | 6. 检查报告与复诊提醒 | 7. 已发布检查报告详情 | 8. 预约代办权限隔离 |
| :---: | :---: | :---: | :---: |
| <img src="../../docs/wechat-screenshots/05-visit-detail.png" width="185" alt="预约与到诊详情" /> | <img src="../../docs/wechat-screenshots/06-report-notices.png" width="185" alt="检查报告与复诊提醒" /> | <img src="../../docs/wechat-screenshots/07-examination-report.png" width="185" alt="已发布检查报告详情" /> | <img src="../../docs/wechat-screenshots/08-proxy-delegate-isolation.png" width="185" alt="预约代办权限隔离" /> |

对照图 4 与图 8 可见：切换为「预约代办」后，全部 16 个代办可访问页面（含 `services`、`service`、`help` 及就诊/预约链路）顶部统一显示琥珀色受托就诊人横幅（`预约代办 · 仅限授权门店预约`），匿名访客不会看到就诊人切换栏，并自动隐藏患者本人的检查报告、治疗方案与账单预存入口（服务端接口亦返回 403 拒绝）。全量 31/31 个页面均已配置独立中文导航栏标题（`navigationBarTitleText`）。

## 31 个原生页面功能结构

页面注册清单见 [`miniprogram/app.json`](miniprogram/app.json)，按四个底部标签及业务链路组织：

| 入口分区 | 代表页面 | 核心能力 |
| --- | --- | --- |
| **主页（门店与医师发现）** | `discovery`、`clinic`、`dentists`、`dentist` | 定位找附近门店（支持拒绝定位降级手选城市）、门店详情、60 名医师筛选、本人下一次就诊主卡 |
| **预约（选服务与时段）** | `services`、`service`、`booking`、`confirm`、`waitlist`、`waitjoin`、`offer` | 选服务/门店/医师查号、普通预约与改期前后对照确认、候补登记与限时邀约明确接受 |
| **就诊（诊疗、报告与费用）** | `home`、`visit`、`report-notices`、`examination`、`plans`、`plan`、`consent`、`billing`、`invoice`、`funds`、`history`、`referrals`、`record-copies`、`help` | 到诊安排与就诊记录、检查报告发布/更正/撤回提醒及版本回查、治疗方案进度与医疗告知决定、账单与收退款明细、从「就诊 → 其他就诊服务 → 我的预收与资金流水」核对预收抵扣与退款（[资金口径与授权](../../docs/C6_PATIENT_ADVANCES.md)）、健康自述、跨店转诊与病历副本申请 |
| **我的（账号与代理授权）** | `account`、`login`、`web-login`、`enrollment`、`patients`、`medical-authorizations` | 账号登录/MFA/扫码确认、本人建档关联申请、多就诊人切换、预约代办与医疗代理分级隔离 |

## 三种查验方式

### 1. 免安装核验（直接看仓库与云端 CI）

- **实跑界面与测试报告**：查看上方 8 张仓库归档实跑截图（`docs/wechat-screenshots/`），以及 [课程项目报告](../../课程报告/课程报告_张加良_8210241102.pdf) 第 6.3 节（含 375/390/430 屏宽四档字号实测表与跨端一致性核验数据；完整高清实跑截图以仓库归档为准）。
- **云端 CI 自动化验真**：查看 GitHub Actions 最新全绿记录 [ADC validation (`50341635259`)](https://github.com/Zhang646967/adc-dental-clinic/actions/runs/50341635259) 中 `Verify native mini-program source and transport` 步骤（CI 云端执行 `node scripts/verify_wechat.cjs`，自动覆盖 **750 项静态/结构/传输检查 + 22 组行为套件 638 项用例**；因云端 runner 未预装微信开发者工具，CI 默认不运行官方离线编译，输出 `compiler.status="not_run"`）。

### 2. 10 秒命令行复验（仅需 Node.js；本机可选官方离线编译）

在仓库根目录执行以下命令，无需安装微信开发者工具或数据库即可验证 31 页源码结构、31 页独立导航标题、全量 11 个 WXSS 样式表、WXML 全量 `bind*` 事件绑定与静态样式类、搜索框 `class="input"`、16 页受托横幅一致性和访客防护、会话/Cookie/就诊人切换防串台、代理越权拒绝、基础库 3.x 字号缩放兼容及页面处理器合约（共 **750 项静态/结构检查 + 22 组行为套件 638 项用例**）：

```sh
node scripts/verify_wechat.cjs
```

如本机已安装微信开发者工具（macOS 默认内置 `wcc`/`wcsc`），可传入 `ADC_WECHAT_COMPILER_DIR` 同步执行**微信官方离线语法编译**（已实测 `wxml_pages=31, wxss_files=11` 全部通过）：

```sh
ADC_WECHAT_COMPILER_DIR="/Applications/wechatwebdevtools.app/Contents/Resources/app.asar.unpacked/node_modules/wcc-exec" node scripts/verify_wechat.cjs
```

### 3. 本地运行与开发者工具导入

如需在**微信开发者工具**模拟器中交互体验全部 31 个页面：

1. **启动本机合成演示后端**（以 macOS Docker 为例，监听 `http://127.0.0.1:18000`，详见 [本机安装指南](../../docs/MACOS.md#first-run)）：

```sh
./RC_MACOS.sh prepare
./RC_MACOS.sh new-demo --synthetic-empty-only
./RC_MACOS.sh start
```

2. **导出独立、无凭据的可导入小程序目录**：

```sh
python3 scripts/prepare_wechat.py --output /tmp/ADC微信小程序 --api-base http://127.0.0.1:18000
```

3. **导入微信开发者工具并登录**：
   - 用微信开发者工具导入 `/tmp/ADC微信小程序`（包含 `project.config.json`）。
   - 未登录工具时默认使用游客 AppID `touristappid` 且已关闭域名校验；若工具已登录微信账号，可在导入弹窗点选「测试号」并在详情中勾选「不校验合法域名」。
   - 从登录页展开「原账号登录」，使用本机 `.rc/private/demo-credentials.txt` 中生成的合成患者账号密码登录即可体验全部页面。

## 微信登录、短信与正式发布边界

微信一键登录与真实短信均按后端实际配置按需启用，未配置凭据时不展示虚假入口。获得正式企业小程序 AppID 及经备案的 HTTPS 根域名后，可生成开启域名校验的体验版工程目录：

```sh
python3 scripts/prepare_wechat.py --mode experience --appid wx0123456789abcdef --api-base https://YOUR-APPROVED-HOST --output /tmp/adc-mini-experience
```

该命令仅生成不含密钥的工程配置，不自动上传微信、不配置平台白名单，也不等同于真机已上架验收。小程序不会创建临床治疗事实、自动扣款或绕过前台身份核验。[返回仓库首页](../../README.md) · [选诊设计说明](../../docs/P1_TRIAL_GUIDE.md)
