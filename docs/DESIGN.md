# 设计系统说明 · 医联体目录逐条核查与整改系统

> **令牌先行**：颜色、字号、间距、圆角、阴影、动效时长一律以令牌定义。代码里出现裸色值、裸字号即不合格。
> **真源**：[`design-system/tokens.json`](../design-system/tokens.json)（唯一可改源）
> **派生**：[`design-system/tokens.css`](../design-system/tokens.css)（同名 token 表，Web 侧写法） + [`src/alliance_dir/ui/theme.qss`](../src/alliance_dir/ui/theme.qss)（Qt 模板）
> **硬约束**：`uis/UI_BASELINE.md`（冲突时以基线为准）

## 1. 为什么是「令牌 → 模板 → 注入」三段

QSS 不支持 CSS 变量，所以 Qt 端没法直接写 `var(--color-primary)`。本项目采用：

```
design-system/tokens.json          ← 真源，人工维护
        │
        ├── theme.qss（模板，双花括号包住令牌名）  ──┐
        │                                            ├── theme.py: build_qss() → 最终 QSS
        └── tokens.css（同名 token 表，给 Web 侧留口）─┘
```

`build_qss()` 遇到模板里引用了令牌表以外的键会直接抛 `TokenError` —— 宁可构建失败，也不让界面悄悄退回 Qt 默认样式（那正是「像半成品」的主要来源）。

## 2. 令牌名 → 语义 → 使用位置

### 2.1 中性层

| 令牌 | 取值 | 语义 | 用在哪 |
|---|---|---|---|
| `color.bg-page` | `#F7F8F8` | 页面底色，比纯白柔和 | `QMainWindow`、主窗口底 |
| `color.bg-surface` | `#FFFFFF` | 卡片 / 面板底 | `QFrame[surface="card"]`、表格底、输入框底 |
| `color.bg-sunken` | `#EFF2F3` | 下沉区域 | 表头 `QHeaderView::section`、进度槽、状态条 |
| `color.bg-hover` | `#F1F4F5` | 悬停 | 按钮悬停、表格行悬停 |
| `color.bg-selected` | `#E7F0F2` | 选中 | 选中标签页、排序表头 |
| `color.bg-disabled` | `#F5F6F6` | 禁用 | 禁用按钮 / 输入框 |
| `color.border` | `#E3E7EA` | 常规分隔线 1px | 卡片描边、菜单项分隔 |
| `color.border-strong` | `#CBD3D9` | 强分隔 | 输入框边框、表头下边线 |
| `color.border-input` | `#D3DAE0` | 可输入控件边框 | `QLineEdit` / `QComboBox` / `QTextEdit` |
| `color.text-primary` | `#1A1F24` | 正文主色（不用纯黑） | 正文、表格文字、标题 |
| `color.text-secondary` | `#5B6670` | 辅助信息 | 表头文字、说明、时间、来源、状态条 |
| `color.text-placeholder` | `#98A2AC` | 占位符 | 输入框 placeholder、待人工判定灰字 |
| `color.text-disabled` | `#B4BCC4` | 禁用文字 | 禁用控件文字 |
| `color.text-inverse` | `#FFFFFF` | 深底文字 | tooltip 底色上的字 |

### 2.2 主色（唯一）

| 令牌 | 取值 | 语义 | 用在哪 |
|---|---|---|---|
| `color.primary` | `#114E5B` | 机构识别色（深青） | 主按钮底、概览数字、已回执状态 |
| `color.primary-hover` | `#0E424D` | 悬停 | 主按钮 `:hover` |
| `color.primary-active` | `#0A333B` | 按下 | 主按钮 `:pressed` |
| `color.primary-subtle` | `#E7F0F2` | 浅底 | 选中行、选中标签页、下拉选中项 |
| `color.on-primary` | `#FFFFFF` | 主色底上的文字 | 主按钮文字 |
| `color.ring` | `#114E5B` | 焦点环（浅底上） | 各控件 `:focus` 描边 |
| `color.ring-on-primary` | `#FFFFFF` | 主色按钮上的焦点环 | 主按钮 `:focus` 描边 |

