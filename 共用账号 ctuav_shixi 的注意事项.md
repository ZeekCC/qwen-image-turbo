公司要求在网页上直接选择ctuav\_shixi的账号，点击登录，后续服务器使用，都在/data\_2/shixi/shixi\_xxxx/创建自己的目录，在目录中操作。（4A 审计要求所有登录行为留痕），同一从账号、各自在自己目录工作。我已经在/data\_2/shixi/shixi\_gaoang（以`pwd` 实际输出为准）建好自己的目录，日常注意：

- 只在自己目录下操作 ，不要动别人的`shixi_xxx` 目录和公共目录
- 不要随意改密码或环境变量 （`.bashrc` 、`conda` 全局配置等），会影响所有共用这个账号的实习生
- 所有需要的开发环境都装在自己目录内。
- 长时间任务用`screen` /`tmux` ，会话名加自己前缀（如`gaogang_train` ）避免冲突；跑训练前看哪张显卡卡空闲，多人共用时尽量错开

---

# 本地与服务器 Git 同步

## 1. 前提与分工

- 服务器（203.83.237.175）**无外网**，连不上 GitHub，所以用 `git bundle` 把仓库打包成一个文件，当作离线的远程仓库
- **本地是唯一作者，服务器只拉取不推送**，因此服务器上不需要任何 GitHub 凭据
- **本地那几条 git 命令由 AI 执行**，用户只需说一句「同步」
- **用户负责**：网页端上传文件 + 在服务器终端执行命令
- 4A 安全文件夹**禁止上传 `.bundle` 后缀**（提示「系统禁止上传[bundle]文件！」），所以统一命名为 `sync.bundle.txt`。git 只认文件内容，不看扩展名，服务器上不用改回 `.bundle`

## 2. 固定路径与目录分工

| 用途 | 本地 Windows | 服务器 Linux |
| --- | --- | --- |
| 仓库 | `E:\job\qwen-image-turbo` | `/data_2/shixi/shixi_gaoang/projects/qwen-image-turbo` |
| 同步包 | `E:\job\qwen-image-turbo\sync.bundle.txt` | `/data_2/shixi/shixi_gaoang/sync.bundle.txt` |

服务器个人目录结构：

```
shixi_gaoang/
├── projects/qwen-image-turbo/   ← 代码仓库（git 管理）
├── environments/                 ← conda 环境
├── datasets/                     ← 数据集
├── logs/                         ← 训练日志
├── scripts/                      ← 运维脚本
└── sync.bundle.txt               ← 同步包（临时）
```

顶层目录名是 `shixi_gaoang`（`gao` + `ang`），不是 `gaogang`。仓库统一放在 `projects/` 下，方便以后扩展多个项目。

## 3. 首次搭建（只做一次）

### 3.1 本地打包（AI 执行）

```powershell
cd E:\job\qwen-image-turbo
git bundle create sync.bundle.txt main
```

### 3.2 网页上传

4A → 左侧「安全文件夹」→ 个人文件夹 → `qwen-project` →「上传」→ 选 `E:\job\qwen-image-turbo\sync.bundle.txt`

### 3.3 服务器导入并初始化

```bash
cd /data_2/shixi/shixi_gaoang
rm -f sync.bundle.txt
rz -be
```

`rz` 后在下拉框选最下方的「安全文件夹」，再选 `qwen-project` 里的 `sync.bundle.txt`。核对：

```bash
ls -l sync.bundle.txt
```

然后克隆并配置：

```bash
cd /data_2/shixi/shixi_gaoang/projects
git clone /data_2/shixi/shixi_gaoang/sync.bundle.txt qwen-image-turbo
cd /data_2/shixi/shixi_gaoang/projects/qwen-image-turbo
git remote rename origin bundle
git config --local user.name "ZeekCC"
git config --local user.email "282757279+ZeekCC@users.noreply.github.com"
git log --oneline
```

`git remote rename origin bundle` 不能省，否则 `origin` 会指向本地文件。`--local` 必须用，共用账号的 `~/.gitconfig` 是所有人的，用 `--global` 会污染别人。

成功标志：`git log --oneline` 能看到 AI 报给你的那个提交号。

## 4. 日常同步

### 4.1 本地提交打包（AI 执行，你只需说「同步」）

```powershell
cd E:\job\qwen-image-turbo
git add -A
git commit -m "改动说明"
git push
git bundle create sync.bundle.txt main
```

AI 完成后会给你**新提交号**和**文件字节数**。

### 4.2 上传新包

先删掉安全文件夹里旧的 `sync.bundle.txt`，再上传 `E:\job\qwen-image-turbo\sync.bundle.txt`。

### 4.3 服务器拉取

固定命令，每次不变：

```bash
cd /data_2/shixi/shixi_gaoang
rm -f sync.bundle.txt
rz -be
cd /data_2/shixi/shixi_gaoang/projects/qwen-image-turbo
git fetch bundle main
git merge --ff-only FETCH_HEAD
git log --oneline -3
```

单行版（任一步失败自动停止）：

```bash
cd /data_2/shixi/shixi_gaoang && rm -f sync.bundle.txt && rz -be && cd projects/qwen-image-turbo && git fetch bundle main && git merge --ff-only FETCH_HEAD && git log --oneline -3
```

`rm -f` 不能省，否则 `rz` 可能生成 `sync.bundle.txt.1`，读到旧包。`--ff-only` 保证只快进，不产生合并提交。提示 `Already up to date.` 属正常，表示没有新内容。

提交号与 4.1 中 AI 给的一致即同步成功。

## 5. 排错

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| `cd: No such file or directory` | 路径写错 | `pwd` 确认当前位置，`ls /data_2/shixi` 核对 |
| `--local can only be used inside a git repository` | 还没进仓库目录 | 先 `cd .../projects/qwen-image-turbo` |
| `fatal: not a git repository` | 不在仓库目录 | `cd` 到仓库根目录 |
| `merge --ff-only` 报 not possible to fast-forward | 服务器上的跟踪文件被改过 | `git checkout -- .` 丢弃改动后重拉 |
| 拉不到新内容 | 上传了旧包或包不完整 | `ls -l sync.bundle.txt` 比对字节数，重新上传 |
| 上传被拒「禁止上传[bundle]文件」 | 扩展名是 `.bundle` | 确认文件名是 `sync.bundle.txt` |

## 6. 哪些东西不进 Git

模型权重、数据集、conda 环境、日志、输出目录都不入库，`.gitignore` 已覆盖。这类大文件用 `rz -be` / `sz -be` 单独传，否则包会从几 KB 膨胀到几十 GB。
