# 医联体目录逐条核查与整改系统

> 区域平台目录与本院目录逐条比对，输出每条对不上的机构 / 科室 / 人员标识「错在哪一层 · 依据哪一条款 · 报文第几行」，人工勾选后幂等提交，拿回执号。

本系统面向医院信息科**区域平台 / 医联体对接岗**的每周目录批量变更窗口：拉一次目录，跑完结构层 / 字典层 / 业务层校验，把两份目录之间的每处不一致变成一条**带官方条款依据、带原始报文行号**的整改条目；对接岗逐条勾选后提交到区域平台目录变更接口，当场拿到受理回执。

系统只处理**机构 / 科室 / 人员主数据**，不接患者可识别明细，不产出诊断或治疗建议，不自动签署任何单据。桌面端常驻本机托盘，SQLite 台账与目录快照只落本地，不对外监听端口。

## 适用场景 / 目标岗位

| 岗位 | 什么时候用 | 得到什么 |
|------|------------|----------|
| 医院信息科 · 区域平台对接岗 | 每周目录批量变更窗口，或新增科室 / 院区 / 人员入岗当周 | 《目录差异与整改单》：每条带判定层、官方条款号、原始报文行号；勾选提交后拿回执号 |
| 医务科 / 医保办（会签） | 对某条目录变更的院内影响有异议时 | 可导出的差异台账，逐条回指是第几步、哪一行报文、哪一条款 |
| 医共体成员单位信息员（提议） | 本单位目录自查时 | 只读视图下的差异自查单；**无提交权限**，只能标已忽略并附提议说明 |
| 区域平台（受理侧） | 受理目录变更申请 | 变更单受理回执（受理编号 / 回执号 / 状态）；驳回时回原文 |

## 能力要点

- **一份导出件就能出差异单**：机构目录导出件（xlsx 多表头 + 合并单元格）与科室人员导出件（GB18030 编码）直接丢进投递目录，程序读出条目、归一成同一套十字段内部结构，逐条比对，不用人工开两份 Excel 抄码。
- **每条差异都带依据**：判定结果写清「结构层 / 字典层 / 业务层」与官方条款出处（机构码结构、区划段一致性等），不需要再回头翻制度原文。
- **每条差异都能回指原文**：每条判定带着原始导出的行号，点开就知道是哪一行出的问题；编码读不懂的行也逐行点名，不静默丢数据。
- **判不出来的就说判不出来**：缺登记地行政区划这类情况走拒判，标「待人工判定」交人工，不把「查不到」当成「对不上」。
- **同名多码、同码多名一律拒绝自动配对**：列歧义清单交人工判定，不猜权威数据源。
- **提交前必须人工勾选**：只有被勾选、且不属于「待人工判定」的条目才进提交批次；未勾选项永远不出现在出站请求体里。
- **重复提交不产生第二张单**：同一条变更按幂等键去重，重投只查回执，不重复占平台资源。
- **桌面端一屏一个主角**：差异表占主区，排序 / 过滤 / 分页只读；右侧步骤轨迹按报文行反查「第几步 / 哪个工具」。

## 快速开始

### 依赖

- Python ≥ 3.10（开发与验证环境：3.10.x）
- 依赖：PySide6（桌面窗口）、httpx（外部接口）、pydantic（字段与契约）、openpyxl（xlsx 导出件读取）
- 无需数据库服务：台账与目录快照落本机 SQLite

### 安装

```bash
cd med-alliance-dir-check
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e .            # 装出 alliance-dir / alliance-dir-cli 两个入口
```

未安装包时也可直接用源码树跑：`PYTHONPATH=src python3 -m alliance_dir ...`

启动桌面窗口：

```bash
QT_QPA_PLATFORM=offscreen python3 -m alliance_dir.app   # 无显示器环境的离屏验证
python3 -m alliance_dir.app                             # 有显示器的日常工作入口
```

### 配置

