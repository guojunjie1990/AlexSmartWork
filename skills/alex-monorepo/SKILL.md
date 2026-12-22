---
name: alex-monorepo
description: 为共享同一平台、包含多个产品的 Qt C++ 项目建立 monorepo 组织、构建系统与协作流程，使用 CMake 与 vcpkg。适用于组织多产品 Qt C++ 代码库、搭建共享平台构建、优化构建耗时。
metadata:
  skill_id: ALEX-MONOREPO
  version: 1.0.0
  last_updated: '2026-10-30'
  category: alex
---
# Qt C++ Monorepo 规范

## 用途

为共享同一平台、包含多个产品的 Qt C++ 项目建立 monorepo 组织、构建系统与协作流程，使用 CMake 与 vcpkg。

## 适用场景

- 组织多产品 Qt C++ 代码库（3 个以上产品）。
- 为"共享平台 + 产品应用"搭建构建系统。
- 优化 C++ 构建耗时与依赖管理。
- 为 3–10 人的 C++ 团队定义 Git 工作流。

## 覆盖范围

本 skill 覆盖：

- monorepo 结构（平台库 + 产品）
- CMake 构建组织与增量构建优化
- vcpkg 依赖管理（Manifest 模式）
- 性能优化（ccache、PCH、Ninja）

## 要求（可检验）

### 仓库结构

1. **清晰分层**：平台库放 `platform/`，产品放 `products/`
2. **CMake 层级**：根 `CMakeLists.txt` 按依赖顺序编排全部子项目。
3. **vcpkg 清单**：根`vcpkg.json` 声明所有依赖。
4. **选择性构建**：CMake 选项允许只构建某个产品，不必构建整个 monorepo。

### 构建系统

1. **增量构建**：改一个库只重建依赖它的目标。
2. **并行构建**：支持 `cmake --build --parallel`。
3. **单一平台**：目标平台只有 Windows（MSVC + Ninja），不引入 POSIX 专用 API。
4. **确定性**：相同源码加相同工具链产出相同二进制（可重现构建）。

### 依赖管理

1. **版本锁定**：`vcpkg.json` 中固定 baseline，团队使用同一套依赖版本。
2. **传递关系清晰**：平台库用 `target_link_libraries(PUBLIC)` 导出公开依赖。
3. **不污染系统**：依赖全部走 vcpkg，不依赖系统安装的库。

### 性能

1. **构建缓存**：C++ 编译启用 ccache 或 sccache。
2. **预编译头**：常用的 Qt/STL 头文件预编译。
3. **Ninja 生成器**：比 Make、MSBuild 快。
4. **基线**：常见开发机（8 核、SSD）全量重建不超过 10 分钟。

## 目录结构

```
my-qt-monorepo/
├── CMakeLists.txt                    # 根 CMake 编排
├── vcpkg.json                        # 根清单（所有依赖）
├── vcpkg-configuration.json          # baseline 与 registry 配置
├── .gitignore                        # C++/Qt 专用忽略规则
├── README.md                         # 上手说明
│
├── platform/                         # 共享平台库
│   ├── core/                         # 核心应用框架
│   │   ├── logger/                   # 模块名称（示例）
│   │   │   ├── CMakeLists.txt
│   │   │   ├── src/                  # 源代码
│   │   │   └── test/                 # 单元测试
│   │   └── config/                   # 另一个模块
│   │       ├── CMakeLists.txt
│   │       ├── src/
│   │       └── test/
│   └── utils/                        # 工具库
│       ├── string/                   # 工具模块
│       │   ├── CMakeLists.txt
│       │   ├── src/
│       │   └── test/
│       └── file/
│           ├── CMakeLists.txt
│           ├── src/
│           └── test/
│
├── products/                         # 产品应用
│   ├── product-a/
│   │   ├── CMakeLists.txt
│   │   ├── src/
│   │   │   ├── main.cpp
│   │   │   └── MainWindow.cpp
│   │   ├── resources/
│   │   │   ├── resources.qrc
│   │   │   └── icons/
│   │   └── test/
│   ├── product-b/
│   │   ├── CMakeLists.txt
│   │   ├── src/
│   │   └── test/
│   └── product-c/
│       ├── CMakeLists.txt
│       ├── src/
│       └── test/
│
├── .build/                           # 构建输出（不提交）
│   ├── debug/
│   │   ├── build-product-a/
│   │   └── build-platform-core-logger/
│   └── release/
│       ├── build-product-a/
│       └── build-product-b/
│
└── scripts/                          # 构建脚本与工具
    ├── build.ps1                     # 便捷构建封装（PowerShell）
    ├── package.ps1                   # 打包脚本
    └── codegen/                      # 代码生成器
```

