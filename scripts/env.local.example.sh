# 服务器专属路径。复制成 env.local.sh 后按实际挂载点修改。
# env.local.sh 已在 .gitignore 里，不会入库；bootstrap/run_v3 都会自动读取。
#
#   cp scripts/env.local.example.sh scripts/env.local.sh
#   vi scripts/env.local.sh

export DATA_ROOT=/data_1/shixi/shixi_gaoang

# conda 环境（约 8 GB）
export ENV_PREFIX=$DATA_ROOT/environments/qwen-npu

# diffusers 目录格式权重（约 32 GB）
export MODEL_DIR=$DATA_ROOT/models/Qwen-Image-2.1-Turbo
export MODEL=$MODEL_DIR

# 原版 Qwen-Image-2.1（非加速，约 32 GB）权重；--variant base 时使用，可用 MODEL_BASE 覆盖
export MODEL_BASE=$DATA_ROOT/models/Qwen-Image-2.1

# 日志目录
export LOG_DIR=$DATA_ROOT/logs