所有凭据位只从环境变量读，代码内无硬编码密钥。

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `REGION_PLATFORM_BASE_URL` | 无 | 区域平台目录接口根地址（读目录 / 提变更都用它） |
| `REGION_PLATFORM_TOKEN` | 无 | 区域平台访问令牌，对应 `Authorization: Bearer` |
| `CODE_DICT_BASE_URL` | 无 | 官方编码字典服务根地址 |
| `CODE_DICT_TOKEN` | 无 | 编码字典服务令牌 |
| `HIS_DB_DSN` | 无 | HIS 只读视图连接串（只读账号 / 只读 SQL） |
| `MODEL_BASE_URL` | 无 | 模型端点根地址（OpenAI 兼容协议） |
| `MODEL_API_KEY` | 无 | 模型端点密钥 |
| `MODEL_NAME` | 无 | 模型名 |
| `MODEL_TIMEOUT` | 30 | 模型调用超时（秒） |

### 构建与验证

```bash
# 全量测试（含金标准、适配层、编排层、工作流、界面层）
QT_QPA_PLATFORM=offscreen python3 -m pytest tests/ -q

# 金标准三数闸门：precision ≥ 0.90 / recall ≥ 0.85 / 拒判率 ≤ 0.15
python3 scripts/run_gold_regression.py

# 生成院内目录导出件样例（可重跑，产物稳定）
python3 scripts/make_sample_export.py

# 跑一次核查并落整改单
python3 -m alliance_dir run-once --sample tests/samples --out out/verdicts.csv

# 环境自检（依赖 / 凭据位是否配置，只显示配置与否，不显示取值）
python3 -m alliance_dir doctor
```

### 主命令速查

```bash
python3 -m alliance_dir run-once --sample tests/samples   # 读目录导出件 → 校验 → 落整改单
python3 -m alliance_dir run-once --sample <单文件>        # 只跑一个导出件
python3 -m alliance_dir doctor                           # 环境与凭据位自检
python3 -m alliance_dir.app                              # 桌面窗口（托盘常驻）
python3 scripts/bench_catalog_diff.py                    # 2000 条对比 benchmark
python3 scripts/capture_screenshots.py                   # 金标准全绿后抓真实截图
```

## 命令 / API / 配置说明

### 关键配置项

见「快速开始 → 配置」的配置表；另有两项本地路径参数：

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `--sample` | `tests/samples` | 目录导出件或投递目录路径 |
| `--out` | `out/verdicts.csv` | 整改单落盘路径（CSV，UTF-8 BOM，Excel 直接打开不乱码） |

### CLI 子命令 / 接口端点

| 命令或路径 | 用途 | 关键参数 |
|------------|------|----------|
| `python3 -m alliance_dir run-once` | 一次目录核查：取数 → 校验 → 落整改单 | `--sample`、`--out` |
| `python3 -m alliance_dir doctor` | 环境自检：依赖、凭据位、样例数据 | 无 |
| `python3 -m alliance_dir.app` | 桌面主屏：差异表、步骤轨迹、托盘调度 | 无 |
| `GET {REGION_PLATFORM_BASE_URL}/open/v1/directory/organizations` | 读区域平台机构目录 | `Authorization: Bearer`、可选 `If-None-Match` |
| `GET {REGION_PLATFORM_BASE_URL}/open/v1/directory/departments` | 读区域平台科室目录 | 同上 |
| `GET {REGION_PLATFORM_BASE_URL}/open/v1/directory/practitioners` | 读区域平台人员目录 | 同上 |
| `POST {REGION_PLATFORM_BASE_URL}/open/v1/directory/changes` | 提交目录变更（勾选后） | `Idempotency-Key`、body 见下 |
| `GET {CODE_DICT_BASE_URL}/api/v1/dicts/medical-institution?since={version}` | 官方编码字典增量装载 | `Authorization: Bearer` |
| `POST {MODEL_BASE_URL}/v1/chat/completions` | 模型端点（OpenAI 兼容） | `response_format=json_schema` |

变更提交请求体字段（按平台侧目录变更规范落盘，语义固定、字段名可替换）：

```json
{
  "object_type": "org",
  "change_type": "update",
  "old_value": "330106",
  "new_value": "330103",
  "effective_date": "2026-11-22",
  "basis": "医保发〔2019〕55号附件 第一条第 2 部分"
}
```

### 错误与降级

四类失败分开报，绝不把一类失败伪装成另一类的结论。

