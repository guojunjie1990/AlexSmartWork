---
name: alex-prototype2ui
description: 把原型图（PNG/JPEG、Figma 导出、Penpot 导出）确定性转换为 Qt Designer .ui 文件。提取控件边界与语义，判定对应 Qt 控件类，用纯横向/纵向 box layout 重建层级，margin 与 spacing 全部为 0，控件 sizePolicy 全部为 Ignored，控件之间、layout 之间、控件与 layout 之间的间隙一律用 QSpacerItem 表达，控件尺寸由 layout stretch 的比例分配，minimumSize 统一为 0。产出可直接 uic 编译的 .ui 文件与界面清单；界面清单记录每个控件的 objectName 与 class。适用于 Qt Widgets 界面，不产出 QML。
license: MIT
metadata:
  skill_id: ALEX-PROTOTYPE2UI
  version: 1.0.0
  last_updated: '2026-10-28'
  category: ALEX
---
# 原型图转 Qt .ui

## 1. 边界

本 skill 只做一件事：把原型图转成符合固定布局约定的 `.ui` 文件。


| 负责                | 不负责                    |
| ----------------- | ---------------------- |
| 控件边界、层级、布局拓扑      | 业务逻辑、信号槽实现             |
| Qt 控件类判定          | 数据绑定、模型结构              |
| 控件类的判定与命名         | 值的数据来源、取值范围定义          |
| 间隙与尺寸的量化落地        | 主题配色、字体选择的审美决策         |
| objectName 命名与唯一性 | QSS 视觉细节（只给状态清单与选择器契约） |
| 界面层级清单            | QML 产物                 |

- 执行前需与用户确认目标平台、分辨率、DPI 与嵌入式约束。
- 本 skill 只出 `.ui` 与 manifest，不产出 QML。

## 2. 硬性布局约定

以下七条为强约束，任一不满足即产物不合格。这些约定让界面可机器校验、可稳定复现、不随窗口尺寸漂移。


| #   | 约定              | 落地要求                                                                                                                                |
| --- | --------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| 1   | 只用横向与纵向布局       | layout class 只允许 `QHBoxLayout`、`QVBoxLayout`、`QStackedLayout`。禁止 `QGridLayout`、`QFormLayout`、absolute 手动摆放                          |
| 2   | margin 全 0      | 每个 layout 的 `leftMargin`、`topMargin`、`rightMargin`、`bottomMargin` 均为 `0`                                                            |
| 3   | spacing 全 0     | 每个 layout 的 `spacing` 为 `0`                                                                                                         |
| 4   | 控件尺寸策略全 Ignored | 每个子 widget 的 `sizePolicy` 的 `hsizetype` 与 `vsizetype` 均为 `Ignored`，`horstretch`/`verstretch` 为 `0`                                  |
| 5   | 间隙只用 spacer     | 相邻兄弟项之间的空隙、边缘留白，全部用 `<spacer>` 表达。spacer 的 `sizeType` 为 `Ignored`、`sizeHint` 为 `1×1`，间隙大小由 stretch 表达。禁止用 margin、spacing、控件自身填充模拟间隙 |
| 6   | 位置靠 stretch     | 剩余空间分配由 layout 的 `stretch` 属性决定；对齐与居中靠两端 spacer 的 stretch 分配实现                                                                      |
| 7   | 尺寸靠 stretch     | 所有子控件 `minimumSize` 为 `0×0`，不设 `maximumSize`；宽高由 layout 的 `stretch` 比例分配                                                            |


补充规定：

- 只有顶层 widget 允许有 `geometry`。子控件不得带 `geometry`，否则 uic 报警告且布局被绕过。
- 顶层 widget 的 `geometry` 表示设计基准尺寸，取原型图的逻辑像素尺寸。
- 不使用 `layoutStretch` 以外的隐式权重手段。
- 控件不使用 `sizeHint` 覆盖；spacer 的 `sizeHint` 固定 `1×1`。

## 3. 输入


| 输入         | 必填  | 说明                                                      |
| ---------- | :---: | ------------------------------------------------------- |
| 原型图        | 是   | PNG/JPEG；或 Figma、Penpot 的导出物（优先导出 PNG，其次 SVG，最后平台 JSON） |
| 目标分辨率      | 是   | 逻辑像素，如 800×480、1024×600。原型图像素不等于逻辑像素时必须给缩放比             |
| 目标 DPI 与平台 | 是   | 桌面 / 嵌入式 MPU / MCU。影响最小可点尺寸与字号                          |
| 界面清单       | 条件  | 多界面时给：界面 ID、所属父界面、层级、入口控件。缺少时按单界面处理并向用户确认               |
| 设备约束       | 否   | 最小可点尺寸（触摸 48px、鼠标 24px）、是否允许滚动                          |