## CMake 构建组织

### 根 CMakeLists.txt 模板

```cmake
cmake_minimum_required(VERSION 3.25)
project(MyQtMonorepo VERSION 1.0.0 LANGUAGES CXX)

# ============= 全局设置 =============
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

# Qt 设置
set(CMAKE_AUTOMOC ON)
set(CMAKE_AUTORCC ON)
set(CMAKE_AUTOUIC ON)

find_package(Qt6 REQUIRED COMPONENTS Core Widgets Gui Network)

# ============= 子项目 =============
# 按依赖顺序添加（平台库三层结构：platform/<分类>/<模块>/）
add_subdirectory(platform/core/logger)
add_subdirectory(platform/core/config)
add_subdirectory(platform/utils/string)
add_subdirectory(platform/utils/file)

# ============= 产品（可选择性构建） =============
option(BUILD_PRODUCT_A "Build Product A" ON)
option(BUILD_PRODUCT_B "Build Product B" ON)
option(BUILD_PRODUCT_C "Build Product C" OFF)

if(BUILD_PRODUCT_A)
    add_subdirectory(products/product-a)
endif()

if(BUILD_PRODUCT_B)
    add_subdirectory(products/product-b)
endif()

if(BUILD_PRODUCT_C)
    add_subdirectory(products/product-c)
endif()

# ============= 测试 =============
# 测试分散在各模块的 test/ 子目录中，由各模块的 CMakeLists.txt 管理
option(BUILD_TESTING "Build tests" ON)
if(BUILD_TESTING)
    enable_testing()
endif()
```

### 平台库写法

完整示例见 `templates/library.cmake`。

**三层结构**：`platform/<分类>/<模块>/CMakeLists.txt`，例如 `platform/core/logger/CMakeLists.txt`。

**要点**：

- 平台库用 `add_library(platform_core_logger STATIC)`，命名规范：`platform_<分类>_<模块>`。
- 用 `FILE_SET HEADERS` 导出头文件（CMake 3.23+）。
- 按公开性选择链接方式：`PUBLIC` 传递，`PRIVATE` 内部使用。
- 头文件路径用生成器表达式：
  ```cmake
  target_include_directories(platform_core_logger
      PUBLIC
          $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
          $<INSTALL_INTERFACE:include>
  )
  ```
- 测试在同一模块的 `test/` 子目录中：
  ```cmake
  if(BUILD_TESTING)
      add_subdirectory(test)
  endif()
  ```

### 产品应用写法

完整示例见 `templates/product.cmake`。

**要点**：

- 产品用 `add_executable(product_a)`，命名规范：全小写加下划线。
- 链接平台库：`target_link_libraries(product_a PRIVATE platform_core_logger platform_utils_string)`。
- 加 Windows 资源文件（`.rc` 图标、版本信息）。
- 用编译定义注入产品元数据：
  ```cmake
  target_compile_definitions(product_a
      PRIVATE
          PRODUCT_NAME="Product A"
          PRODUCT_VERSION="${PROJECT_VERSION}"
  )
  ```
- 产品测试在 `products/<产品名>/test/` 子目录中：
  ```cmake
  if(BUILD_TESTING)
      add_subdirectory(test)
  endif()
  ```

## vcpkg 依赖管理

### 集中式根清单管理

所有依赖在根目录的 `vcpkg.json` 中集中声明，避免多层清单的复杂性。

**根清单**（`vcpkg.json`）：

```json
{
  "name": "my-qt-monorepo",
  "version": "1.0.0",
  "dependencies": [
    "qt6-base",
    "qt6-charts",
    "qt6-svg",
    "spdlog",
    "fmt",
    "nlohmann-json",
    "sqlite3",
    "libcurl"
  ]
  "builtin-baseline": "..."
}
```