| 场景 | 分类 | 表现 | 处理方式 |
|------|------|------|----------|
| 区域接口不可达 / 本院导出件读不出 | 取数失败 | 错态点名「区域目录」或「本院目录」这一层 | 检查网络、投递目录与凭据；其余已取到的层照常出判定 |
| 304 未修改 | 取数跳过 | 提示「目录未变」 | 跳过本轮重算，托盘进程继续常驻 |
| 字典服务不可用 | 字典失败 | 相关条目标「字典层未校验」 | 不把「查不到」当成「码非法」，字典恢复后重试本层 |
| 模型端点不可达 | 模型失败 | 三层校验照常产出差异，全部标「待人工判定」 | 归因留空、置信度低、不进自动提交批次 |
| 提交接口失败 | 提交失败 | 差异项留在「待确认」 | 退避重投 3 次（基数 2、带抖动）；401/403 不重试，直接报凭据无效 |
| 导出件编码探测失败 | 取数失败 | 该文件读不出任何条目 | 逐文件报错并点名，不影响其他文件 |
| 导出件表头认不出 | 取数失败 | 报「未识别到表头行」 | 跳过该文件并提示核对列名，不静默产出空结果 |
| 机构码长度 / 字符集不合规 | 结构层判定 | 给出「错在第几位 / 期望什么 / 实际是什么」三要素 | 核对源系统机构码后回写 |
| 缺登记地行政区划 | 不判通过也不判失败 | 标「待人工判定」 | 补齐 `area_code` 后重跑，不由程序猜测 |
| 同名多码 / 同码多名 | 歧义拒绝 | 单列歧义清单 | 人工判定权威数据源，不自动配对 |

### 对接现有系统

| 对端系统 | 方向 | 协议 | 凭据来源 | 状态 |
|---------|------|------|----------|------|
| 区域平台目录接口 | 读 | HTTP + JSON，`Authorization: Bearer`，ETag / 304 | `REGION_PLATFORM_TOKEN` | 客户端与协议已落盘，配置凭据后直连真实端点 |
| 区域平台目录变更接口 | 写 | HTTP + JSON + `Idempotency-Key` | `REGION_PLATFORM_TOKEN` | 勾选后提交，回执对账与驳回原文留存已接通 |
| 官方编码字典服务 | 读 | HTTP + JSON，增量 `since` | `CODE_DICT_TOKEN` | 字典装载器与不可用降级已接通 |
| HIS 主数据 | 读 | 只读视图 / 只读 SQL | `HIS_DB_DSN` | 只读视图形态与导出件形态归一为同一内部结构 |
| 模型端点 | 写 | HTTP + JSON（OpenAI 兼容） | `MODEL_BASE_URL` / `MODEL_API_KEY` | 单一网关 + `json_schema` 约束，不可达走确定性降级 |

> 替身只出现在测试数据层；产品代码默认直连真实端点，凭据缺失时报错而不是静默走本地假数据。

## 典型场景

### 场景 1：对接岗周频批量核查

1. 把区域平台导出的目录件与 HIS 导出的本院目录件放进投递目录，或配置区域平台接口凭据后直接拉取。
2. 桌面端点「拉今日目录」；左侧差异表按层级 / 依据 / 报文行排序，按对象类型与状态过滤，超过 200 行自动分页。
3. 选中一条差异，右侧步骤轨迹立即反查「第几步 / 哪个工具 / 报文第几行」。
4. 核对无误后逐条勾选，提交到区域平台变更接口，拿回执号。

```bash
python3 -m alliance_dir run-once --sample tests/samples --out out/verdicts.csv
column -s, -t < out/verdicts.csv | head -5
```

### 场景 2：成员单位只读自查

1. 只跑核查不提交，把整改单导出给成员单位信息员。
2. 信息员逐条核对，把确认无异议的条目标为「已忽略」并写提议说明；角色隔离保证成员单位没有提交权限。

```bash
python3 -m alliance_dir run-once --sample tests/samples --out out/成员单位自查单.csv
```

### 场景 3：医务科会签查阅差异台账