原型图为位图且无法提供原始设计文件时，坐标精度以像素测量为准，允许 ±1px 误差。无法判定控件类型的区域，按第 7 节第 5 步处理，不得猜。

## 4. 输出

```
ui/
├── SCR_Main.ui               # 每个界面一个 .ui，文件名 = 界面 ID 小写
├── SCR_Settings.ui
├── ui-manifest.yaml          # 界面层级、控件字段与状态清单
└── extract-report.md         # 提取记录：测量值、判定依据、存疑项
```

`ui-manifest.yaml` 字段：

```yaml
version: 1
canvas: { width: 800, height: 480, dpi: 96 }
screens:
  - id: SCR_Main
    file: ui/SCR_Main.ui
    topWidget: SCR_Main
    level: 1
    parent: null
    entry: null
    controls:
      - { objectName: SCR_Main_Header_LblTitle, class: QLabel }
      - { objectName: SCR_Main_Body_LblDose, class: QLabel }
      - { objectName: SCR_Main_Body_EditDose, class: QLineEdit }
      - { objectName: SCR_Main_Body_ComboMode, class: QComboBox }
  - id: SCR_Settings
    file: ui/SCR_Settings.ui
    topWidget: SCR_Settings
    level: 2
    parent: SCR_Main
    entry: SCR_Main_Header_BtnSettings
    controls:
      - { objectName: SCR_Settings_Header_LblTitle, class: QLabel }
stateStyles:
  SCR_Main_Status_IndicatorAlarm:
    - normal
    - alarm
```

`extract-report.md` 每条存疑项写：区域坐标、观察到的特征、候选控件类、无法判定的原因、建议的确认方式。

### 4.1 控件字段

`controls` 记录控件的名称与类，`stateStyles` 记录状态。

**class 判定**

按第 6 节的视觉特征映射选类，一个控件只记一个类。

规则：

1. 容器也要列，类取容器类；容器不承载文本输入。
2. 只读与可编辑用不同的类表达：只读文本 `QLabel`，可编辑文本 `QLineEdit`；只读数值 `QLabel` 或 `QProgressBar`，可编辑数值 `QSpinBox`、`QDoubleSpinBox`、`QSlider`。
3. 有限取值用 `QComboBox`、`QRadioButton`、`QCheckBox`、`QListWidget`、`QTableView`、`QTreeView`，不用自定义类占位。
4. 动作类控件用 `QPushButton`、`QToolButton`；按钮文字随状态变化时用第 12 节 `stateStyles` 表达。
5. 类判不出时按第 7 节记存疑，不猜。自定义绘制控件记 `QWidget` 并在报告中说明。
6. 生成阶段写 `.ui` 里真实存在的公开类；除第 5 条的自定义绘制，不用项目自有类名占位。

## 5. 执行流程

### 第 1 步 定标

1. 所有坐标都按照原型图像素尺寸来定

### 第 2 步 建立坐标系与边界框

1. 以画布左上角为原点，x 向右、y 向下。
2. 逐个元素记录边界框 `(x1, y1, x2, y2)`。
3. 按包含关系建立父子关系：被完全包含且面积更小的元素是子元素。仅部分重叠的按第 7 节处理。

### 第 3 步 判定布局拓扑（切分法）

对任一区域，用以下判定确定布局方向与嵌套：

```
给定区域内的直接子元素集合 S：
  1. 若 S 为空 → 叶子区域，结束
  2. 检查纵向排列：所有元素在 x 轴上互相不重叠（存在共同 x 区间）
     且按 y 排序后依次相邻 → 该区域为 QVBoxLayout
  3. 否则检查横向排列：所有元素在 y 轴上互相不重叠（存在共同 y 区间）
     且按 x 排序后依次相邻 → 该区域为 QHBoxLayout
  4. 若两者都不成立 → 需要分组：
       a. 按 y 轴聚类，形成若干"行带"
       b. 若行带数量 ≥ 2 且行带之间在 x 上有重叠 → 外层 QVBoxLayout
       c. 每个行带内部递归执行本算法
  5. 若元素互相重叠且无法拆分（浮层、叠加面板）
     → 记为存疑项，不硬转
```

