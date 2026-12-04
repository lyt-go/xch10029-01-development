# 地质灾害隐患点管理系统

地质工程师、监测员和应急指挥员共同管理地质灾害隐患点巡查监测，记录变形数据和触发因素，核验预警等级后启动应急响应方案。

界面使用 Vue 3 + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 隐患点登记 | `hazard_point` | 隐患点 | 隐患点编号、灾害类型、地理位置 |
| 监测设备 | `monitor_device` | 仪器档案 | 设备编号、设备类型、安装位置 |
| 位移监测 | `displacement_data` | 位移数据 | 关联设备、水平位移、垂直位移 |
| 降雨记录 | `rainfall_record` | 降雨数据 | 监测站点、小时雨量、日累计雨量 |
| 巡查路线 | `patrol_route` | 巡查方案 | 路线名称、途经隐患点、巡查周期 |
| 现场检查 | `site_inspect` | 检查记录 | 检查隐患点、检查项目、检查结果 |
| 应急方案 | `emergency_plan` | 应急预案 | 方案名称、适用灾种、响应级别 |
| 疏散演练 | `evacuation_drill` | 演练记录 | 演练方案、演练区域、参与人数 |
| 预警发布 | `early_warning` | 预警信息 | 预警编号、隐患点、预警等级 |
| 避让搬迁 | `relocate_record` | 搬迁档案 | 隐患点、受威胁户数、受威胁人数 |
| 地质调查 | `geology_survey` | 调查报告 | 调查区域、地层岩性、构造特征 |
| 专家评审 | `expert_review` | 评审意见 | 评审项目、评审专家、评审意见 |
| 工程治理 | `engineering_treat` | 治理工程 | 关联隐患点、工程类型、承建单位 |
| 资金拨付 | `fund_allocate` | 资金台账 | 项目名称、资金来源、申请金额 |
| 无人机巡查 | `drone_survey` | 航拍任务 | 任务区域、飞行路线、拍摄分辨率 |
| 卫星InSAR | `satellite_insar` | 形变分析 | 分析区域、数据源、形变速率 |
| 科普宣传 | `public_education` | 宣传活动 | 活动主题、宣传形式、受众群体 |
| 值班安排 | `duty_schedule` | 值班记录 | 值班人员、值班时段、值班区域 |

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。

## 预警依据视图（EW-782 演练场景）

风险仪表板的活跃预警表新增「预警依据」入口，点击进入
`/risk/warning/EW-782/evidence`（侧边栏「预警依据 · EW-782」可直达）。
该视图围绕警次 **EW-782（隐患点 HP-73108）** 核对应急依据材料，并把结果分为四类：

- **本次可以采用的覆盖**：本警次隐患点范围内、资格「已核定」的便道分段（EV-83 的 EV83-01/EV83-02）；
- **待核区域**：EV-84 补报的未经核定分段（EV84-01/EV84-02），不得作为启动依据，核验席可在视图内「核验通过」；
- **已撤回核定的路段**：核验席对 EV83-01 执行「撤回资格」后进入该栏，保留撤回原因、时间与审计事件；
- **邻点同名排除**：邻点 HP-73109 的 EV85-01 与本次便道同名「红岩沟临时便道」，但按「预警编号 + 隐患点编号」定界，永远不能充当 EW-782 的证据。

视图还展示：

- **应急依据领用记录**：指挥员甲从预警详情页领出 EV-83 两段证据的 `LY-EW782-01`（关联 EP-614，初始「未兑现」），领用快照永久保留当时选定的两段范围；
- **已采用证据与范围（随方案冻结）**：上一班 `EP-613`（2026-12-03 夜班）启动时冻结了 EV83-01+EV83-02 两段覆盖；本班甲的 `EP-614` 与乙用仍有效段 EV83-02 提交的 `EP-615` 竞争本班唯一启动名额；先启动者保存实际采用材料快照，另一份在办申请在「应急方案」工作台弹窗中可回查资格核对与办理原因；
- **核验与领用审计流**：所有撤回、核验、领用、申请、启动、拦截事件全程留痕；稍后再核通过的材料不会替换已启动方案的快照。

应急方案工作台（`/emergency_plan`）顶部新增「应急方案启动办理 · 依据核对」面板：
提交在办申请（自动生成领用记录）、启动办理（核对领用单与分段当前资格，
显式勾选严格核对；不勾选时按快照自动 reconcile 合格段）、班次唯一闸门
（`2026-12-04 白班` 仅允许一份方案启动，并发由 SQLite `BEGIN IMMEDIATE` 写锁串行化）、
以及申请回查弹窗（分段核对、历次启动记录、拒绝原因）。

### 场景接口（前缀 `/api/evidence-basis`）

| 方法与路径 | 作用 |
| --- | --- |
| `GET /warnings/{warning_no}/basis` | 依据视图聚合：四类分段、材料、领用、审计、启动冻结记录、班次赢家 |
| `GET /warnings` | 有依据材料的警次及四类计数 |
| `POST /requisitions` | 从预警详情页生成应急依据领用记录 |
| `POST /segments/{segment_ref}/verify` | 核验席 `撤回资格` / `核验通过`（分段编号或 id） |
| `POST /applications` | 指挥员提交方案申请（同时生成领用记录，自动分配 EP 编号） |
| `GET /applications` / `GET /applications/{plan_ref}` | 在办申请列表 / 单份回查（含分段核对与历次办理） |
| `POST /plans/{plan_ref}/launch` | 工作台启动办理：资格核对 + 本班唯一方案闸门 + 冻结快照 |
| `GET /shift/current` | 当前班次与本班唯一已启动方案 |
| `POST /reset` | 全部数据恢复种子初始状态，供场景重播 |

### 端到端核对脚本

`backend/scripts/verify_scenario.py` 是纯标准库黑盒脚本，会自动重置场景并按任务编排
跑两条竞速顺序（甲先启动 / 乙先启动），校验四类划分、越界排除、撤回与待核闸门、
班次唯一、原因回查、快照不可变以及通用路由：

```bash
cd backend
.venv/bin/python scripts/verify_scenario.py http://127.0.0.1:8000
# 期望输出：核对结果：68 通过，0 失败 / 全部场景规则核对通过 ✅
```

浏览器侧的界面编排（真实点击、弹窗、截图）在开发期用 Playwright 跑过等价的
36 项断言；前端可用 `npm run build`（含 `vue-tsc` 类型检查）验证。
