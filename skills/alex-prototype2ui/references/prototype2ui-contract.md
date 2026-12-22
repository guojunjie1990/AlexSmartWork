# alex-prototype2ui 输出契约

本 reference 保存原型转换专属的确定性规则。主 SKILL.md 只保留入口、硬约束和验收门槛。

## 输入与输出

必需输入：原型图、逻辑分辨率、DPI/平台；原型像素与逻辑像素不同则需确认缩放比。多界面还需界面 ID、父界面、层级和入口控件。设备约束可指定最小点击尺寸和滚动许可。

输出：

```text
ui/<ScreenId>.ui
ui/ui-manifest.yaml
ui/extract-report.md
```

Manifest 记录版本、canvas（width/height/dpi）、screens（id/file/topWidget/level/parent/entry/controls）和 `stateStyles`。`controls` 对每个控件记录 `objectName` 与真实 Qt `class`。Report 记录测量与判定证据、缩放比和存疑项；每项写坐标、观察特征、候选类、不能判定原因和建议确认方式。

## 测量与布局算法

1. 以原型左上角为原点、x 向右、y 向下，记录每个元素边界框 `(x1,y1,x2,y2)`。位图测量目标误差不超过 ±1 px。
2. 完全包含且面积更小的元素归入父元素。部分重叠先记录存疑。
3. 对每个容器的直接子项递归切分：先检查共享 x 区间的纵向排列，成立则 `QVBoxLayout`；否则检查共享 y 区间的横向排列，成立则 `QHBoxLayout`。都不成立时先按 y 分行带，再递归布局；不可表达的重叠/自由画布记存疑。深度上限 8 层。
4. 每个 layout 内按视觉顺序测量控件尺寸和相邻 gap。`gap > 0` 时插 spacer；`gap = 0` 时直接相邻；`gap < 0` 回到布局判定或记存疑。首尾留白也用 spacer。
5. 对 layout 每个 item（包括 spacer）按设计尺寸求比例，使用整数 stretch 并归一化；stretch 个数必须与 item 数相等。不得让 margin、spacing、sizeHint 或对齐属性隐式分配空间。
6. spacer 使用 `sizeType=Ignored`、`sizeHint=1×1`。子控件 `minimumSize=0×0`，不设 maximumSize；所有子控件 sizePolicy 为 Ignored。

## 控件类白名单

根据视觉形态判类，不确定则报告，不得猜。

| 形态 | 允许类 / 规则 |
| --- | --- |
| 静态文字、只读值、状态灯 | `QLabel`；格式化文本可用 `QTextBrowser` 或 RichText QLabel；状态图标可用 pixmap |
| 单行输入、多行输入 | `QLineEdit`、`QTextEdit` |
| 数值输入 | `QSpinBox`、`QDoubleSpinBox`、`QSlider`；数值类必须确认范围与精度，单位用 suffix |
| 有限选择 | `QComboBox`、`QRadioButton`、`QCheckBox`、`QListWidget`、`QTableView`、`QTreeView`；候选值需在原型或用户输入中可确认 |
| 动作 | `QPushButton`、`QToolButton`；只有确认链接式文字时才用 flat |
| 容器 | `QWidget`、`QFrame`、`QGroupBox`、`QScrollArea`、`QStackedWidget`、`QTabWidget` |
| 曲线/图形 | `QChartView` 或 `QGraphicsView`；记录额外 Qt Charts/自绘依赖 |
| 窗口级 | `QMenuBar`、`QStatusBar` |
| 自定义绘制 | `QWidget` 占位并在 report 说明；不填写虚构的自定义类 |

容器也必须列入 manifest。只读与可编辑必须用不同类；同一外观不得同时声明只读和可编辑。界面清单应覆盖每个非顶层 widget，不能漏项或多项。

## objectName 命名

格式：`<ScreenId>_<ContainerPath>_<ControlName>`。ScreenId 为 `SCR_` + PascalCase，并等于顶层 widget 名称。段间只用 `_`，段内 PascalCase；跨界面全局唯一；不使用无意义序号。类型前缀：

| 前缀 | Qt 类 |
| --- | --- |
| `Lbl` / `Btn` / `Tbtn` | QLabel / QPushButton / QToolButton |
| `Edit` / `Tedit` | QLineEdit / QTextEdit |
| `Spin` / `Dspin` / `Slider` | QSpinBox / QDoubleSpinBox / QSlider |
| `Combo` / `Chk` / `Radio` | QComboBox / QCheckBox / QRadioButton |
| `List` / `Table` / `Tree` | QListWidget / QTableView / QTreeView |
| `Chart` / `Prog` | QChartView / QProgressBar |
| `Frame` / `Group` / `Stack` / `Scroll` / `Tabs` | QFrame / QGroupBox / QStackedWidget / QScrollArea / QTabWidget |

重命名会影响代码、QSS、manifest 和测试，视为接口变更。

## 状态清单

`.ui` 不生成 QSS。manifest 的 `stateStyles` 允许：`normal`、`disabled`、`focus`、`pressed`、`warning`、`alarm`、`stale`。

- 交互控件至少声明 normal/disabled。
- 阈值、故障、实时数据控件按需声明 warning/alarm/stale。
- alarm 与 normal 至少在两个视觉维度不同，不能只改颜色。
- selector 使用 `#objectName` 或属性 selector，不用类选择器表达控件实例。

## 交付校验

- XML 可解析；有 Qt `uic` 时实际编译。
- layout 只在允许列表；spacing/margins 全 0。
- 除顶层 widget 外无 geometry；子控件 sizePolicy、minimumSize、maximumSize 符合约束。
- 所有正 gap 都由 spacer 表达；stretch 项数与 item 数一致。
- objectName 全局唯一，命名符合规则。
- manifest 的 screens、层级、入口和 controls 与 `.ui` 双向一致；class 在白名单内。
- 数值控件的范围/精度、ComboBox 候选值能由输入证据确认；所有存疑项均写入 report。