判定优先级说明：先判纵向，因为纵向堆叠的界面更常见，且纵向判定失败时横向判定往往成立。两者同时成立（单个元素或正方形排布）时，取父容器的方向；父容器也未定时取纵向。

递归深度上限 8 层。超过 8 层说明区域切分过细，应合并同质元素。

### 第 4 步 判定控件类

按边界框与视觉特征对照第 6 节映射表，产出第 4.1 节的 `class`。判定顺序：

1. 排除容器：容器类控件直接定类，到此为止。
2. 判可否编辑：有边框与光标记可编辑，有上下箭头或刻度按数值输入处理。
3. 在 6.1 节的允许集内选类。表外的类必须在 `extract-report.md` 写明理由，否则 G1 不通过。

判定不确定时执行第 7 节的存疑流程。

### 第 5 步 计算间隙

对每个 layout 内的有序子项序列 `[c1, c2, ..., cn]`：

1. 相邻间隙：`gap(i, i+1) = start(i+1) - end(i)`，方向按 layout 方向取 x 或 y。
2. `gap > 0` → 插入 spacer，`sizeType` 为 `Ignored`，`sizeHint` 为 `1×1`；间隙大小由第 6 步的 stretch 表达。
3. `gap = 0` → 不插入 spacer，两个子项直接相邻。
4. 首项之前的留白、末项之后的留白 → 同样插入 spacer，测得的留白计入 stretch。
5. `gap < 0` → 元素重叠，回第 3 步重新切分或记存疑。

### 第 6 步 分配 stretch

1. 量出该 layout 内每个 item 的设计尺寸：spacer 取间隙，控件取边界框的宽或高。
2. 换算 stretch：`stretch_i = round(size_i × k)`，取整数，按最大公约数归一，最小为 1。
3. 所有子控件 `minimumSize` 设为 `0×0`，不设 `maximumSize`。
4. 写 layout 的 `stretch` 属性，值的个数等于该 layout 的 item 总数（含 spacer）。少写会被 uic 忽略，多写会错位。
5. spacer 统一写 `sizeType` = `Ignored`、`sizeHint` = `1×1`，尺寸完全由 stretch 决定。

### 第 7 步 生成 .ui 并校验

按第 9 节模板生成。生成后执行第 10 节校验清单。校验不通过时修正后重跑，不得跳过。

## 6. 控件类型判定表


| 视觉特征                 | Qt 类                                         | 判定要点                           |
| -------------------- | -------------------------------------------- | ------------------------------ |
| 矩形 + 文字 + 可点击 + 单行动作 | `QPushButton`                                | 有边框或填充，文字居中，无输入光标              |
| 图标 + 可点击 + 无文字       | `QToolButton`                                | 边长接近正方形，无文字                    |
| 文字 + 可点击 + 无边框       | `QPushButton`（flat）或 `QLabel`                | 有其他控件呼应时按链接按钮处理，设 `flat=true`  |
| 带边框矩形 + 文字 + 可编辑     | `QLineEdit`                                  | 有光标、有占位文字、单行                   |
| 带边框大矩形 + 多行文字 + 可编辑  | `QTextEdit`                                  | 高度 &gt; 单行 2 倍                 |
| 数值 + 上下箭头            | `QSpinBox`                                   | 整数；带小数用 `QDoubleSpinBox`       |
| 数值 + 单位后缀            | `QDoubleSpinBox` + `suffix`                  | 单位固定时用 `suffix`，不另加 QLabel     |
| 下拉箭头 + 单选值           | `QComboBox`                                  | 有边框，右侧三角                       |
| 小方块 + 勾选态            | `QCheckBox`                                  | 左侧或右侧有小方框                      |
| 小圆点 + 互斥选择           | `QRadioButton`                               | 成组出现，圆形标记                      |
| 连续可拖动 + 轨道           | `QSlider`                                    | 有轨与滑块                          |
| 开关样式 + 两态            | `QCheckBox`（配 QSS）或 `QPushButton`（checkable） | 无标准 Qt 开关，优先 `QCheckBox` + QSS |
| 多行列表 + 可选中           | `QListWidget`                                | 有行分隔，行内有图标或文字                  |
| 带表头的二维表格             | `QTableView`                                 | 有列头；数据量大时后续换 model             |
| 树形展开                 | `QTreeView`                                  | 有缩进与展开箭头                       |
| 曲线、波形、趋势             | `QChartView`（Qt Charts）或 `QGraphicsView`     | 有坐标轴或网格                        |
| 进度条                  | `QProgressBar`                               | 有填充比例                          |
| 状态灯、圆点指示             | `QLabel`（配 pixmap）                           | 颜色块或图标，无交互                     |
| 静态文字、字段名、单位          | `QLabel`                                     | 无交互、无边框                        |
| 数值显示（只读）             | `QLabel`                                     | 有数值但不可编辑；生成时用 `text` 占位        |
| 分隔线                  | `QFrame`（`frameShape` = `HLine`/`VLine`）     | 单像素细线，贯穿一侧                     |
| 分组边框 + 标题            | `QGroupBox`                                  | 有标题文字与包围边框                     |
| 无标题的分组背景             | `QFrame` 或 `QWidget`                         | 仅背景色或圆角边框                      |
| 页面切换容器               | `QStackedWidget`                             | 多个互斥页面，同一区域切换                  |
| 可滚动区域                | `QScrollArea`                                | 内容超出边界，有滚动条                    |
| 标签页                  | `QTabWidget`                                 | 顶部或侧边有页签                       |
| 菜单栏、状态栏              | `QMenuBar`、`QStatusBar`                      | 位于窗口顶/底，横贯全宽                   |
| 自定义绘制或复合控件           | `QWidget` 占位 + 存疑记录                          | 不猜；在报告中写明需要 Developer 实现的自定义类  |


