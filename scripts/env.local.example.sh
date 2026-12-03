# 服务器专属路径。复制成 env.local.sh 后按实际挂载点修改。
# env.local.sh 已在 .gitignore 里，不会入库；bootstrap/run_batch/go 都会自动读取。
#
#   cp scripts/env.local.example.sh scripts/env.local.sh
#   vi scripts/env.local.sh

export DATA_ROOT=/data_1/shixi/shixi_gaoang

# conda 环境（约 8 GB）
export ENV_PREFIX=$DATA_ROOT/environments/qwen-npu

# diffusers 目录格式权重（约 32 GB）
export MODEL_DIR=$DATA_ROOT/models/Qwen-Image-2.1-Turbo
export MODEL=$MODEL_DIR

# 出图与日志
# 注意：OUT_DIR 只给旧链路（gen_images.py / run_batch.sh）用，指向 dataset_v3 —— 那是上一版提示词的成品目录。
# 新版 v3 链路（gen_v3.py / run_v3.sh）不读 OUT_DIR，固定写 $DATA_ROOT/outputs/data_v3，不会碰 dataset_v3。
export OUT_DIR=$DATA_ROOT/outputs/dataset_v3
export LOG_DIR=$DATA_ROOT/logs