1. 在差异表里按「业务层」过滤，找到某条区划不一致的判定。
2. 看该行的条款依据与报文行号，右侧轨迹核对是第几步判出来的。
3. 导出 Markdown 台账留档；台账只增不改，状态变化写事件行，原行不覆盖。

```bash
python3 -m alliance_dir run-once --sample tests/samples --out out/verdicts.csv
grep "业务层" out/verdicts.csv
```

## 输出样例

### 整改单片段（`out/verdicts.csv`）

```csv
layer,basis,raw_line,object_type,code,suggested_action
结构层,医保发〔2019〕55号附件 第一条（机构码 12 位 = H + 6 位行政区划 + 5 位顺序码）,6,org,H3301060001X,机构码第 12 位应为数字 0-9，实际为「X」；请核对源系统机构码后回写
业务层,医保发〔2019〕55号附件 第一条第 2 部分（GB/T 2260 省 2 + 市 2 + 县 2）,7,org,H44030000021,省级不一致；请核对登记地行政区划代码与机构码，确认后在区域平台目录变更中提交
结构层,数据格式规范 spec.md §2「最小数据格式与字段要求」（产品自有约束，无外部条款依据）,8,org,,该机构行没有机构代码，请补齐后再重新提交本条目录
```

九列完整整改单另含 `名称`、`规则编号`、`置信度`、`状态`，导出保留全部原始列并追加核查结论。

### 一次运行的控制台输出

```text
目录核查 · 一次运行
  取数文件  2 个（医联体目录导出_20261122.xlsx、科室与人员目录导出_20261122.csv）
  读入条目  18 条
  判定结果  4 条（业务层 1 · 结构层 3）
  未判定    3 行（缺登记地行政区划，无法判 R5）
  读取问题  3 处
  整改单    out/verdicts.csv
首条判定  结构层 | 医保发〔2019〕55号附件 第一条 | 报文第 6 行 | H3301060001X
```

### benchmark 四个数字（2000 条目录逐行比对）

| 指标 | 数值 | 口径 |
|------|------|------|
| 人工基线耗时 | 24000 秒（6.67 小时） | **估算，不是实测**：12 秒/行 × 2000 行，口径见 `reports/bench-catalog-diff.json` |
| 本产品耗时 | 0.0192 秒 | 实测墙钟：固定种子 2000 条取数归一 + 三层校验 + 冲突判定 |
| 差异召回率 | 1.000 | 465 个标注异常全部判出，FN=0 |
| 误报数 | 0 | 1535 条正常码无一条被误报 |

```bash
PYTHONPATH=src python3 scripts/bench_catalog_diff.py
# 人工基线（估算） 24000 秒 / 6.67 小时
# 本产品耗时（实测） 0.0192 秒
# 差异召回率       1.000
# 误报数           0
```

金标准 60 例（30 正例 + 30 负例）另见 `reports/gold-matrix.json`：precision 1.000、recall 1.000、拒判率 0.100，60/60 判对。

## 概念 / 实测对照

### 视觉目标

桌面窗口形态（PySide6 `QMainWindow` + 系统托盘常驻）的完整视觉目标卡见 [`docs/concepts/visual-target.md`](docs/concepts/visual-target.md)：左侧差异表是唯一主角，顶部三个数字块次之，右侧步骤轨迹栏第三级；每条差异与它的「判定层 · 条款依据 · 报文行号」长在同一行里。配色、字号、间距、圆角、阴影与动效时长一律走 [`design-system/tokens.json`](design-system/tokens.json)（令牌真源），令牌名 → 语义 → 使用位置的对照见 [`docs/DESIGN.md`](docs/DESIGN.md)。

### 实测证据

下面四张是**真实运行**渲染出来的图（`scripts/capture_screenshots.py`，PySide6 离屏 `grab()` 抓取），不是设计稿；截图前金标准回归三数全绿。

![主屏满数据：差异表 + 顶部数字块 + 右侧步骤轨迹](docs/screenshots/main-full-1280.png)

![空态：表头保留，给「导出整改单留档」下一步动作](docs/screenshots/state-empty.png)

![错态：点名「取数失败：区域目录」，其余层照常出判定](docs/screenshots/state-error.png)

![加载态：骨架屏 + 顶部「正在取区域目录」进度文案](docs/screenshots/state-loading.png)