判定辅助规则：

1. 有文字且可编辑 → 输入类；有文字且不可编辑且无边框 → 展示类；有文字且可点击 → 动作类。
2. 控件高度 ≤ 单行文字高度 × 1.5 且宽度 &gt; 高度 × 3 → 单行控件，优先 `QLineEdit`、`QLabel`、`QPushButton`。
3. 控件宽度接近高度（比例 0.8–1.25）且无文字 → 图标按钮或状态灯，按有无点击反馈区分。
4. 同组内重复出现的同构元素 ≥ 3 个 → 用列表类控件（`QListWidget`、`QTableView`）而非逐个摆放，并在报告中说明行数由数据决定。
5. 先定类再定状态：同一个控件类，`stateStyles` 不同，验收标准不同。

### 6.1 控件类约束


| 形态    | 允许类                                                                           | 约束                                                                                              |
| ----- | ----------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| 只读文本  | `QLabel`、`QTextBrowser`                                                       | 多行或带格式用 `QTextBrowser`，或 `QLabel` 设 `textFormat` = `RichText`                                   |
| 只读数值  | `QLabel`、`QProgressBar`                                                       | 带单位时用 `text` 或 `format` 表达，不另加控件                                                                |
| 可编辑文本 | `QLineEdit`、`QTextEdit`                                                       | 多行用 `QTextEdit`                                                                                 |
| 可编辑数值 | `QSpinBox`、`QDoubleSpinBox`、`QSlider`                                         | 必须给 `minimum`、`maximum`、`decimals`；带单位用 `suffix`                                                |
| 有限取值  | `QComboBox`、`QRadioButton`、`QCheckBox`、`QListWidget`、`QTableView`、`QTreeView` | `QComboBox` 写 `<item>`；单选、复选逐项建控件                                                               |
| 动作    | `QPushButton`、`QToolButton`                                                   | 文字随状态变化用 `stateStyles` 表达                                                                       |
| 容器    | `QGroupBox`、`QFrame`、`QWidget`、`QScrollArea`、`QStackedWidget`、`QTabWidget`    | 不承载文本输入；`QStackedWidget` 的页面切换属于导航；`QWidget` 用于无标题背景或自定义绘制，自定义绘制/复合控件须在 `extract-report.md` 记存疑 |
| 曲线/图形 | `QChartView`、`QGraphicsView`                                                  | 仅在原型明确包含曲线、波形或趋势时使用；需要 Qt Charts 或自绘依赖时在 `extract-report.md` 注明                                 |
| 窗口级   | `QMenuBar`、`QStatusBar`                                                       | 随顶层 widget 放置                                                                                   |


规则：

1. 表外的类不生成；确实需要时先扩展本节并说明理由。
2. 类与形态不一致时以原型证据重判，不为了凑表改类。
3. 同一个外观不得既记只读类又记可编辑类；可编辑控件用输入类。
4. 数值类必须给范围与精度；带单位用 `suffix`，不另加 `QLabel`。
5. 有限取值类必须给出候选项：`QComboBox` 写 `<item>`，`QRadioButton`、`QCheckBox` 逐项建控件。

