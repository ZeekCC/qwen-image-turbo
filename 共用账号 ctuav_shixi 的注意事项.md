公司要求在网页上直接选择ctuav\_shixi的账号，点击登录，后续服务器使用，都在/data\_2/shixi/shixi\_xxxx/创建自己的目录，在目录中操作。（4A 审计要求所有登录行为留痕），同一从账号、各自在自己目录工作。我已经在/data\_2/shixi/shixi\_gaoang（以`pwd` 实际输出为准）建好自己的目录，日常注意：

- 只在自己目录下操作 ，不要动别人的`shixi_xxx` 目录和公共目录
- 不要随意改密码或环境变量 （`.bashrc` 、`conda` 全局配置等），会影响所有共用这个账号的实习生
- 所有需要的开发环境都装在自己目录内。
- 长时间任务用`screen` /`tmux` ，会话名加自己前缀（如`gaogang_train` ）避免冲突；跑训练前看哪张显卡卡空闲，多人共用时尽量错开

---

# 本地与服务器 Git 同步

## 1. 前提与分工

- 服务器（203.83.237.175）**可以访问 GitHub**（2026-12-01 实测 `git ls-remote` 返回正常，`exit=0`），因此使用标准 `git clone` / `git pull`，不需要 bundle
- **本地是唯一作者，服务器只拉取不推送**，服务器上不需要任何 GitHub 凭据（仓库是 Public，拉取免认证）
- **本地 git 命令由 AI 执行**，用户只需说一句「同步」
- **用户负责**：在服务器 Xshell 里执行 `git pull`
- 连接方式：Xshell 经堡垒机（`220.154.4.213:10022`）登录，需账号、密码、短信验证码

## 2. 固定路径与目录分工

| 用途 | 本地 Windows | 服务器 Linux |
| --- | --- | --- |
| 仓库 | `E:\job\qwen-image-turbo` | `/data_2/shixi/shixi_gaoang/projects/qwen-image-turbo` |
| 远端 | `https://github.com/ZeekCC/qwen-image-turbo.git` | 同左 |

服务器个人目录结构：

```
shixi_gaoang/
├── projects/qwen-image-turbo/   ← 代码仓库（git 管理）
├── environments/                 ← conda 环境
├── datasets/                     ← 数据集
├── logs/                         ← 训练日志
└── scripts/                      ← 运维脚本
```

顶层目录名是 `shixi_gaoang`（`gao` + `ang`），不是 `gaogang`。

## 3. 首次搭建（只做一次）

```bash
cd /data_2/shixi/shixi_gaoang/projects
git clone https://github.com/ZeekCC/qwen-image-turbo.git
cd /data_2/shixi/shixi_gaoang/projects/qwen-image-turbo
git config --local user.name "ZeekCC"
git config --local user.email "282757279+ZeekCC@users.noreply.github.com"
git log --oneline -3
```

`--local` 必须用：共用账号的 `~/.gitconfig` 是所有人的共享配置，用 `--global` 会污染别人。

成功标志：`git log --oneline` 能看到 AI 报给你的那个提交号。

## 4. 日常同步

### 4.1 本地提交推送（AI 执行，你只需说「同步」）

```powershell
cd E:\job\qwen-image-turbo
git add -A
git commit -m "改动说明"
git push
```

AI 完成后会给你**新提交号**。

### 4.2 服务器拉取（固定命令）

```bash
cd /data_2/shixi/shixi_gaoang/projects/qwen-image-turbo && git pull && git log --oneline -3
```

提交号与 4.1 中 AI 给的一致即同步成功。提示 `Already up to date.` 属正常，表示本地没有新提交。

## 5. 排错

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| `cd: No such file or directory` | 路径写错 | `pwd` 确认当前位置，`ls /data_2/shixi` 核对 |
| `--local can only be used inside a git repository` | 还没进仓库目录 | 先 `cd .../projects/qwen-image-turbo` |
| `fatal: not a git repository` | 不在仓库目录 | `cd` 到仓库根目录 |
| `git pull` 报 `Your local changes would be overwritten` | 服务器上的跟踪文件被改过 | `git checkout -- .` 丢弃改动后重拉 |
| `Could not resolve host` / `Connection timed out` | 服务器网络变化 | 先测 `git ls-remote https://github.com/ZeekCC/qwen-image-turbo.git`，不通则改用第 7 节 bundle 备用方案 |
| `Authentication failed` | 误用了需要认证的私有地址 | 确认地址是 `https://github.com/ZeekCC/qwen-image-turbo.git`（Public，免认证） |

## 6. 哪些东西不进 Git

模型权重、数据集、conda 环境、日志、输出目录都不入库，`.gitignore` 已覆盖。这类大文件用 `rz -be` / `sz -be` 单独传。

## 7. 备用方案：服务器连不上 GitHub 时

若哪天出网被收紧，可在本地打包后用 4A 安全文件夹中转（注意：安全文件夹禁止 `.bundle` 后缀，故命名为 `.bundle.txt`）。

本地：

```powershell
cd E:\job\qwen-image-turbo
git bundle create sync.bundle.txt main
```

上传到 4A「安全文件夹」→ `qwen-project`，然后在服务器：

```bash
cd /data_2/shixi/shixi_gaoang && rm -f sync.bundle.txt && rz -be
cd projects/qwen-image-turbo && git fetch /data_2/shixi/shixi_gaoang/sync.bundle.txt main && git merge --ff-only FETCH_HEAD
```

首次用 bundle 建仓库时：`git clone /data_2/shixi/shixi_gaoang/sync.bundle.txt qwen-image-turbo`。
