#!/usr/bin/env bash
# 一次性环境准备（幂等）：conda 环境 → torch_npu → diffusers → 权重（diffusers 目录格式）。
#
# 用法：
#   bash scripts/bootstrap.sh --check                       # 只体检，不改任何东西
#   TORCH_NPU_WHEEL=/path/torch_npu-xxx.whl bash scripts/bootstrap.sh
#   TORCH_NPU_WHEEL=https://.../torch_npu-xxx.whl bash scripts/bootstrap.sh
#
# torch_npu 的版本必须和机器的 CANN 匹配，脚本不替你猜：
# 没给 TORCH_NPU_WHEEL 且当前环境 import torch_npu 失败时，只打印该查什么，然后退出。

set -u

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
# 服务器专属路径（不入库）：存在则覆盖下面的默认值
if [ -f "$REPO_DIR/scripts/env.local.sh" ]; then
    # shellcheck disable=SC1091
    . "$REPO_DIR/scripts/env.local.sh"
fi

ROOT="${ROOT:-${DATA_ROOT:-/data_1/shixi/shixi_gaoang}}"
ENV_PREFIX="${ENV_PREFIX:-$ROOT/environments/qwen-npu}"
MODEL_DIR="${MODEL_DIR:-$ROOT/models/Qwen-Image-2.1-Turbo}"
MODEL_ID="${MODEL_ID:-Qwen/Qwen-Image-2.1-Turbo}"

# 把 pip/conda 缓存与临时目录全部指向数据盘：
# 根分区只剩几 G，pip 解压 torch（约 1 G）+ conda 包缓存足以把 / 撑满，影响全机所有人。
CACHE_ROOT="${CACHE_ROOT:-$ROOT/.cache}"
mkdir -p "$CACHE_ROOT"/{pip,conda_pkgs,tmp,modelscope,huggingface}
export PIP_CACHE_DIR="$CACHE_ROOT/pip"
export CONDA_PKGS_DIRS="$CACHE_ROOT/conda_pkgs"
export TMPDIR="$CACHE_ROOT/tmp"
export MODELSCOPE_CACHE="$CACHE_ROOT/modelscope"
export HF_HOME="$CACHE_ROOT/huggingface"

# pip 默认走官方 PyPI，国内常见 10~50 kB/s。用国内镜像（可用 PIP_INDEX_URL 覆盖）。
# 注意用环境变量而不是 pip config：共用账号的 ~/.config/pip/pip.conf 会影响所有实习生。
export PIP_INDEX_URL="${PIP_INDEX_URL:-https://pypi.tuna.tsinghua.edu.cn/simple}"
export PIP_DEFAULT_TIMEOUT="${PIP_DEFAULT_TIMEOUT:-60}"
CHECK_ONLY=0
[ "${1:-}" = "--check" ] && CHECK_ONLY=1

say() { printf '\n== %s ==\n' "$1"; }

say "0. 机器信息"
uname -m
npu-smi info 2>/dev/null | head -6 || echo "npu-smi 不可用"
echo "CANN: $(head -3 /usr/local/Ascend/ascend-toolkit/latest/version.cfg 2>/dev/null | tr '\n' ' ')"
echo "目标盘: $(df -h "$(dirname "$MODEL_DIR")" 2>/dev/null | tail -1)"
echo "家目录: $(df -h "$HOME" | tail -1)"

if [ "$CHECK_ONLY" = "1" ]; then
    say "1. 现有环境"
    echo "conda env: $([ -d "$ENV_PREFIX" ] && echo 已建 || echo 未建)（$ENV_PREFIX）"
    echo "模型目录: $([ -f "$MODEL_DIR/model_index.json" ] && echo 就绪 || echo 缺失)（$MODEL_DIR）"
    du -sh "$MODEL_DIR" 2>/dev/null || true
    python -c "import torch, torch_npu; print('torch', torch.__version__, 'torch_npu', torch_npu.__version__, 'npu', torch.npu.is_available())" 2>/dev/null \
        || echo "当前 python 没有可用的 torch_npu（需指定 TORCH_NPU_WHEEL）"
    python -c "import diffusers; from diffusers import QwenImage21Pipeline; print('diffusers', diffusers.__version__, 'QwenImage21Pipeline ok')" 2>/dev/null \
        || echo "diffusers 缺少 QwenImage21Pipeline（需源码版）"
    command -v tmux >/dev/null 2>&1 && echo "tmux: $(tmux -V)" || echo "tmux: 未安装（conda install -c conda-forge tmux）"
    exit 0
fi

say "1. conda 环境"
if [ -d "$ENV_PREFIX" ]; then
    echo "已存在：$ENV_PREFIX"
else
    conda create -p "$ENV_PREFIX" python=3.10 -y || { echo "conda create 失败"; exit 1; }
fi
# shellcheck disable=SC1091
eval "$(conda shell.bash hook)"
conda activate "$ENV_PREFIX" || { echo "激活失败"; exit 1; }

say "2. torch + torch_npu"
# torchvision 与 torch 严格配套：Qwen3-VL 的 processor 导入时会检查它
case "${TORCH_VERSION:-2.7.1}" in
    2.7.*) TV_VERSION="0.22.1" ;;
    2.1.*) TV_VERSION="0.16.1" ;;
    *)     TV_VERSION="" ;;
