---
name: alex-prototype2ui
description: 要把 PNG/JPEG、Figma 或 Penpot 原型还原为 Qt Widgets Designer .ui 和界面清单时启用：提供布局契约（零 margin/spacing、spacer 表达间隙、stretch 分配比例、Ignored sizePolicy）与界面清单字段。不产出 QML、业务逻辑或信号槽实现；不适用于需要绝对定位或设计任意交互的场景。
license: MIT
metadata:
  skill_id: ALEX-PROTOTYPE2UI
  version: 1.1.0
---

# 原型图转 Qt .ui

## 只做这件事

从原型提取画布、控件边界、层级和语义，生成可编译 `.ui`、`ui-manifest.yaml` 和无法判定项报告。不代替产品决定未知交互，不按外观臆造业务值。

开始前确认目标平台、逻辑分辨率、DPI/缩放比和设备约束。多界面需确认界面 ID、父子层级与入口控件；信息不全时先询问。

## 硬约束

- 只使用 Qt Widgets。布局只允许 `QHBoxLayout`、`QVBoxLayout`、`QStackedLayout`；禁止 grid/form/绝对摆放。
- 所有 layout 的 margin 和 spacing 为 0。留白和控件间隙只能用 `QSpacerItem`。
- 子控件 sizePolicy 全为 `Ignored`，minimumSize 为 `0×0`，不设 maximumSize；尺寸和位置只由 layout stretch 比例确定。
- 只有顶层 widget 可有 geometry。stretch 项数必须与 layout item 数完全一致。
- 控件类型不确定、元素重叠无法切分或需要绝对定位时，记入报告并请求确认；不得猜测。

完整的布局算法、控件白名单、manifest 字段、命名、状态清单和校验规则见 `references/prototype2ui-contract.md`。生成前必须按该文件核对。

## 交付与验收

```text
ui/<ScreenId>.ui
ui/ui-manifest.yaml
ui/extract-report.md
```

- 每个界面一个 `.ui`；manifest 记录画布、层级、入口、全部控件的 `objectName`/`class` 和状态。
- 报告记录边界测量、控件判定依据、缩放比及所有存疑项。
- 交付前解析 XML；有 `uic` 时编译；核对布局白名单、零 margin/spacing、Ignored sizePolicy、spacer/stretch、唯一 objectName 与 manifest 一致性。
- 只报告实际运行过的校验；工具不可用时说明未验证，不得宣称编译通过。
