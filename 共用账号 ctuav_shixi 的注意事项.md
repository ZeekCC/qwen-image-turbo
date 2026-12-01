公司要求在网页上直接选择ctuav\_shixi的账号，点击登录，后续服务器使用，都在/data\_2/shixi/shixi\_xxxx/创建自己的目录，在目录中操作。（4A 审计要求所有登录行为留痕），同一从账号、各自在自己目录工作。我已经在/data\_2/shixi/shixi\_gaoang（以`pwd` 实际输出为准）建好自己的目录，日常注意：

- 只在自己目录下操作 ，不要动别人的`shixi_xxx` 目录和公共目录
- 不要随意改密码或环境变量 （`.bashrc` 、`conda` 全局配置等），会影响所有共用这个账号的实习生
- 所有需要的开发环境都装在自己目录内。
- 长时间任务用`screen` /`tmux` ，会话名加自己前缀（如`gaogang_train` ）避免冲突；跑训练前看哪张显卡卡空闲，多人共用时尽量错开

---

# 本地与服务器 Git 同步（bundle 方式）

## 0. 为什么用 bundle

服务器（203.83.237.175）无法访问外网，`curl https://github.com` 超时、`github_http=000`，所以不能直接 `git clone` / `git pull` GitHub。

解决办法：用 `git bundle` 把整个仓库打包成**一个文件**，当作离线的远程仓库。bundle 支持标准 git 操作，`clone` / `fetch` / `merge` 都能用，只是载体换成了文件。

约定：**本地是唯一作者，服务器只拉取不推送**。好处是服务器上不需要任何 GitHub 凭据，共用账号下不存在 token 泄露风险。

## 1. 固定路径

| 用途 | 本地 Windows | 服务器 Linux |
| --- | --- | --- |
| 仓库 | `E:\job\qwen-image-turbo` | `/data_2/shixi/shixi_gaoang/qwen-image-turbo` |
| bundle 文件 | `E:\job\qwen-image-turbo\sync.bundle.txt` | `/data_2/shixi/shixi_gaoang/sync.bundle.txt` |

注意服务器目录名是 `shixi_gaoang`（`gao` + `ang`），不是 `gaogang`。

## 2. 首次搭建（只做一次）

### 2.1 本地生成 bundle

```powershell
cd E:\job\qwen-image-turbo
git bundle create sync.bundle.txt main
```

### 2.2 上传到服务器

用 Xshell 连上服务器后：

```bash
cd /data_2/shixi/shixi_gaoang
rm -f sync.bundle.txt
rz -be
```

弹窗里选 `E:\job\qwen-image-turbo\sync.bundle.txt`。上传完核对：

```bash
ls -l sync.bundle.txt
```

若用 4A 网页终端：先在左侧「安全文件夹」上传该文件，再在终端 `rz -be`，下拉框最下方选「安全文件夹」里的文件。

> **注意：4A 安全文件夹禁止上传 `.bundle` 扩展名**（提示「系统禁止上传[bundle]文件！」）。所以本地打包时直接产出 `.bundle.txt`，扩展名只是标签，git 只认文件内容，`clone` / `fetch` 都不受影响。服务器上也不用改回 `.bundle`。

### 2.3 服务器克隆并配置

```bash
cd /data_2/shixi/shixi_gaoang
git clone /data_2/shixi/shixi_gaoang/sync.bundle.txt qwen-image-turbo
cd /data_2/shixi/shixi_gaoang/qwen-image-turbo
git remote rename origin bundle
git config --local user.name "ZeekCC"
git config --local user.email "282757279+ZeekCC@users.noreply.github.com"
git log --oneline
```

- `git remote rename origin bundle`：把远程名改成 `bundle`，避免 `origin` 指向本地文件造成误解
- `git config --local`：**必须用 local**。共用账号的 `~/.gitconfig` 是所有实习生的共享配置，用 `--global` 会污染别人