## 7. 存疑与拒绝

出现以下情况时，不生成猜测结果，写入 `extract-report.md` 并向 Lead 报告：

1. 元素互相重叠且无法用横纵切分表达（斜向排布、环绕排布、自由画布）。
2. 控件类型无法判定，且候选类在行为上差异明显（如 `QComboBox` 与 `QPushButton`）。
3. 原型图分辨率不足，边界框误差超过 2px 或文字无法辨认。
4. 需要绝对定位才能复现的视觉效果（阴影偏移、装饰性叠加图形）。
5. 递归切分超过 8 层仍无法表达。

报告格式：

```markdown
## 存疑项
- 区域: (x1,y1)-(x2,y2) 逻辑像素
- 观察到: 圆角矩形，内含图标与两行文字，右侧有右箭头
- 候选: QPushButton / QWidget+自定义
- 无法判定原因: 缺少点击态证据，图标与文字间距不足以判断是否为列表项
- 建议: 请产品确认该元素是否可点击；若可点击按 QPushButton 处理
```

拒绝比猜错便宜。猜错会在 G1 与 G2 反复退回。

## 8. 尺寸分配

控件尺寸与间隙都由 layout 的 `stretch` 决定。`minimumSize` 统一为 `0×0`，不设 `maximumSize`。

1. 取该 layout 全部 item 的设计尺寸 `s_i`：控件取宽或高，spacer 取间隙。
2. `stretch_i = round(s_i × k)`，用最大公约数归一，最小为 1。
3. 归一后的值写进 `stretch` 属性，与 item 顺序一一对应。
4. 容器尺寸变化时各 item 按比例缩放；比例相同即等分。
5. 不用 `minimumSize`、`maximumSize`、`sizeHint` 表达绝对尺寸；需要固定观感时改比例。

代价：窗口拉大时所有 item 同比放大，标签与按钮也一起放大。这套规则还原比例，不还原像素尺寸。

## 9. .ui 模板