另附两档窄窗口实拍，验证表格与轨迹栏不塌：`docs/screenshots/main-full-1024.png`（1024 宽）、`docs/screenshots/main-full-768.png`（768 宽）。差异表里的四行来自 `tests/samples/` 的真实形态导出件，条款依据与报文行号可直接回指原文。

## 架构与数据流

```
┌──────────────────────┐   ┌──────────────────────┐
│ 区域平台目录接口      │   │ HIS 只读视图 / 目录件 │
│ (Bearer + ETag 304)   │   │ (投递目录 / 只读 SQL) │
└──────────┬───────────┘   └──────────┬───────────┘
           │                          │
           └────────────┬─────────────┘
                        ▼
        ┌───────────────────────────────┐
        │  取数适配层 → 归一为 CatalogEntry│
        │  (机构 / 科室 / 人员 + 报文行号) │
        └───────────────┬───────────────┘
                        ▼
        ┌───────────────────────────────┐
        │  三层校验 + 归因折叠 + 歧义拒绝  │
        │  结构层 → 字典层 → 业务层        │
        └───────────────┬───────────────┘
                        ▼
        ┌───────────────────────────────┐
        │  差异项（层 + 依据 + 报文行号）   │
        │  步骤账 → 轨迹栏 → 人工勾选      │
        └───────────────┬───────────────┘
                        ▼
        ┌───────────────────────────────┐
        │  幂等提交 → 回执对账 → 状态推进  │
        │  POST /open/v1/directory/changes│
        └───────────────────────────────┘
```

### 关键不变量

- **只有人工勾选的条目能出站**：未勾选项与「待人工判定」条目永不进入提交请求体。
- **幂等键固定**：变更按 `sha256(org_code|field|old|new|dir_version)` 去重，同键重复提交只产生一份变更单，重投只查回执。
- **读不懂就点名，不静默改数据**：编码、表头、脏行逐行记问题与行号；缺字段走拒判而不是判通过。
- **状态只由约定迁移推进**：差异项六态状态机拒绝非法迁移，不替人推进业务状态。
- **模型不可达不推进状态**：归因留空标「待人工判定」，不自动提交、不改台账状态。
- **台账只增不改**：状态变化写事件行，原行不覆盖；步骤账回放与首轮输出一致。
- **视图层只读**：排序 / 过滤 / 分页只投影数据，不在渲染时写业务状态。

## 安全与合规边界

- 只处理**机构 / 科室 / 人员主数据**，不接入患者可识别明细，界面上也不会出现患者字段。
- 只做**文书与主数据层面的核对**：给出结构、字典、业务三层的一致性判定与建议动作，不产出诊断或治疗建议。
- 不自动签署、不代替人工确认：任何回写都要对接岗逐条勾选，平台是否受理以平台回执为准。
- 凭据只从环境变量读，源码内无硬编码密钥；模型端点不可达时走确定性降级路径，不静默推进。
- SQLite 台账与目录快照只落本机，不对外监听端口；导出件原样保留，生僻字与四字节 GB18030 字符不改写。

## 验收与自检

| 验收项 | 命令 | 期望结果 |
|--------|------|----------|
| 全量测试 | `QT_QPA_PLATFORM=offscreen python3 -m pytest tests/ -q` | 全部通过（291 项），界面离屏可渲染 |
| 金标准三数 | `python3 scripts/run_gold_regression.py` | precision 1.000 / recall 1.000 / 拒判率 0.100，60/60 判对 |
| 2000 条规模 | `python3 -m pytest tests/adapters/test_conformance.py -q` | `reports/scale-2000.json` 落盘，2000 条 < 90 秒 |
| benchmark | `python3 scripts/bench_catalog_diff.py` | 召回率 ≥ 0.85、误报数 0、本产品 ≤ 90 秒 |
| 差异表查询 | `python3 -m pytest tests/ui/test_table_model.py -q` | 排序 / 过滤 / 分页 / 数值列对齐通过，台账哈希不变 |
| 步骤轨迹联动 | `python3 -m pytest tests/ui/test_trace_panel.py -q` | 选中差异行定位步骤与报文行，失败步可见 |
| 托盘调度 | `python3 -m pytest tests/ui/test_tray.py -q` | 304 跳过重算，失败隔离不退出常驻进程 |
| 三态与动效 | `python3 -m pytest tests/ui/test_states.py -q` | 三态文案非空、动效使用处 ≤ 3、QSS 无裸色值 |
| 竖切主路径 | `python3 -m alliance_dir run-once --sample tests/samples --out out/verdicts.csv` | 生成整改单，首行带官方条款与报文行号 |
| 环境自检 | `python3 -m alliance_dir doctor` | 打印依赖与凭据位配置情况，依赖齐备时退出码 0 |
| 界面体检 | `python3 cf_ui_ref.py --audit med-alliance-dir-check/` | 0 error / 0 warn，截图证据齐备 |
| 规划契约 | `python3 cf_showcase_contract.py --round . --write` | 0 error，46 项任务均有可复核 proof |
| 关注区块 | `grep -q '## 关注我们' README.md && grep -q 'qrcode.jpg' README.md` | 两条命令均返回 0 |