主色只用于**主按钮、选中态、关键数据**，不给主色配大面积背景。

### 2.3 语义四色（状态专用，不作装饰）

| 令牌 | 取值 | 语义 | 用在哪 |
|---|---|---|---|
| `color.success` | `#067647` | 通过 / 已闭环 | 已闭环状态标签、成功提示 |
| `color.success-subtle` / `-border` | `#ECFDF3` / `#ABEFC6` | 成功浅底与描边 | `QFrame[state="success"]` |
| `color.warning` | `#B54708` | 待确认 / 临界 | 待确认状态、字典层徽标 |
| `color.warning-subtle` / `-border` | `#FFFAEB` / `#FEDF89` | 警告浅底与描边 | `QFrame[state="warning"]` |
| `color.danger` | `#B42318` | 违规 / 失败 / 必须处理 | 驳回状态、结构层徽标、错误输入框 |
| `color.danger-subtle` / `-border` | `#FEF3F2` / `#FECDCA` | 危险浅底与描边 | `QFrame[state="error"]` |
| `color.info` | `#175CD3` | 提示 / 说明 | 已提交状态、业务层徽标 |
| `color.info-subtle` / `-border` | `#EFF8FF` / `#B2DDFF` | 信息浅底与描边 | `QFrame[state="info"]` |

**色觉可达**：语义色一律**不单独承载含义**。判定层徽标同时写层名（结构层 / 字典层 / 业务层 / 版本层），状态标签同时写状态文字，红绿之外还有文字与位置两重线索（WCAG 1.4.1）。

### 2.4 判定层徽标（产品语义）

| 令牌组 | 底 / 字 / 描边 | 对应层 | 含义 |
|---|---|---|---|
| `color.layer-structure-*` | `#FEF3F2` / `#B42318` / `#FECDCA` | 结构层 | 码位 / 字符集 / 区划段不合法 |
| `color.layer-dictionary-*` | `#FFFAEB` / `#B54708` / `#FEDF89` | 字典层 | 官方编码字典里查不到该码 |
| `color.layer-business-*` | `#EFF8FF` / `#175CD3` / `#B2DDFF` | 业务层 | 区划一致 / 顺序码唯一 / 引用完整性 |
| `color.layer-version-*` | `#F1F3F5` / `#5B6670` / `#D7DDE2` | 版本层 | 版本差，一律标「待人工判定」 |

### 2.5 差异项状态（6 态状态机）

| 令牌 | 取值 | 状态 | 说明 |
|---|---|---|---|
| `color.state-pending` | `#B54708` | 待确认 | 等人工勾选 |
| `color.state-submitted` | `#175CD3` | 已提交 | 已出站，平台未回执 |
| `color.state-receipted` | `#114E5B` | 已回执 | 拿到回执号 |
| `color.state-closed` | `#067647` | 已闭环 | 人工确认完成 |
| `color.state-rejected` | `#B42318` | 驳回待重提 | 回执原文留存 |
| `color.state-ignored` | `#5B6670` | 已忽略 | 须带原因 |
| `color.state-pending-muted` | `#98A2AC` | 待人工判定 | 平台版本语义未公开，不自动提交 |

### 2.6 字体

| 令牌 | 取值 | 用途 |
|---|---|---|
| `font.qt-sans` | `"PingFang SC", "HarmonyOS Sans SC", "Source Han Sans SC", "Microsoft YaHei", "Noto Sans CJK SC"` | Qt 端字体族（已剔除 CSS 通用族） |
| `font.sans` | `-apple-system, …, sans-serif` | CSS 字体栈（`tokens.css` 用） |
| `font.mono` | `ui-monospace, "SF Mono", Menlo, Consolas, monospace` | 编码 / 行号等宽 |
| `font.text-2xs` | `11px` | 辅助标记、单位 |
| `font.text-xs` | `12px` | 表头、辅助说明、徽标 |
| `font.text-sm` | `13px` | 表格正文、紧凑列表 |
| `font.text-base` | `14px` | 正文、表单、按钮 |
| `font.text-lg` | `16px` | 区块标题 |
| `font.text-xl` | `20px` | 页面内小节标题 |
| `font.text-2xl` | `26px` | 页面主标题 |
| `font.text-3xl` | `32px` | 顶部概览数字 |
| `font.weight-regular / medium / semibold` | `400 / 500 / 600` | 700 以上在中文里会糊 |
| `font.numeric` | `tabular-nums` | 数值列等宽；Qt 端由 `theme.tabular_font()` 落成 `QFont.StyleHint.TabularNumbers` |