最小可编译示例。所有约定已落实，可作为生成基准。

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ui version="4.0">
 <class>SCR_Main</class>
 <widget class="QWidget" name="SCR_Main">
  <property name="geometry">
   <rect>
    <x>0</x>
    <y>0</y>
    <width>800</width>
    <height>480</height>
   </rect>
  </property>
  <layout class="QVBoxLayout" name="SCR_Main_Root_Layout">
   <property name="spacing">
    <number>0</number>
   </property>
   <property name="leftMargin">
    <number>0</number>
   </property>
   <property name="topMargin">
    <number>0</number>
   </property>
   <property name="rightMargin">
    <number>0</number>
   </property>
   <property name="bottomMargin">
    <number>0</number>
   </property>
   <property name="stretch">
    <string>12,28,8,300,12,120</string>
   </property>
   <item>
    <spacer name="SCR_Main_Root_SpacerTop">
      <property name="orientation">
       <enum>Qt::Vertical</enum>
      </property>
      <property name="sizeType">
       <enum>QSizePolicy::Ignored</enum>
      </property>
      <property name="sizeHint" stdset="0">
       <size>
        <width>1</width>
        <height>1</height>
       </size>
      </property>
     </spacer>
   </item>
   <item>
    <widget class="QLabel" name="SCR_Main_Header_LblTitle">
     <property name="minimumSize">
       <size>
        <width>0</width>
        <height>0</height>
       </size>
      </property>
     <property name="sizePolicy">
      <sizepolicy hsizetype="Ignored" vsizetype="Ignored">
       <horstretch>0</horstretch>
       <verstretch>0</verstretch>
      </sizepolicy>
     </property>
     <property name="text">
      <string>主界面</string>
     </property>
    </widget>
   </item>
   <item>
    <spacer name="SCR_Main_Root_SpacerAfterTitle">
      <property name="orientation">
       <enum>Qt::Vertical</enum>
      </property>
      <property name="sizeType">
       <enum>QSizePolicy::Ignored</enum>
      </property>
      <property name="sizeHint" stdset="0">
       <size>
        <width>1</width>
        <height>1</height>
       </size>
      </property>
     </spacer>
   </item>
   <item>
    <layout class="QHBoxLayout" name="SCR_Main_Body_Layout">
     <property name="spacing">
      <number>0</number>
     </property>
     <property name="leftMargin">
      <number>0</number>
     </property>
     <property name="topMargin">
      <number>0</number>
     </property>
     <property name="rightMargin">
      <number>0</number>
     </property>
     <property name="bottomMargin">
      <number>0</number>
     </property>
     <property name="stretch">
      <string>12,160,16,96,516</string>
     </property>
     <item>
      <spacer name="SCR_Main_Body_SpacerLeft">
      <property name="orientation">
       <enum>Qt::Horizontal</enum>
      </property>
      <property name="sizeType">
       <enum>QSizePolicy::Ignored</enum>
      </property>
      <property name="sizeHint" stdset="0">
       <size>
        <width>1</width>
        <height>1</height>
       </size>
      </property>
     </spacer>
     </item>
     <item>
      <widget class="QLineEdit" name="SCR_Main_Body_EditDose">
       <property name="minimumSize">
       <size>
        <width>0</width>
        <height>0</height>
       </size>
      </property>
       <property name="sizePolicy">
        <sizepolicy hsizetype="Ignored" vsizetype="Ignored">
         <horstretch>0</horstretch>
         <verstretch>0</verstretch>
        </sizepolicy>
       </property>
       <property name="placeholderText">
        <string>输入剂量</string>
       </property>
      </widget>
     </item>
     <item>
      <spacer name="SCR_Main_Body_SpacerBetween">
      <property name="orientation">
       <enum>Qt::Horizontal</enum>
      </property>
      <property name="sizeType">
       <enum>QSizePolicy::Ignored</enum>
      </property>
      <property name="sizeHint" stdset="0">
       <size>
        <width>1</width>
        <height>1</height>
       </size>
      </property>
     </spacer>
     </item>
     <item>
      <widget class="QPushButton" name="SCR_Main_Body_BtnConfirm">
       <property name="minimumSize">
       <size>
        <width>0</width>
        <height>0</height>
       </size>
      </property>
       <property name="sizePolicy">
        <sizepolicy hsizetype="Ignored" vsizetype="Ignored">
         <horstretch>0</horstretch>
         <verstretch>0</verstretch>
        </sizepolicy>
       </property>
       <property name="text">
        <string>确认</string>
       </property>
      </widget>
     </item>
     <item>
      <spacer name="SCR_Main_Body_SpacerRight">
      <property name="orientation">
       <enum>Qt::Horizontal</enum>
      </property>
      <property name="sizeType">
       <enum>QSizePolicy::Ignored</enum>
      </property>
      <property name="sizeHint" stdset="0">
       <size>
        <width>1</width>
        <height>1</height>
       </size>
      </property>
     </spacer>
     </item>
    </layout>
   </item>
   <item>
    <spacer name="SCR_Main_Root_SpacerBottom">
      <property name="orientation">
       <enum>Qt::Vertical</enum>
      </property>
      <property name="sizeType">
       <enum>QSizePolicy::Ignored</enum>
      </property>
      <property name="sizeHint" stdset="0">
       <size>
        <width>1</width>
        <height>1</height>
       </size>
      </property>
     </spacer>
   </item>
   <item>
    <spacer name="SCR_Main_Root_SpacerTail">
      <property name="orientation">
       <enum>Qt::Vertical</enum>
      </property>
      <property name="sizeType">
       <enum>QSizePolicy::Ignored</enum>
      </property>
      <property name="sizeHint" stdset="0">
       <size>
        <width>1</width>
        <height>1</height>
       </size>
      </property>
     </spacer>
   </item>
  </layout>
 </widget>
 <resources/>
 <connections/>
