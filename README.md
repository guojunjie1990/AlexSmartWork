# AlexSmartWork

可独立安装的 Agent Skills 集合。

| 技能 | 用途 |
| :--- | :--- |
| `alex-smart-work` | 多 Agent 调度、worktree 隔离、boardctl 状态机与合流门禁。 |
| `alex-monorepo` | 多产品 Qt C++ monorepo 结构、CMake 与 vcpkg 规范。 |
| `alex-prototype2ui` | 将原型图确定性转换为 Qt Designer `.ui` 文件与界面清单。 |

## 安装

通过 Magpie 添加本 GitHub 仓库，选择 `alex-smart-work`。Magpie 按 `skills/<name>/SKILL.md` 发现技能，并将所选技能安装为独立目录。

也可使用 Skills CLI 安装整个集合并按需选择技能：

```bash
npx skills add <owner>/AlexSmartWork
```

只安装 `alex-smart-work` 时：

```bash
npx skills add <owner>/AlexSmartWork@alex-smart-work
```

将 `<owner>` 替换为实际 GitHub 所有者。技能源路径为 `skills/alex-smart-work`，仓库根目录不再是技能入口。

## 仓库结构

```text
skills/
└── <skill-name>/
    ├── SKILL.md          # 技能入口，frontmatter.name 与目录名一致
    ├── references/       # 按需读取的配置和参考文档
    ├── scripts/          # 角色契约和 boardctl 命令模板
    └── bin/              # 可选：技能自带工具
```

新增技能时，在 `skills/` 下新建独立目录，不把第二个 `SKILL.md` 放回仓库根目录。技能通过自身目录内的相对路径引用资源，运行时用实际安装目录替换 `<skill-dir>`。

## 开发

```bash
bash skills/alex-smart-work/build.sh
cd skills/alex-smart-work/cmd/boardctl && go test ./...
```

`boardctl` 源码位于 `skills/alex-smart-work/cmd/boardctl/`；角色派发契约、boardctl 命令模板和 `route-model.py` 位于 `skills/alex-smart-work/scripts/`。Windows 使用 `skills/alex-smart-work/build.ps1`。仅构建 Windows amd64 和 macOS Apple Silicon arm64，不提供 macOS Intel amd64。推送到 `main` 后，GitHub Actions 会构建并把这两个二进制提交回仓库；标签构建会将二进制附到 GitHub Release。
