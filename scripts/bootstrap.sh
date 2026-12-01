#!/usr/bin/env bash
# 一次性环境准备（幂等，可重复执行）：conda 环境 → torch_npu → ComfyUI → 权重 → 软链。
#
# 用法：
#   bash scripts/bootstrap.sh --check              # 只体检，不改任何东西
#   TORCH_NPU_WHEEL=/path/torch_npu-xxx.whl bash scripts/bootstrap.sh
#   TORCH_NPU_WHEEL=https://.../torch_npu-xxx.whl bash scripts/bootstrap.sh
#
# torch_npu 的版本必须和机器上的 CANN 匹配，脚本不替你猜：
# 没给 TORCH_NPU_WHEEL 且现有环境里 import torch_npu 失败时，脚本只会打印该查什么，然后退出。

set -u

ROOT="${ROOT:-$HOME/gaoang}"
ENV_PREFIX="${ENV_PREFIX:-$ROOT/environments/qwen-comfy}"
COMFY_DIR="${COMFY_DIR:-$ROOT/apps/ComfyUI}"
MODEL_DIR="${MODEL_DIR:-$ROOT/models/qwen-image-2.1}"
BASE_URL="${BASE_URL:-https://modelscope.cn/models/Comfy-Org/Qwen-Image-2.1/resolve/master}"
CHECK_ONLY=0
[ "${1:-}" = "--check" ] && CHECK_ONLY=1

say() { printf '\n== %s ==\n' "$1"; }

say "0. 机器信息"
uname -m
npu-smi info 2>/dev/null | head -6 || echo "npu-smi 不可用"
echo "CANN: $(cat /usr/local/Ascend/ascend-toolkit/latest/version.cfg 2>/dev/null | head -3 | tr '\n' ' ')"
echo "磁盘: $(df -h "$HOME" | tail -1)"

if [ "$CHECK_ONLY" = "1" ]; then
    say "1. 现有环境"
    echo "conda env: $(conda env list 2>/dev/null | grep -c qwen-comfy) 个匹配"
    echo "ComfyUI: $([ -d "$COMFY_DIR" ] && echo 已装 || echo 未装)"
    echo "Qwen2.1 节点: $([ -f "$COMFY_DIR/comfy_extras/nodes_qwen.py" ] && grep -c TextEncodeQwenImage21 "$COMFY_DIR/comfy_extras/nodes_qwen.py" || echo 0)"
    ls -lh "$MODEL_DIR"/*/*.safetensors 2>/dev/null || echo "权重：未下载"
    python -c "import torch, torch_npu; print('torch', torch.__version__, 'torch_npu', torch_npu.__version__, 'npu', torch.npu.is_available())" 2>/dev/null \
        || echo "当前 python 没有可用的 torch_npu（需指定 TORCH_NPU_WHEEL）"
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
if python -c "import torch, torch_npu" 2>/dev/null; then
    python -c "import torch, torch_npu; print('已有：torch', torch.__version__, 'torch_npu', torch_npu.__version__)"
else
    if [ -z "${TORCH_NPU_WHEEL:-}" ]; then
        cat <<'EOF'
当前环境没有可用的 torch_npu，脚本不会自己猜版本。请先确认：

  1) CANN 版本：cat /usr/local/Ascend/ascend-toolkit/latest/version.cfg
  2) CPU 架构：uname -m
  3) 到昇腾社区「PyTorch 安装指南」按 CANN 版本取对应 torch_npu whl

然后重跑：
  TORCH_NPU_WHEEL=/path/to/torch_npu-<ver>-cp310-cp310-linux-<arch>.whl bash scripts/bootstrap.sh
EOF
        exit 2
    fi
    pip install torch==2.1.0 torchvision==0.16.0 --index-url https://download.pytorch.org/whl/cpu || exit 1
    if [[ "$TORCH_NPU_WHEEL" == http* ]]; then
        pip install "$TORCH_NPU_WHEEL" || exit 1
    else
        pip install "$TORCH_NPU_WHEEL" || exit 1
    fi
    python -c "import torch, torch_npu; assert torch.npu.is_available(); print('npu ok')" || {
        echo "torch_npu 装了但 NPU 不可用，先别继续"; exit 1; }
fi

say "3. ComfyUI"
if [ -d "$COMFY_DIR" ]; then
    echo "已存在，执行 git pull"
    git -C "$COMFY_DIR" pull --ff-only || echo "pull 失败，继续用现有版本"
else
    mkdir -p "$(dirname "$COMFY_DIR")"
    git clone https://github.com/comfyanonymous/ComfyUI.git "$COMFY_DIR" || exit 1
fi
if [ "$(grep -c TextEncodeQwenImage21 "$COMFY_DIR/comfy_extras/nodes_qwen.py" 2>/dev/null || echo 0)" = "0" ]; then
    echo "警告：ComfyUI 版本里没有 TextEncodeQwenImage21，Qwen-Image-2.1 节点不可用，请更新到最新版"
fi
pip install -r "$COMFY_DIR/requirements.txt" -i https://mirrors.huaweicloud.com/repository/pypi/simple || exit 1

say "4. 权重（30.2 GB，可断点续传）"
mkdir -p "$MODEL_DIR"/{diffusion_models,text_encoders,vae}
fetch() {  # fetch <相对路径> <最小字节数>
    local rel="$1" min="$2" dst="$MODEL_DIR/$1"
    if [ -f "$dst" ]; then
        local size
        size=$(stat -c %s "$dst")
        if [ "$size" -ge "$min" ]; then echo "已存在：$rel ($(numfmt --to=iec "$size"))"; return; fi
        echo "体积不足，重新下载：$rel"
    fi
    wget -c --tries=50 --timeout=30 -O "$dst" "$BASE_URL/$rel" || echo "下载失败：$rel"
}
fetch diffusion_models/qwen_image_2.1_turbo_bf16.safetensors 13000000000
fetch text_encoders/qwen3vl_8b_bf16.safetensors            16000000000
fetch vae/qwen_image_2.1_vae_bf16.safetensors               600000000

say "5. 软链进 ComfyUI"
cd "$COMFY_DIR/models" || exit 1
ln -sfn "$MODEL_DIR/diffusion_models/qwen_image_2.1_turbo_bf16.safetensors" diffusion_models/
ln -sfn "$MODEL_DIR/text_encoders/qwen3vl_8b_bf16.safetensors" text_encoders/
ln -sfn "$MODEL_DIR/vae/qwen_image_2.1_vae_bf16.safetensors" vae/
ls -l diffusion_models/qwen_image_2.1_turbo_bf16.safetensors text_encoders/qwen3vl_8b_bf16.safetensors vae/qwen_image_2.1_vae_bf16.safetensors

cat <<EOF

环境就绪。剩下两件事只能手工做：

  1) 起一个实例，浏览器打开 http://IP:8189，从模板库载入 Qwen Image 2.1 Turbo，
     把模型换成 turbo_bf16 / qwen3vl_8b_bf16，关掉 refine_prompt；
  2) 用「工作流 → 导出(API)」保存为 $ROOT/workflows/qwen_turbo_t2i_api.json

之后一键跑：bash scripts/go.sh
EOF