</ui>
```

模板要点：

1. `SCR_Main_Root_Layout` 有 6 个 item：Top spacer、标题、标题后 spacer、Body layout、Bottom spacer、Tail spacer。`stretch` 的 6 个值与 item 顺序一一对应，取各自设计尺寸：12、28、8、300、12、120。生成时逐 layout 核对 item 数，这是最容易出错的地方（第 10 节第 8 项）。
2. Body layout 的 5 个 item 按设计宽度 12、160、16、96、516 取 stretch；右侧 spacer 的 516 把输入框与按钮压在左侧。
3. 所有控件 `sizePolicy` 为 `Ignored`，`minimumSize` 为 `0×0`，宽高由 stretch 比例决定，不设 `maximumSize`。
4. Tail spacer 的 stretch 取设计留白 120；窗口拉高时它与控件按比例增长，内容不会被平均分配到整个窗口。
5. 所有 layout 的 margin 与 spacing 为 0。
6. 子控件无 `geometry`。

## 10. 校验清单

生成后逐项自检，任一不通过即返工。


| #   | 检查                                                                                                  | 判定方式                                                       |
| --- | --------------------------------------------------------------------------------------------------- | ---------------------------------------------------------- |
| 1   | XML 可解析                                                                                             | XML 解析器或 `uic` 无错误                                         |
| 2   | layout class 只含 `QHBoxLayout`/`QVBoxLayout`                                                         | 搜索 `class="Q...Layout"` 全部匹配白名单                            |
| 3   | 全部 layout 的 `spacing` = 0                                                                           | 逐个检查 `<property name="spacing">`                           |
| 4   | 全部 layout 的四个 margin = 0                                                                            | 逐个检查 `leftMargin`/`topMargin`/`rightMargin`/`bottomMargin` |
| 5   | 全部子 widget 的 `hsizetype`/`vsizetype` = `Ignored`；spacer 的 `sizeType` = `Ignored`、`sizeHint` = `1×1` | 搜索 `sizepolicy` 与 `spacer`                                 |
| 6   | 全部子控件 `minimumSize` = `0×0`，且无 `maximumSize` 设置                                                     | 排除顶层 widget 后逐个检查                                          |
| 7   | 相邻非 spacer 兄弟项之间 `gap > 0` 时有 spacer                                                                | 按第 5 步记录比对                                                 |
| 8   | 每个 layout 的 `stretch` 值个数 = item 数                                                                  | 逐 layout 计数比对                                              |
| 9   | objectName 全局唯一且符合第 11 节格式                                                                          | 提取全部 `name` 属性去重比对                                         |
| 10  | 只有顶层 widget 有 `geometry`                                                                            | 搜索 `name="geometry"` 出现次数                                  |
| 11  | 无 `sizeHint` 覆盖、无 `maximumSize`、无 `layoutStretch` 冲突设置                                              | 搜索关键字                                                      |
| 12  | 界面清单与 .ui 顶层 widget 一致                                                                              | 比对 `ui-manifest.yaml` 与 `<widget name="...">`              |
| 13  | `controls` 覆盖全部非顶层 `<widget>`，一条不多一条不少；`objectName` 与 `.ui` 一致且全局唯一                                 | 提取 `.ui` 全部 `<widget name>` 与 `controls[].objectName` 双向比对 |
| 14  | `class` 在 6.1 节允许集内且与形态一致；数值类的 `minimum`/`maximum`/`decimals` 齐全；`QComboBox` 的候选项与 `<item>` 一致      | 逐个控件按 6.1 表比对，偏离项须在 `extract-report.md` 有理由                |


第 8 项的高频错误：插入 spacer 后忘记更新 stretch 字符串。stretch 字符串必须与 item 顺序一一对应，spacer 也占一位。

## 11. 命名

objectName 采用下划线分段，段内 PascalCase：

```
<界面ID>_<容器路径>_<控件名>
```


| 元素       | 规则                                           | 示例                                           |
| -------- | -------------------------------------------- | -------------------------------------------- |
| 界面 ID    | `SCR_` + PascalCase，等于顶层 widget 的 objectName | `SCR_Main`                                   |
| 容器路径     | 从根 layout 到父容器的路径，各级取用途词                     | `Body`、`Header`、`Body_Content`               |
| 控件名      | 类型前缀 + 用途                                    | `LblTitle`、`EditDose`、`BtnConfirm`、`ViewLog` |
| layout 名 | 容器路径末段 + `_Layout`                           | `SCR_Main_Body_Layout`                       |
| spacer 名 | 容器路径 + `_Spacer` + 位置词                       | `SCR_Main_Body_SpacerLeft`                   |


类型前缀：


| 前缀       | Qt 类             |
| -------- | ---------------- |
| `Lbl`    | `QLabel`         |
| `Btn`    | `QPushButton`    |
| `Tbtn`   | `QToolButton`    |
| `Edit`   | `QLineEdit`      |
| `Tedit`  | `QTextEdit`      |
| `Spin`   | `QSpinBox`       |
| `Dspin`  | `QDoubleSpinBox` |
| `Combo`  | `QComboBox`      |
| `Chk`    | `QCheckBox`      |
| `Radio`  | `QRadioButton`   |
| `Slider` | `QSlider`        |
| `List`   | `QListWidget`    |
| `Table`  | `QTableView`     |
| `Tree`   | `QTreeView`      |
| `Chart`  | `QChartView`     |
| `Prog`   | `QProgressBar`   |
| `Frame`  | `QFrame`         |
| `Group`  | `QGroupBox`      |
| `Stack`  | `QStackedWidget` |
| `Scroll` | `QScrollArea`    |
| `Tabs`   | `QTabWidget`     |


规则：

1. 分隔符只用 `_`。不用 `.`、`-`、空格。原因：`.` 在 QSS 选择器中是类选择器分隔符，含 `.` 的 objectName 无法用 `#name` 直接选中。
2. 前缀必须等于所属界面 ID：`<控件名>` 以 `SCR_<X>_` 开头，且 `SCR_<X>` 是该 .ui 顶层 widget 的 objectName。
3. 全局唯一：跨界面也不得重名。多界面共用同一控件设计时，各自独立命名，不复用同一 objectName。
4. 不使用无意义序号（`Btn1`、`Label2`）。同层多个同类控件用用途区分：`BtnStart`、`BtnStop`。
5. 重命名视同接口变更，须同步需求矩阵、代码、QSS、测试用例，并登记 CR。