字号阶梯基数是 14 而不是 16 —— 核查类界面密度高于内容站。正文不小于 12px（表头允许 12）。

**CSS 侧命名**：JSON 的 `分组.名称` 在 `tokens.css` 里投影为 `--分组-名称`（例如 `font.text-base` → `--font-text-base`、`motion.dur-1` → `--motion-dur-1`）。字号在 CSS 侧写 `rem`（其余保持 JSON 原值），两条差异都是刻意的，其余一一对应。`tests/ui/test_theme_tokens.py` 会校验这层镜像关系。

### 2.7 间距 / 圆角 / 阴影 / 动效 / 布局

| 组 | 令牌 | 值 | 用途 |
|---|---|---|---|
| 间距 | `space.1` … `space.10` | `4 / 8 / 12 / 16 / 20 / 24 / 32 / 40px` | 4 为基数、8 为主格 |
| 圆角 | `radius.sm/md/lg/pill` | `4 / 6 / 8 / 999px` | 徽标 4、按钮输入框 6、卡片 8、状态胶囊全圆 |
| 阴影 | `shadow.card/overlay/modal` | 三级 | 靠 hairline 分层，重阴影只给浮层与模态 |
| 动效 | `motion.dur-1…4` | `120 / 180 / 240 / 320ms` | 按钮勾选 / 悬停展开 / 面板 / 视图过渡 |
| 动效 | `motion.ease-enter/exit/move` | `cubic-bezier(.2,.8,.2,1)` 等 | 入场 / 出场 / 位移 |
| 动效 | `motion.press-shift` | `1px` | 按钮按下位移 |
| 布局 | `layout.sidebar` | `240px` | 左侧栏固定宽 |
| 布局 | `layout.table-row / -compact / -clickable` | `36 / 32 / 44px` | 表格行高 |
| 布局 | `layout.table-header` | `40px` | 表头高 |
| 布局 | `layout.control-height / -lg` | `32 / 36px` | 控件高度 |
| 布局 | `layout.focus-ring-width` | `2px` | 焦点环宽度 |

**降级**：`tokens.css` 里有 `@media (prefers-reduced-motion: reduce)` 块把四档时长归零；Qt 端由 `theme.duration_ms()` 取同一份令牌，界面层提供「动效降级」开关。

## 3. 控件覆盖清单（`theme.qss`）

覆盖 24 类控件 / 子控件，全部走令牌：

