# AlexSmartWork 开发约定

本仓库是多技能集合，不是单个技能目录。

- 每个技能位于 `skills/<skill-name>/`，入口必须是该目录下的 `SKILL.md`。
- `SKILL.md` 的 `frontmatter.name` 必须与父目录同名。
- 技能的 `references`、`scripts`、`bin` 等私有资源放在技能目录内；不放在仓库根目录。
- 文档使用相对技能目录的路径；示例中的 `<skill-dir>` 指实际安装后的技能目录。
- 修改 `alex-smart-work` 的 boardctl 后，运行 `cd skills/alex-smart-work/cmd/boardctl && go test ./...` 和 `bash skills/alex-smart-work/build.sh`；生成的二进制不入库。
- 保持文本文件为 LF 行尾，文件末尾保留一个换行。
- 不将 `.agent_work/`、`.agent_temp/` 或本地数据库提交到仓库。