## 12. 状态清单与 QSS 契约

`.ui` 不含视觉状态。状态由 QSS 与 widget 属性表达，本 skill 只产出契约，不产出 QSS。

交付内容：

1. 在 `ui-manifest.yaml` 的 `stateStyles` 段声明每个有状态的控件及其状态列表。
2. 在 `extract-report.md` 写明每个状态的触发条件与视觉差异。
3. 状态名限定为：`normal`、`disabled`、`focus`、`pressed`、`warning`、`alarm`、`stale`。

约束：

- 交互控件至少声明 `normal`、`disabled`。
- 阈値相关控件声明 `warning`；越限或故障相关控件声明 `alarm`。
- 显示实时数据的控件声明 `stale`。
- 告警态与正常态必须在至少两个视觉维度上有差异（如颜色 + 图标），不得仅靠颜色。
- 选择器统一用 `#objectName` 或 `[state="alarm"]` 属性选择器，不使用 `.` 分隔的类选择器。

## 13. 常见错误


| 错误                                         | 后果                        | 修正                             |
| ------------------------------------------ | ------------------------- | ------------------------------ |
| 用 `spacing` 或 `margin` 表达间隙                | 违反约定 5；窗口尺寸变化时间隙跟着变       | 改为 spacer，间隙值进 stretch         |
| 忘记把控件 `sizePolicy` 设为 `Ignored`            | 控件按 `sizeHint` 撑开，与原型不符   | 逐个补 `sizepolicy`               |
| 用 `minimumSize` / `maximumSize` 锁尺寸        | 窗口尺寸变化时比例失真，与其他控件不协调      | 改为 stretch 比例，`minimumSize` 归零 |
| `stretch` 值个数与 item 数不符                    | uic 忽略该属性，位置全错            | 逐 layout 重数                    |
| 子控件保留 `geometry`                           | uic 警告，布局被绕过              | 删除子控件 `geometry`               |
| 用 `QGridLayout` 简化排布                       | 违反约定 1                    | 拆成嵌套横纵 layout                  |
| 元素重叠时强行切分                                  | 布局在运行时错位                  | 记存疑项，回退确认                      |
| objectName 用 `.` 分段                        | QSS 无法用 `#` 选中            | 改用 `_`                         |
| `stretch` 全为 0                             | 控件退化成 sizeHint 尺寸，与原型比例不符 | 按设计尺寸换算 stretch                |
| 顶部/底部留白靠 margin                            | 违反约定 2、5                  | 用 spacer，留白值进 stretch          |
| 描述里只写控件名，不写操作                              | 需求不可验证，G1 退回              | 写成 `objectName.方法(...)`        |
| 描述里的方法不属于该 `class`（给 `QLabel` 写 `addItem`） | G1 校验不通过                  | 按类的公开接口重写                      |
| 可编辑控件记成只读类（`QLineEdit` 记成 `QLabel`）        | 实现阶段无法输入或误加输入框            | 按边框与焦点特征重判，说明文字与当前值分属两个控件      |


## 14. 检查点

交付前：
- [ ] `controls` 覆盖全部非顶层控件，`class` 在 6.1 允许集内
- [ ] 每个界面有 `ui-manifest.yaml` 条目，层级与入口正确
- [ ] 存疑项已写入 `extract-report.md`，数量与内容可追溯
- [ ] 控件类型判定有依据，无未记录的猜测
- [ ] objectName 全局唯一，前缀与界面 ID 一致
- [ ] 状态清单已声明，告警态满足两维差异要求
- [ ] 缩放比与测量值已记录，误差在 ±1px 内