| # | 控件 | 覆盖的状态 | 备注 |
|---|---|---|---|
| 1 | `QWidget` | 默认 | 底色、正文色、字体族、字号 |
| 2 | `QMainWindow` | 默认 | 页面底 |
| 3 | `QDialog` | 默认 | 模态底色 |
| 4 | `QFrame[surface=card/sunken]` | 默认 | 卡片与下沉容器 |
| 5 | `QLabel[role=…]` | 默认 | 五级文字层级 + 徽标胶囊 |
| 6 | `QLabel[layer=…]` | 默认 | 四层判定徽标 |
| 7 | `QLabel[status=…]` | 默认 | 六态状态标签 + 待人工判定 |
| 8 | `QPushButton` | 默认 / 悬停 / 按下 / 焦点 / 禁用 | 五个交互态齐备 |
| 9 | `QPushButton[variant=primary/ghost/danger]` | 默认 / 悬停 / 按下 / 焦点 / 禁用 | 一屏只允许一个 primary |
| 10 | `QToolButton` | 默认 / 悬停 / 按下 / 焦点 / 禁用 | 图标按钮（配 SVG 图标，不用 emoji） |
| 11 | `QLineEdit` / `QPlainTextEdit` / `QTextEdit` | 默认 / 悬停 / 焦点 / 禁用 / 错误 | 错误态红框 + 就近提示文案 |
| 12 | `QComboBox` | 默认 / 悬停 / 焦点 / 禁用 | 含 `::drop-down` 与下拉列表选中色 |
| 13 | `QCheckBox` / `QRadioButton` | 默认 / 悬停 / 焦点 / 禁用 + 指示器未选 / 选中 | 指示器四态 |
| 14 | `QTableView` | 默认 / 焦点 + `::item` 常态 / 悬停 / 选中 | 核查类主界面，行高走令牌 |
| 15 | `QHeaderView::section` | 默认 / 悬停 / 排序选中 | 粘性表头由 `QTableView` 承担 |
| 16 | `QGroupBox` + `::title` | 默认 | 分组标题内嵌 |
| 17 | `QTabWidget::pane` + `QTabBar::tab` | 默认 / 悬停 / 选中 / 焦点 / 禁用 | 标签页 |
| 18 | `QSplitter::handle` | 默认 / 悬停 | 横向、纵向 |
| 19 | `QProgressBar` + `::chunk` | 默认 | 加载态进度 |
| 20 | `QStatusBar` + `::item` | 默认 | 底部状态条 |
| 21 | `QMenu` + `::item` / `::separator` | 默认 / 选中 / 禁用 | 托盘与右键菜单 |
| 22 | `QScrollBar` + `::handle` / `::add-line` / `::sub-line` | 默认 / 悬停 / 按下 | 细滚动条，不抢表格视觉重量 |
| 23 | `QToolTip` | 默认 | 浮层提示 |
| 24 | `QFrame[state=loading/empty/error/warning/info/success]` | 三态容器 | 加载骨架 / 空态 / 错态分类 |

> **七态对照**：默认、悬停、按下、焦点可见、禁用、加载、空与错 —— 上表逐条落位。加载态由 `QProgressBar` + `QFrame[state="loading"]` 承担；空态与错态由 `QFrame[state="empty" / "error"]` 承担，**不显示空白面板**。

## 4. 动态属性约定

QSS 的 `[属性="值"]` 选择器依赖 Qt 动态属性，改完必须 `unpolish` + `polish`（`theme.set_property()` 已封装）：

| 控件 | 属性 | 取值 | 用途 |
|---|---|---|---|
| `QPushButton` | `variant` | `primary` / `ghost` / `danger` | 一屏一个 primary |
| `QWidget` / `QFrame` | `state` | `loading` / `empty` / `error` / `warning` / `info` / `success` | 三态与提示容器 |
| `QLabel` | `role` | `page-title` / `section-title` / `body` / `secondary` / `metric` / `metric-label` / `badge` | 文字层级 |
| `QLabel` | `layer` | `structure` / `dictionary` / `business` / `version` | 判定层徽标 |
| `QLabel` | `status` | `pending` / `submitted` / `receipted` / `closed` / `rejected` / `ignored` / `pending-muted` | 差异项状态 |

## 5. 改外观的正确姿势

| 想改 | 改哪里 | 不要 |
|---|---|---|
| 主色 / 语义色 / 字号 / 间距 | `design-system/tokens.json` | 直接改 `theme.qss` 或 `tokens.css`（会被覆盖） |
| 控件某态长什么样 | `src/alliance_dir/ui/theme.qss`（仍用 `{{令牌}}`） | 在 QSS 里写死色值 |
| 新增令牌 | `tokens.json` + `tokens.css` 两处同名 | 只加一处 |

自检：`python3 cf_ui_ref.py --audit .`（裸色值 / emoji 图标 / 缺焦点态 / 缺降级 / 缺截图证据）。