所有平台库和产品共享这套依赖。需要新依赖时，直接修改根清单并重新构建。所有开发者共用同一 baseline。

## 构建性能优化

### 1. Ninja 生成器

比 Make、MSBuild 快 **2–3 倍**：

```powershell
cmake -G Ninja -B .build/release/build-product-a
ninja -C .build/release/build-product-a
```

### 2. ccache（编译缓存，可选）

重复构建提速 **10–50 倍**，但并非必需：

```powershell

# 配置 CMake（可选参数）
cmake -B .build/release/build-product-a -DCMAKE_CXX_COMPILER_LAUNCHER=ccache

# 查看统计
ccache -s
```

⚠️ **注意**：未安装 ccache 时不要添加 `-DCMAKE_CXX_COMPILER_LAUNCHER=ccache` 参数，否则配置会失败。

### 3. 预编译头（PCH）

减少常用头文件的重复编译：

```cmake
# 在某个常用的平台库模块中（例如 platform/core/logger/CMakeLists.txt）
target_precompile_headers(platform_core_logger
    PUBLIC
    Logger.cpps
)

# 其他目标复用
target_precompile_headers(platform_utils_string REUSE_FROM platform_core_logger)
target_precompile_headers(product_a REUSE_FROM platform_core_logger)
```

## 反模式（风险）

### 仓库结构

❌ **产品代码混进平台**：破坏复用性，制造循环依赖。
✅ **平台保持纯净**：`platform/` 里不放产品逻辑。

❌ **层级过深**：`platform/core/src/internal/impl/utils/` 无法导航。
✅ **扁平结构**：最多 3 层，如 `platform/core/src/`。

### CMake

❌ **用通配符收集源文件**：`file(GLOB ...)` 在重新配置前看不到新文件。
✅ **显式列出源文件**：全部写进 `target_sources()`。

❌ **全局头文件路径**：`include_directories()` 会泄漏到所有目标。
✅ **按目标设置**：`target_include_directories(platform_core ...)`。

❌ **靠链接顺序绕过**：手工调整 `-l` 顺序消除未定义引用。
✅ **修正依赖关系**：正确使用 `target_link_libraries()` 的 PUBLIC/PRIVATE。

### vcpkg

❌ **依赖系统库**：不走 vcpkg 的 `find_package(Qt6)` 会导致版本混乱。
✅ **全部走 vcpkg**：团队版本一致。

❌ **baseline 不提交**：各人用不同 vcpkg 版本。
✅ **全部走 vcpkg**：锁定 baseline。

### 性能

❌ **不用缓存**：每次都从零重建。
✅ **启用 ccache**：本地重建提速 10–50 倍。

❌ **串行构建**：16 核机器只用 1 核。
✅ **并行构建**：`cmake --build build-<branch> --parallel`。

## 验收清单

宣布 monorepo 搭建完成前逐项确认：

- [ ] 仓库按三层结构组织：`platform/<分类>/<模块>/` 和 `products/<产品>/`
- [ ] 根 `CMakeLists.txt` 存在并编排全部子项目（按三层结构添加子目录）
- [ ] 根目录有 `vcpkg.json` 集中声明所有依赖, 锁定 baseline
- [ ] `.gitignore` 排除 `.build/`、`wt-*/`、`vcpkg_installed/`、IDE 文件
- [ ] 改一个模块的源码只重建依赖它的目标
- [ ] 平台库已启用预编译头
- [ ] 测试分散在各模块 `test/` 子目录中

## 参考

- CMake 文档：[https://cmake.org/documentation/](https://cmake.org/documentation/)
- vcpkg 文档：[https://vcpkg.io/](https://vcpkg.io/)
- Qt CMake 集成：[https://doc.qt.io/qt-6/cmake-get-started.html](https://doc.qt.io/qt-6/cmake-get-started.html)
- Google C++ Style Guide（构建系统部分）
- CppCon 关于构建系统与 monorepo 的演讲

## 模板

本 skill 在 `templates/` 目录提供以下模板：

- `library.cmake`：平台库 CMakeLists.txt（三层结构）
- `product.cmake`：产品应用 CMakeLists.txt
