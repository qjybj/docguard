# GitHub 访问与推送

> 2026-11-04 实测：网络**通但不稳**。这份文档给出不改全局配置的几种方案，选一个再执行。

## 一、实测结果

| 目标 | 结果 |
|---|---|
| `github.com:443` TCP | ✅ 可连 |
| `github.com:22` TCP | ✅ 可连 |
| `ssh.github.com:443` TCP | ✅ 可连 |
| `https://github.com` 请求 | ⚠️ 同一分钟内一次 200、一次超时 |
| `gitee.com:443` | ✅ 可连 |

结论：不是"完全上不去"，而是 HTTPS 链路抖动。**优先走 SSH over 443**，绕开 HTTPS 的抖动。

## 二、方案对比

| 方案 | 改动范围 | 适合场景 | 风险 |
|---|---|---|---|
| **A. SSH over 443** | `~/.ssh/config` + GitHub 账号公钥 | 日常 clone/push/PR | 低，推荐 |
| B. 单次命令代理 | 仅该条命令 | 已有代理软件 | 低，需知道端口 |
| C. 镜像 clone + 网页提 PR | 无 | 前几个文档类 PR | 无，但网页操作效率低 |
| D. Gitee 镜像 | 独立仓库 | 备份/展示 | 不能替代上游 PR |

## 三、方案 A：SSH over 443（推荐）

```powershell
# 1. 检查是否已有密钥
Get-ChildItem $HOME\.ssh

# 2. 没有则生成（邮箱换成你的 GitHub 邮箱）
ssh-keygen -t ed25519 -C "your@email.com"

# 3. 写入 ~/.ssh/config（只影响 SSH，不动 git 全局配置）
#    Host github.com
#      HostName ssh.github.com
#      Port 443
#      User git

# 4. 把 ~/.ssh/id_ed25519.pub 内容加到 GitHub → Settings → SSH and GPG keys

# 5. 测试
ssh -T git@github.com
# 成功会显示：Hi <username>! You've successfully authenticated...
```

> 这一步会修改用户目录下的 `~/.ssh/`，**不涉及 DSH 运行环境**，但属于账号安全配置，需你确认后我再执行。

## 四、方案 B：单次命令代理

```powershell
git -c http.proxy=http://127.0.0.1:7890 clone https://github.com/xxx/yyy.git
```

只对当前命令生效，不写 `--global`。需要你提供本地代理端口。

## 五、方案 C：镜像 + 网页

- 克隆加速：`https://kkgithub.com/<owner>/<repo>.git`（只读镜像，不要 push）
- 小改动（文档、翻译、错别字）直接在 GitHub 网页 `Edit` → `Propose changes`，自动 fork + 建 PR，完全不依赖本地网络质量。
- **前 3 个 PR 建议都用这种方式**，先把 5 个 PR 的数量压力卸掉。

## 六、明确不做的事

- ❌ `git config --global http.proxy ...`：全局代理会拖慢所有仓库，且换网络后到处报错。
- ❌ 改 `hosts` 文件：容易失效，且影响其他服务。
- ❌ `http.sslVerify=false`：安全风险，且部分项目 CI 会拒绝。
- ❌ 把 Token 写进仓库或脚本。

## 七、需要你确认

1. 本机是否已有代理软件？端口是多少？
2. 是否同意我配置 `~/.ssh/config` 并生成密钥？（只改用户目录，不动 DSH）
3. GitHub 用户名是什么？（用于拼 fork 地址与远程 URL）
4. 是否已有可用的 Personal Access Token？（走 HTTPS 时需要）