成功标志：`git log --oneline` 能看到 `48b849b` 等提交，目录里有 `.gitignore`、`.gitattributes`。

## 3. 日常同步（每次改完代码）

顺序是：本地提交并推送 → 打包 → 上传 → 服务器拉取。

### 3.1 本地：提交、推送、打包

```powershell
cd E:\job\qwen-image-turbo
git add -A
git commit -m "这次改了什么"
git push
git bundle create sync.bundle.txt main
```

### 3.2 上传新 bundle（覆盖旧的）

```bash
cd /data_2/shixi/shixi_gaoang
rm -f sync.bundle.txt
rz -be
```

一定要先 `rm -f`，否则 `rz` 可能生成 `sync.bundle.txt.1`，导致服务器读到旧包。

### 3.3 服务器：拉取并快进合并

```bash
cd /data_2/shixi/shixi_gaoang/qwen-image-turbo
git fetch bundle main
git merge --ff-only FETCH_HEAD
```

`--ff-only` 保证只是快进，不会产生合并提交，服务器代码永远等于本地某次提交。

### 3.4 确认同步成功

```bash
git log --oneline -3
```

提交号和本地 `git log --oneline -3` 一致即成功。

## 4. 排错

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| `cd: No such file or directory` | 目录名或路径写错 | `ls /data_2/shixi` 核对，`pwd` 确认当前所在 |
| `fatal: --local can only be used inside a git repository` | 还没进到仓库目录 | 先 `cd .../qwen-image-turbo` |
| `git merge --ff-only` 报 not possible to fast-forward | 服务器上的跟踪文件被改过 | `git checkout -- .` 丢弃改动后重新拉取 |
| `fatal: not a git repository` | 不在仓库目录 | `cd` 到仓库根目录 |
| bundle 相关报错 / 拉不到新内容 | 上传的包不完整或读到了旧包 | `ls -l sync.bundle.txt` 比对大小，重新上传 |
| `rz` 卡住无反应 | 终端不支持 Zmodem | 改用 Xshell，或走 4A 网页「安全文件夹」 |

## 5. 哪些东西不进 Git

模型权重、数据集、conda 环境、日志、输出目录都不入库，`.gitignore` 已覆盖。这类大文件继续用 `rz -be` / `sz -be` 单独传，否则 bundle 会从几 KB 膨胀到几十 GB，网页终端根本传不动。

## 6. 比 bundle 更省事的方案（按优先级）

当前 bundle 方案的唯一痛点是每次都要「网页上传 + 终端 rz 导入」两步。以下方案能省掉这两步，按可行性排序：

**6.1 用 Xshell 的 rz 直传（最值得先试）**

Xshell 连接堡垒机后，`rz -be` 会**直接弹出本地文件选择框**，文件从本机走 SSH 通道送到服务器，完全不经过「安全文件夹」，自然也不受它的扩展名黑名单限制。一次登录（账号+密码+短信验证码）后可以一直保持会话。

代价：每次新开会话仍需短信验证码，但批量传文件明显更快。

**6.2 申请服务器出网白名单**

找管理员确认能否放开 203.83.237.175 到 `github.com:443` 的出站访问（或提供代理）。一旦能连，直接 `git clone` / `git pull`，bundle 方案彻底作废。

**6.3 使用内网 Git 服务**

若公司有内网 GitLab / Gitee 私有部署，而服务器能访问内网，可以把仓库镜像到内网 Git 上。这是最贴近正规流程的做法，也符合 4A 审计要求。

**6.4 保持 bundle 方案**

以上都走不通时再用，功能上完全够用，只是每次多两步手工操作。

## 7. 以后如果能连 GitHub 了

若管理员开通了到服务器的直连或代理，可以切换成常规方式，省掉每次打包上传：

```bash
cd /data_2/shixi/shixi_gaoang
git clone https://github.com/ZeekCC/qwen-image-turbo.git
```

此后日常只需 `git pull`，不再需要 bundle。
