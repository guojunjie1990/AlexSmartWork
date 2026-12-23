---
name: alex-monorepo
description: 新建或重整共享平台的多产品 Qt C++ 仓库时启用：提供 monorepo 目录布局（platform/、products/）、CMake target 依赖方向、vcpkg baseline 约定与验收清单，模板见 templates/。不适用于一般单产品代码修改，也不代为选定具体依赖版本或产品构建耗时目标。
license: MIT
metadata:
  skill_id: ALEX-MONOREPO
  version: 1.1.0
---

# Qt C++ Monorepo

## 项目约定

用于 Windows（MSVC + Ninja）的 Qt C++ 多产品仓库。目标结构：

- `platform/<category>/<module>/`：可复用平台库。
- `products/<product>/`：独立产品。
- 根 `CMakeLists.txt` 按依赖顺序编排平台库，再用 `BUILD_<PRODUCT>` 选项控制产品。
- 根 `vcpkg.json` 集中声明依赖；`vcpkg-configuration.json` 固定 baseline。
- 构建目录放 `.build/`，不提交生成物、`vcpkg_installed/` 或 IDE 缓存。

先读取现有仓库结构、Qt/CMake/vcpkg 版本、构建入口和产品依赖，再提出修改。不能把示例产品名或依赖清单直接当成项目事实。

## CMake 约束

- 显式列出 target sources；不用 `file(GLOB ...)` 收集源码。
- 依赖通过 target 声明：公开头文件依赖用 `PUBLIC`，实现细节用 `PRIVATE`。
- 头文件使用 target-scoped include directories 和 BUILD/INSTALL interface。
- 产品只能链接平台库公开接口；平台库不得依赖产品代码。
- 测试属于对应模块或产品，由 CTest 管理。
- 优先 Ninja 和并行构建。只有工具链已安装且缓存收益适合仓库时，才启用 ccache/sccache 或 PCH；不得把可选优化写成强制依赖。
- 只实现当前仓库能验证的确定性和选择性构建，不承诺未经测量的耗时目标。

## 模板与验收

创建或修改 CMakeLists.txt 时，按需读取：

- `templates/library.cmake`：平台库 target、导出头文件、依赖和安装模板。
- `templates/product.cmake`：产品 target、平台部署和打包模板。

模板中的示例 target、文件路径、依赖和安装规则必须按仓库实际内容替换。提交前至少核对：

1. 根 CMake 按依赖顺序加入平台模块。
2. 产品可按选项单独启用。
3. vcpkg 清单与 baseline 有效，依赖没有重复散落在子项目。
4. 改一个模块时只重建依赖它的目标；运行受影响的 configure/build/test 命令。
5. Windows 专用约束没有引入 POSIX API。

报告必须区分已执行验证和未执行验证；没有实测时不得宣称构建耗时或缓存收益。
