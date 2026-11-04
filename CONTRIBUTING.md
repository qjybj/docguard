# 贡献指南

## 分支

- `main` 受保护，**不允许直接 push**。
- 从 `main` 开分支：
  - `feat/<模块>-<简述>`，如 `feat/rules-zh-punct`
  - `fix/<问题>-<简述>`，如 `fix/cli-encoding`
  - `docs/<主题>`，如 `docs/team-roles`

## 提交信息

格式：`type(scope): 描述`

| type | 用途 |
|---|---|
| feat | 新功能 |
| fix | 修 bug |
| docs | 文档 |
| test | 测试 |
| refactor | 重构（不改行为） |
| chore | 构建、依赖、杂项 |

示例：

```
feat(rules): 增加全角标点检测
fix(convert): 处理含中文空格的路径
docs(readme): 补充安装步骤
```

## Pull Request

1. 关联 issue：描述里写 `Closes #12`。
2. 说明三件事：**改了什么、为什么改、怎么验证**。
3. 至少 1 人 review 通过才能合并。
4. UI / 报告类改动附截图。
5. 不夹带无关改动（不要顺手格式化整个文件）。

## 代码约定

- Python 3.11+，类型注解尽量补全。
- 每条规则必须有对应测试；新增规则要更新 `docs/规则清单.md`。
- 提交前本地跑：`ruff check .` 与 `pytest`（工具链搭好后生效）。
- 不提交依赖、构建产物、大文件（见 `.gitignore`）。

## 评审约定

- 24 小时内给第一次反馈，哪怕只是"我明天看"。
- 就事论事，不评价人。
- 作者负责合并前的最后一次自检。

## 上游贡献

向上游项目提 PR 时，遵守对方 `CONTRIBUTING`；我们的仓库流程不适用于上游。
记录到 `contributions/PR追踪.md`。