esac
# torch_npu 导入时会 import yaml / numpy，但它不会自动带这些依赖，缺了会报
# "Failed to load the backend extension: torch_npu"，看起来像驱动问题，其实只是缺包。
# numpy 必须 < 2：CANN 8.2.RC1 的 TBE/AOE Python 适配层还在用 np.float_，
# NumPy 2.x 删了这个符号，会在 NPU 初始化时报 SetPrecisionMode 500001 / GEInitialize failed。
# scipy/absl-py/cffi/protobuf/sympy 也是该适配层的依赖，缺任何一个都是同一个 500001。
pip install -q "numpy<2" pyyaml decorator attrs psutil \
    "scipy==1.13.1" absl-py cffi protobuf sympy || exit 1
if python -c "import torch, torch_npu" 2>/dev/null; then
    python -c "import torch, torch_npu; print('已有：torch', torch.__version__, 'torch_npu', torch_npu.__version__)"
else
    if [ -z "${TORCH_NPU_WHEEL:-}" ] && [ -z "${TORCH_NPU_PKG:-}" ]; then
        cat <<'EOF'
当前环境没有可用的 torch_npu，脚本不会自己猜版本。

CANN 8.2.RC1 的官方配套是 torch 2.7.1 + torch_npu 2.7.1.post6，二选一：

  # 方式一：直接给包名（PyPI 能拉到就用这个）
  TORCH_NPU_PKG="torch-npu==2.7.1.post6" bash scripts/bootstrap.sh

  # 方式二：给本地/内网 whl
  TORCH_NPU_WHEEL=/path/to/torch_npu-2.7.1.post6-cp310-cp310-linux-aarch64.whl bash scripts/bootstrap.sh

拉不到 2.7.1 时退回旧线：torch 2.1.0 + torch-npu 2.1.0.post13（同属 CANN 8.0~8.2 可用区间，
但新版 diffusers 可能要求更高 torch）。
EOF
        exit 2
    fi
    pip install "torch==${TORCH_VERSION:-2.7.1}" || exit 1
    if [ -n "${TORCH_NPU_PKG:-}" ]; then
        pip install "$TORCH_NPU_PKG" || exit 1
    else
        pip install "$TORCH_NPU_WHEEL" || exit 1
    fi
    python -c "import torch, torch_npu; assert torch.npu.is_available(); print('npu ok')" || {
        echo "torch_npu 装了但 NPU 不可用，先别继续"; exit 1; }
fi

if ! python -c "import torchvision" 2>/dev/null; then
    if [ -n "$TV_VERSION" ]; then
        pip install "torchvision==$TV_VERSION" || exit 1
    else
        pip install torchvision || exit 1
    fi
fi
python -c "import torchvision; print('torchvision', torchvision.__version__)" || exit 1

say "3. diffusers + transformers"
# 先试 PyPI 发布版（走国内镜像，几秒）；只有发布版缺 QwenImage21Pipeline 时才退回源码克隆。
pip install -U diffusers || exit 1
if ! python -c "from diffusers import QwenImage21Pipeline" 2>/dev/null; then
    if [ "${ALLOW_SOURCE_BUILD:-0}" = "1" ]; then
        echo "显式允许源码安装，开始克隆 GitHub（可能很慢）"
        pip install "git+https://github.com/huggingface/diffusers.git" || exit 1
    else
        cat <<'EOF'
PyPI 版 diffusers 里没有 QwenImage21Pipeline，脚本不会自动去 clone GitHub（这台机器很慢）。

依次尝试：
  1) pip index versions diffusers            # 看有没有更新版本
  2) pip install -U "diffusers==<更高版本>"
  3) 确实需要源码时再显式打开：ALLOW_SOURCE_BUILD=1 bash scripts/bootstrap.sh
EOF
        exit 3
    fi
fi
# Qwen 文本编码器是 Qwen3.5-VL，需要较新的 transformers
pip install -U "transformers>=5.17" accelerate safetensors pillow \
    || pip install -U "transformers>=4.57" accelerate safetensors pillow || exit 1
python -c "import diffusers, transformers; from diffusers import QwenImage21Pipeline; print('diffusers', diffusers.__version__, '| transformers', transformers.__version__)" || {
    echo "diffusers/transformers 装好但 QwenImage21Pipeline 仍不可用，把上面的报错贴出来"; exit 1; }

# 兜底：装 diffusers/transformers 时可能把 numpy 又升到 2.x，这里再压回 1.x
if ! python -c "import numpy, sys; sys.exit(0 if int(numpy.__version__.split('.')[0]) < 2 else 1)" 2>/dev/null; then
    echo "numpy 被升到 2.x，CANN 会初始化失败，压回 1.x"
    pip install -q "numpy==1.26.4" || exit 1
fi
python -c "import numpy; print('numpy', numpy.__version__)"

say "4. 权重（diffusers 目录格式，约 32 GB）"
if [ -f "$MODEL_DIR/model_index.json" ]; then
    echo "已存在：$MODEL_DIR（$(du -sh "$MODEL_DIR" | cut -f1)）"
else
    mkdir -p "$(dirname "$MODEL_DIR")"
    if command -v modelscope >/dev/null 2>&1 || pip install -U modelscope; then
        modelscope download --model "$MODEL_ID" --local_dir "$MODEL_DIR" || exit 1
    else
        echo "modelscope 不可用，尝试 huggingface-cli："
        pip install -U "huggingface_hub[cli]" || exit 1
        HF_ENDPOINT="${HF_ENDPOINT:-https://hf-mirror.com}" \
            huggingface-cli download "$MODEL_ID" --local-dir "$MODEL_DIR" || exit 1
    fi
fi
[ -f "$MODEL_DIR/model_index.json" ] || { echo "权重不完整：缺 model_index.json"; exit 1; }

cat <<EOF

环境就绪。下一步先验证一张：

  conda activate $ENV_PREFIX
  python scripts/verify_one.py --model $MODEL_DIR

跑通后一键批量：

  bash scripts/go.sh --limit 5
EOF