## 项目结构

```
med-alliance-dir-check/
├── README.md                       # 产品说明（用户向，面向医院用户与访客）
├── requirements.txt                # 运行依赖（PySide6 / httpx / pydantic / openpyxl）
├── pyproject.toml                  # 打包与入口声明（alliance-dir / alliance-dir-cli）
├── qrcode.jpg                      # README 关注区块配图
├── design-system/
│   ├── tokens.json                 # 设计令牌真源（唯一可改源）
│   └── tokens.css                  # 同名 token 表（Web 侧投影）
├── docs/
│   ├── concepts/visual-target.md   # 视觉目标卡（设计意图，不是实测）
│   ├── screenshots/                # 真实运行截图（实测证据）
│   │   ├── main-full-1280.png      # 满数据主屏，1280 宽
│   │   ├── main-full-1024.png      # 满数据主屏，1024 宽
│   │   ├── main-full-768.png       # 满数据主屏，768 宽
│   │   ├── state-empty.png         # 空态 + 下一步动作
│   │   ├── state-error.png         # 错态点名失败层
│   │   └── state-loading.png       # 加载态骨架屏 + 进度文案
│   └── DESIGN.md                   # 令牌名 → 语义 → 使用位置 + 控件覆盖清单
├── reports/
│   ├── gold-matrix.json            # 金标准混淆矩阵数字（判得对的证据）
│   ├── gold-matrix.md              # 60 例逐条对照表
│   ├── gold-mistakes.csv           # 误判清单（当前为空表头）
│   ├── scale-2000.json             # 2000 条规模验收报告
│   ├── public-dataset.json         # 公开目录数据集取数 / 断网降级报告
│   └── bench-catalog-diff.json     # 人工基线 vs 本产品 benchmark
├── scripts/
│   ├── make_sample_export.py       # 生成院内目录导出件样例（可重跑，产物稳定）
│   ├── gen_gold_cases.py           # 序列化 60 例人工标注到 tests/gold/
│   ├── run_gold_regression.py      # 金标准三数闸门一条命令
│   ├── gen_synth_directory.py      # 固定种子生成 2000 条压力集
│   ├── fetch_public_directory.py   # 公开 FHIR 目录取数，断网降级有报告
│   ├── bench_catalog_diff.py       # 2000 条 benchmark，落四数报告
│   ├── capture_screenshots.py      # 金标准全绿后抓真实运行截图
│   ├── render_skeleton_preview.py  # 骨架阶段离屏渲染（历史样张）
│   └── render_theme_preview.py     # 令牌层样张离屏渲染
├── src/alliance_dir/
│   ├── __init__.py                 # 包元信息
│   ├── __main__.py                 # python -m alliance_dir 入口
│   ├── cli.py                      # 运维通道：run-once / doctor
│   ├── config.py                   # 环境变量凭据位与端点统一装载
│   ├── catalog/
│   │   ├── entities.py             # CatalogEntry 十字段内部结构
│   │   ├── codes.py                # 机构 / 人员 / 科室码位段切分与错误定位
│   │   ├── loader.py               # xlsx / csv 读取（多表头、合并单元格、编码探测）
│   │   └── diff.py                 # 同名多码 / 同码多名歧义拒绝
│   ├── adapters/
│   │   ├── base.py                 # 适配协议、统一错误码、快照与缺列预检
│   │   ├── db_view.py              # HIS 只读视图形态归一
│   │   ├── file_drop.py            # xlsx / csv / GB18030 投递目录形态归一
│   │   └── region_api.py           # 区域平台读接口：Bearer、ETag、退避
│   ├── validation/
│   │   ├── rules.py                # R1–R9 / F1 规则表与依据条款单一事实源
│   │   ├── structure.py            # 结构层：码位形态与必填字段
│   │   ├── dictionary.py           # 字典层：外置字典、since 增量、不可用降级
│   │   ├── business.py             # 业务层：区划、顺序码、引用、停用
│   │   ├── area.py                 # 行政区划省 / 市 / 县切分与比对
│   │   ├── version.py              # 版本差 vs 值不一致
│   │   ├── attribution.py          # 归因折叠与「判不了」清单
│   │   ├── engine.py               # 三层校验统一入口
│   │   ├── confusion.py            # 混淆矩阵 harness
│   │   └── verdicts.py             # 判定结果与整改单 CSV 落盘
│   ├── gateway/model_gateway.py    # OpenAI 兼容单一模型网关 + 审计元数据
│   ├── agent/
│   │   ├── contracts.py            # @tool 从签名生成 JSON Schema
│   │   ├── memory.py               # 步骤账、回放、按报文行反查
│   │   ├── tools.py                # 8 件受控工具白名单
│   │   └── runner.py               # 多步编排、护栏、降级、终答收束
│   ├── workflow/
│   │   ├── state.py                # 差异项六态状态机
│   │   ├── ledger.py               # 本机 SQLite 台账（四表、只增不改、迁移）
│   │   ├── submit.py               # 人工勾选批次与幂等键
│   │   ├── change_client.py        # 变更写 POST 客户端、退避重投
│   │   ├── receipt.py              # 回执对账与驳回原文留存
│   │   └── roles.py                # 角色硬隔离（总院可提交 / 成员单位只读）
│   ├── audit/export.py             # 九列整改单与 Markdown 台账只读导出
│   └── ui/
│       ├── theme.py                # 令牌装载与 QSS 注入
│       ├── theme.qss               # Qt 主题模板（占位符形式，无裸色值）
│       ├── palette.py              # 语义色名 → 令牌名绑定
│       ├── icons.py                # 内嵌 SVG 图标（不用 emoji / PNG）
│       ├── table_model.py          # 七列差异表只读模型 + 数值列对齐
│       ├── table_query.py          # 排序 / 过滤 / 分页查询层（只读）
│       ├── ledger_view.py          # 台账只读投影（差异行 / 步骤 / 数字块）
│       ├── delegate.py             # 层徽标 / 对象类型图标 / 报文行链接代理
│       ├── states.py               # 三态文案、四类错误、动效降级开关
│       ├── trace_panel.py          # 步骤轨迹栏与差异项反查联动
│       ├── tray.py                 # 托盘菜单与日 / 周调度（304 跳过重算）
│       ├── main_window.py          # 主屏装配与状态切换
│       └── app.py                  # 桌面入口
└── tests/
    ├── gold/                       # 60 例人工标注夹具（30 正 + 30 负）
    ├── samples/                    # 真实形态目录导出件样例（xlsx + GB18030 csv）
    ├── stress/                     # 2000 条固定种子压力集（与 gold 物理分开）
    ├── adapters/                   # 三形态一致性与规模验收测试
    ├── validation/                 # 三层规则边界与金标准闸门测试
    ├── gateway/                    # 模型网关协议测试
    ├── agent/                      # 工具契约、编排、降级、回放测试
    ├── workflow/                   # 状态机、台账、提交、回执、角色测试
    ├── audit/                      # 导出测试
    ├── ui/                         # 令牌、骨架、查询、轨迹、托盘、三态测试
    └── test_vertical_slice.py      # 竖切主路径测试
```

## License

MIT

---

## 关注我们

欢迎扫码关注公众号，获取项目更新与交流加群：

![关注我们](qrcode.jpg)