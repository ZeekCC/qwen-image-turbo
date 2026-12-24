# -*- coding: utf-8 -*-
"""交通标志标线模糊检测（800 张纯正样本）无人机文生图提示词库 v3（加深真实磨损模糊 + 彻底规范箭头方向构型版）。

设计依据：《交通标志标线模糊提示词设计.md》（v3），针对 v2 试跑反馈（几何与俯拍视角已大幅改善，但
模糊磨损痕迹偏轻、个别左转箭头畸形且停止线后箭头方向逆向）做精准两项强化：
  1. **显著加深标线磨损与模糊程度（从“轻微旧化”提升至“50%~75% 明显磨穿/褪淡/断缺”）**：
     - 清除削弱磨损感的词（`边界干净利落`、`清晰可辨`、`略显旧化`、`细小点状`），保留笔直平行骨架的同时，
       在 4 类磨损机理与各类标线中明确量化「磨掉五至七成、大段磨穿露底、褪成与旧路面极为接近的浅灰/暗黄半透明残影、
       多处半米至一米明显断档」；
     - 斑马线（M2）专门锁定「中间行车道车轮高频碾压的三四条白杠大面积磨穿淡成极浅暗灰残影，与两端残存灰白杠形成强烈磨损对比」，
       直接对齐参考图 3 的真实磨损质感。
  2. **彻底根治导向箭头畸形与逆向穿帮（M1 重构 + M2 去冗余箭头）**：
     - 彻底取消「直行箭头与左/右转箭头并排挤在同一画面」的易错组合，以及 M2 斑马线模板中停止线后方附带的箭头
       （根除 v2 图 2 停止线后逆向箭头与畸形旗帜状左转箭头）；
     - M1 主力采用 **75% 平行同向笔直白色直行箭头**（明确锁定所有箭头尖端一致朝向画幅上方或下方、与同侧小轿车车头朝向完全一致）+
       **25% 单车道独立 L 形左转箭头**（明确“竖直箭杆顶端向左平滑弯出90度水平短臂与端正三角箭头”，不与直行箭头同框争抢构型）。
  3. **保留 v2 已验证生效的高陡/正垂直短截段俯拍（72°~88°）与单一国标简洁线型**：
     - 继续锁定 55% 72°~78° 高陡俯拍 + 45% 84°~88° 正垂直俯拍、短截段平行车道、仅见车顶、无天空地平线，
       并保留全部 v1/v2 防回退与材质隔离硬断言。
"""

from hashlib import sha256

TASK_NAMES = {
    "road_marking_blur": "交通标志标线模糊",
}
TASKS = list(TASK_NAMES)

COUNTS = {
    "road_marking_blur": 800,
}
SMALL_COUNT = 20  # --small 试跑张数（全覆盖 6 场景 × 6 标线类型 × 4 磨损机理 × 2 视角 × 5 光影 × 双材质）

# ---------------------------------------------------------------- 固定实拍尾段（纯正向，低饱和日常巡检质感）
PHOTO_TAIL = (
    "真实无人机道路巡检航拍实拍照片，低饱和轻微偏灰的自然监控成像色调，"
    "光学质感柔和真实、纪实摄影风格、色彩还原自然，画面干净无水印"
)

# ---------------------------------------------------------------- 视角配置（55% 72°~78° 高陡俯拍 + 45% 84°~88° 正垂直俯拍）
VIEWS = [
    (
        "steep_top",
        "无人机高陡俯拍巡检，俯角约72度，中焦航拍镜头俯瞰下方约二十五米长的短截段道路，"
        "车道两侧边线近乎平行、画面内仅见通行车辆顶部，整幅画幅从顶边到底边完全被路面与路侧树冠、人行道铺装填满",
        28,
    ),
    (
        "steep_top",
        "无人机大倾角陡俯拍巡检，俯角约78度，标准航拍镜头向下俯拍下方约二十八米长的短截段路面与路缘，"
        "道路边缘基本平行、仅见车辆车顶，整幅画幅四周完全被路面、树冠与路侧地面景物铺满",
        27,
    ),
    (
        "near_vertical",
        "无人机低中空近垂直俯拍巡检，俯角约84度，中焦航拍镜头几乎正垂直向下俯瞰下方约二十米长的短截段路面，"
        "车道与标线笔直平行平展、仅见车辆顶部，整幅画幅四周完全被路面与路侧铺装填满",
        23,
    ),
    (
        "near_vertical",
        "无人机低中空正垂直俯拍巡检，俯角约88度，标准航拍镜头正向下俯拍下方约十八米长的短截段道路，"
        "标线与路面边缘笔直平行、仅见车顶轮廓，整幅画幅完全被地面实景铺满",
        22,
    ),
]

VIEW_GROUPS = ("steep_top", "near_vertical")
VIEW_LABELS = {
    "steep_top": "高陡俯拍(72°~78°·短截段)",
    "near_vertical": "正垂直俯拍(84°~88°·短截段)",
}

ALTITUDES_BY_VIEW = {
    "steep_top": [
        "飞行高度离地约28米",
        "飞行高度离地约32米",
        "飞行高度离地约38米",
        "飞行高度离地约45米",
    ],
    "near_vertical": [
        "飞行高度离地约18米",
        "飞行高度离地约24米",
        "飞行高度离地约30米",
        "飞行高度离地约36米",
    ],
}

# 短截段道路走向（强调平行短截段，禁用灭点/纵向延展词）
ORIENTATIONS = {
    "linear": [
        "短截段笔直道路沿画幅略微偏斜地垂直穿过画面上下边缘，两侧路缘平行",
        "短截段笔直道路沿画幅呈轻微斜对角平直穿过画面，车道边界平行整齐",
        "短截段笔直道路正纵向穿过画面上下边缘，各条车道笔直平行",
        "短截段笔直道路横向平直穿过画面左右边缘并略带轻微斜角，两侧路缘平行",
    ],
    "intersection": [
        "十字路口短截段在画面中规整正交展开，横纵车道边缘笔直",
        "丁字路口短截段平直交汇于画面中部，主路与支路路缘边界规整",
        "路口短截段略微偏斜穿过画面，横跨车道的斑马线与停止线平直对齐",
        "多车道信号灯路口短截段在画幅内规整展开，各向车道直来直去",
    ],
}

# ---------------------------------------------------------------- 5 大光影与天气（35/28/15/14/8）
LIGHTS = [
    (
        "overcast",
        "阴天均匀柔和漫射光，光线平缓自然，车辆底盘与树冠下方呈自然接触暗影，路面明暗过渡平稳",
        18,
    ),
    (
        "overcast",
        "多云天气柔和自然昼光，云层漫射均匀照亮路面与两侧绿植，重度褪色标线与旧路面的微弱灰阶反差真实自然",
        17,
    ),
    (
        "sunny_dappled",
        "晴朗上午明亮自然日光，路侧茂密行道树冠与灯杆在路面局部投下斑驳自然的斜向树影，受光路面质感真实",
        14,
    ),
    (
        "sunny_dappled",
        "晴天下午斜射自然阳光，行道树冠与路边建筑边角在道路一侧投下自然深色斜影，向阳路面明暗层次自然",
        14,
    ),
    (
        "sunny_soft",
        "晴天中午前后温和自然日光，车辆底部阴影短而紧贴车身，旧路面与严重褪色标线呈现自然平实的昼光观感",
        15,
    ),
    (
        "post_rain",
        "阵雨过后微湿路面与阴晴交替自然光，路面略显深暗并在局部低洼处带柔和浅水光，使磨损褪色标线更显朦胧偏暗",
        14,
    ),
    (
        "morning_dusk",
        "清晨或傍晚低角度柔和偏暖自然光，路面色调略带微暖灰调，车辆与路缘在地面形成柔和浅影，色彩自然克制",
        8,
    ),
]

LIGHT_GROUPS = ("overcast", "sunny_dappled", "sunny_soft", "post_rain", "morning_dusk")
LIGHT_LABELS = {
    "overcast": "阴天/多云柔光",
    "sunny_dappled": "晴天斑驳树影/斜影",
    "sunny_soft": "晴天温和自然日光",
    "post_rain": "雨后微湿微暗反光",
    "morning_dusk": "清晨/傍晚柔和暖光",
}

# ---------------------------------------------------------------- 6 大场景群（共 800 张）
SCENE_GROUPS = ("S1", "S2", "S3", "S4", "S5", "S6")
SCENE_LABELS = {
    "S1": "S1·城市主次干道",
    "S2": "S2·城市十字/T字路口",
    "S3": "S3·高速/快速路/匝道",
    "S4": "S4·国省道/县乡公路",
    "S5": "S5·交通管控区域",
    "S6": "S6·园区/支路/停车场通道",
}

# 6 大标线与地面标志类型（共 800 张）
MARKING_TYPES = ("M1", "M2", "M3", "M4", "M5", "M6")
MARKING_LABELS = {
    "M1": "M1·标准导向箭头与车道线",
    "M2": "M2·人行横道斑马线与停止线",
    "M3": "M3·双黄线/单黄线/车道单虚线",
    "M4": "M4·导流线/黄色网格线/减速标线",
    "M5": "M5·路面文字与图形交通标志",
    "M6": "M6·泊位标线/机非分界/管控通道线",
}

# 4 类加深真实磨损机理（34% / 30% / 20% / 16% → 272 / 240 / 160 / 128）
WEAR_TYPES = ("D1", "D2", "D3", "D4")
WEAR_LABELS = {
    "D1": "D1·车轮碾压中重度磨穿断档",
    "D2": "D2·重度风化严重褪淡发灰",
    "D3": "D3·细直轮廓内重度斑驳缺漆断续",
    "D4": "D4·平整修补补丁与裂缝大段截断",
}
WEAR_QUOTAS = {"D1": 272, "D2": 240, "D3": 160, "D4": 128}

# 场景 × 标线类型物理合规配额矩阵（合计 800；高速 S3 无斑马线与路侧泊位）
# 行合计：S1=200(25%), S2=176(22%), S3=112(14%), S4=128(16%), S5=104(13%), S6=80(10%)
# 列合计：M1=176(22%), M2=176(22%), M3=144(18%), M4=112(14%), M5=112(14%), M6=80(10%)
QUOTA_MATRIX = {
    "S1": {"M1": 64, "M2": 32, "M3": 40, "M4": 16, "M5": 24, "M6": 24},
    "S2": {"M1": 52, "M2": 68, "M3": 16, "M4": 20, "M5": 16, "M6": 4},
    "S3": {"M1": 16, "M2": 0,  "M3": 40, "M4": 36, "M5": 20, "M6": 0},
    "S4": {"M1": 20, "M2": 24, "M3": 36, "M4": 16, "M5": 24, "M6": 8},
    "S5": {"M1": 12, "M2": 36, "M3": 6,  "M4": 20, "M5": 16, "M6": 14},
    "S6": {"M1": 12, "M2": 16, "M3": 6,  "M4": 4,  "M5": 12, "M6": 30},
}

# ---------------------------------------------------------------- 32 套高差异道路骨架（严格标注 asphalt/cement）
SKELETONS = {
    "S1": [
        (
            "asphalt",
            "中国城市双向四车道旧深灰沥青林荫主干道，道路两侧密布浓绿行道树冠，路侧可见灰色人行道缘石、"
            "细白悬臂交通信号灯横杆与路缘排水井盖",
        ),
        (
            "asphalt",
            "中国城市双向四车道老化沥青主干道，两侧为灰色混凝土人行道与规整灌木绿化带，"
            "树冠遮掩部分路缘，路边立有路灯杆与沿街建筑屋顶边角",
        ),
        (
            "asphalt",
            "中国老城区双向两车道沿街商业次干道风化灰暗沥青路面，两侧紧邻浅灰地砖人行道、"
            "树池行道树与商铺平顶屋檐边角",
        ),
        (
            "asphalt",
            "中国城市双向四车道陈旧沥青次干道，道路两侧分布窄条绿化带、灰色路缘石、"
            "非机动车道铺装与零星停放的电动自行车",
        ),
        (
            "asphalt",
            "中国城市新区双向四车道泛白旧沥青干道，两侧为规整花岗岩路缘石、修剪整齐的低矮绿篱、"
            "人行道铺装与横向监控抓拍杆",
        ),
        (
            "asphalt",
            "中国南方城市老旧双向四车道深灰沥青林荫大道，两旁茂密香樟树冠伸至路缘上方，"
            "路边可见灰色盲道砖带、雨水篦子与旧楼屋顶边缘",
        ),
    ],
    "S2": [
        (
            "asphalt",
            "中国老城区信号灯十字路口风化浅灰沥青路面，一侧紧邻混凝土人行道与浅灰盲道砖带，"
            "路缘旁嵌有圆形铸铁雨水井盖，街角立着交通信号灯杆与浓绿灌木树冠",
        ),
        (
            "asphalt",
            "中国城市主次干道丁字交汇路口旧深灰沥青路面，路口上方横跨白色悬臂信号灯横杆，"
            "四周分布浓绿行道树冠、灰色路缘石转角与人行道铺装",
        ),
        (
            "asphalt",
            "中国城市商业街区多车道交叉口旧沥青路面，四角为宽阔灰白地砖人行道、街角树池、"
            "路缘隔离矮柱与二次过街安全岛边角",
        ),
        (
            "asphalt",
            "中国居民区与城市次干道衔接路口旧沥青路面，一侧连着小区门前人行道坡道与石墩，"
            "路边分布低矮绿篱绿化带与行道树冠",
        ),
        (
            "asphalt",
            "中国城市双干道宽阔交叉口老化沥青路面，转角处设右转渠化小岛、黄色防撞软柱、"
            "人行道缘石与茂密行道树冠",
        ),
        (
            "cement",
            "中国南方老城区旧水泥混凝土板铺设的街道十字路口，浅灰水泥板面分布规整直向伸缩缝，"
            "街角连着旧灰砖人行道、浅灰盲道砖带与行道树冠",
        ),
    ],
    "S3": [
        (
            "asphalt",
            "中国单幅三车道老旧沥青高速公路主线短截段，一侧为中央波形钢护栏与矮绿植隔离带，"
            "另一侧为硬路肩、边护栏与修剪整齐的边坡绿草",
        ),
        (
            "asphalt",
            "中国高速公路互通立交分流匝道口老化沥青路面，主线与右侧匝道平滑分流展开，"
            "分流鼻端置有黄黑防撞桶与边坡绿地",
        ),
        (
            "asphalt",
            "中国城市快速路老化深灰沥青直行路段，单幅三车道规整平直，两侧为灰色混凝土防撞护墙与路侧绿化带边角",
        ),
        (
            "asphalt",
            "中国城郊快速路主辅道出入口风化旧沥青路面，主道与辅道之间以平直混凝土窄隔离带分隔，"
            "路侧分布低矮灌木与绿化草坪",
        ),
        (
            "asphalt",
            "中国城际高速双向四车道缓弯老化沥青路面，中央为笔直灰色水泥隔离墙，"
            "外侧为金属波形边护栏与山坡绿林边角",
        ),
    ],
    "S4": [
        (
            "asphalt",
            "中国国省道双向两车道风化灰白沥青公路，路面平直偏旧，两侧为窄土石路肩、排水边沟与行道绿树冠",
        ),
        (
            "asphalt",
            "中国城郊双向四车道旧沥青干线公路，路面宽阔平直，路侧为灰色路缘石、低矮厂院砖墙边角与行道树",
        ),
        (
            "cement",
            "中国县城双向两车道老旧水泥混凝土板块街道，浅灰水泥路面分布规整细直伸缩缝，"
            "两侧为水泥人行道、街边树冠与低层商铺平顶边角",
        ),
        (
            "cement",
            "中国乡镇穿镇双向两车道水泥混凝土公路，灰白风化水泥板面平整偏旧，"
            "路侧分布窄排水沟、农居院墙边角与路边绿树",
        ),
        (
            "asphalt",
            "中国丘陵二级沥青公路双向两车道平缓路段，一侧紧靠灰石挡墙与山坡绿植，"
            "另一侧为波形边护栏与路肩灌木",
        ),
    ],
    "S5": [
        (
            "asphalt",
            "中国中小学门前城市交通管控路段旧沥青路面，一侧紧邻校园围墙、校门前空地、"
            "金属隔离防撞柱与人行道护栏，路边树冠茂密",
        ),
        (
            "asphalt",
            "中国大型医院出入口交通管控区老化沥青道路，路侧连着院区车道闸口、人行道隔离护栏与行道树冠",
        ),
        (
            "cement",
            "中国公路收费站外广场水泥混凝土管控区短截段，浅灰水泥板面平整宽阔，一侧可见通道安全岛、"
            "黄黑防撞墩与白色遮雨棚边缘",
        ),
        (
            "asphalt",
            "中国公路交警检查站交通管控区旧沥青路面，路侧摆放少量橘红反光锥桶引导减速通道，"
            "旁侧可见蓝色执勤岗亭屋顶边角与绿化带",
        ),
        (
            "asphalt",
            "中国火车站外围严管接驳路段陈旧沥青路面，一侧紧贴站前花岗岩人行广场与不锈钢隔离护栏，"
            "路边分布监控横杆与树池绿植",
        ),
    ],
    "S6": [
        (
            "cement",
            "中国工业园区双向两车道旧水泥混凝土主干道，浅灰水泥板面分布规整直向伸缩缝，"
            "两侧紧邻蓝灰彩钢瓦厂房檐口与绿化带",
        ),
        (
            "asphalt",
            "中国老旧城区窄支路单行道风化旧沥青路面，两侧为灰色人行道、老居民楼檐口边角与行道树冠",
        ),
        (
            "asphalt",
            "中国商圈背街与写字楼地库出入口衔接段旧沥青通道，路侧紧邻花岗岩步街、隔离石球与绿化树池",
        ),
        (
            "asphalt",
            "中国大型露天地面停车场内部平直行车通道与泊位区旧沥青场地，两侧可见规整树池绿化与照明灯杆",
        ),
        (
            "cement",
            "中国老旧住宅小区出入口水泥混凝土支路，浅灰水泥板面平整偏旧，两侧为社区红砖围墙与树冠",
        ),
    ],
}

# ---------------------------------------------------------------- 6 大标线与地面标志描述（v3：规范单向箭头 + 加深 50%~75% 磨损褪淡）
MARKING_DESCS = {
    # M1: 75% 纯平行同向直行箭头 + 25% 单独一车道 L 形左转箭头（严禁直行与转弯箭头同框挤占）
    ("M1", "urban"): [
        "右侧同向双车道按国标简洁施划：两车道间仅以单条笔直白色虚线分隔，两条车道正中各自仅施划一枚平行同向的细长笔直白色直行箭头，两枚箭头尖端均笔直朝向车流前进方向、绝无斜扭；两枚白色直行箭头与单条分道虚线已严重磨损老化，漆面褪淡发灰过半且大段磨穿残缺模糊",
        "双向四车道按国标简洁施划：道路正中仅一条笔直双黄实线，右侧同向两车道间仅单条细白虚线分隔，两车道正中各自仅施划一枚完全平行同向的笔直白色直行箭头（尖端统一顺着本侧车头方向直指前方）；两枚直行箭头、细白虚线与中央双黄线均已严重磨损褪色，多处磨淡发灰近乎融入旧路面",
        "单向两至三车道按国标规整施划：各车道间仅以单条笔直细白虚线等距分隔，每条车道正中仅施划一枚平行同向的笔直修长白色直行箭头，所有箭头方向完全一致且顺着本侧车辆行驶方向；所有白色直行箭头与分道虚线均严重磨损发暗，箭身大面积磨薄缺失、呈浅灰模糊残影",
        "左侧一条单独的左转专用车道按国标施划：该车道正中仅施划一枚标准L形白色左转箭头（下方为笔直竖杆、顶端向左平滑弯出90度水平短臂与端正三角箭头），该车道内只有这一枚独立箭头、右侧仅单条笔直白色分道实线；这枚白色左转箭头与单条分道实线已严重老化磨损，六七成漆面褪淡发灰残缺模糊",
    ],
    ("M1", "highway"): [
        "单幅三车道按国标简洁规整施划：车道间仅以两条笔直白色单虚线分隔，其中相邻两条车道正中各自仅施划一枚平行同向的细长笔直白色直行箭头，尖端一致直指车流前进方向；两枚直行箭头与白色分道虚线已严重磨损老化，大面积褪成暗灰残影并多处磨断模糊",
        "主线与平直分流车道按国标规整施划：两车道间仅以单条笔直白色实线分隔，每条车道正中仅施划一枚平行同向的笔直修长白色直行导向箭头，指向与车流前进方向完全一致；直行箭头与分道实线严重磨薄褪色发灰、多处残缺模糊",
    ],
    ("M1", "lot"): [
        "通道按标准简洁施划：通道中央为一条笔直细白单线，单向车道正中仅施划一枚细长笔直的标准白色直行箭头，尖端笔直朝向通道行驶方向；这枚白色直行箭头与通道中线均已严重磨损发灰、大半漆面磨淡残缺模糊",
        "出入口单向通道按标准施划：两侧仅单条笔直细白边线，通道正中仅施划一枚笔直端正的白色直行箭头，顺着通道车辆前进方向；箭头与边线已严重老化褪淡，漆面暗灰斑驳且局部磨断模糊",
    ],

    # M2: 纯粹聚焦斑马线 + 停止线（去掉容易画歪/逆向的额外箭头，直接对标参考图 3 重度轮迹磨穿）
    ("M2", "general"): [
        "路口横跨车道施划一组平行的白色条状人行横道斑马线，前方配一条笔直的白色横向停止线，各条白杠等宽平行排布；斑马线中间行车道车轮频繁碾压的三四条白杠已严重磨掉六七成、几乎褪成极淡暗灰残影融入旧路面，仅两侧端头残存发灰斑驳漆痕，前方白色停止线同样大段磨穿发灰模糊",
        "路段过街处施划平行的白色条状人行横道斑马线、前方一条笔直白色停止线及道路中央连着的一条笔直双黄线末端；斑马线多条白杠中部被车轮反复磨穿残缺、漆面严重发暗褪成浅灰半透明印记，白色停止线与双黄线末端同样严重褪淡断续模糊",
        "信号灯路口施划宽幅白色条状人行横道斑马线与前方一条笔直白色横向停止线，整组斑马线与停止线长期经受车流刹车碾压，逾半数白杠严重褪色发乌并出现大面积磨穿断档，整体灰暗模糊、与旧路面反差显著减弱",
    ],

    # M3: 极简标准车道线（每次单一国标组合 + 加深 50%~75% 磨损与断缺）
    ("M3", "urban"): [
        "双向四车道按国标简洁施划：道路正中央仅一条笔直的双黄实线，左右两幅车道内各自仅有一条纤细笔直的白色单虚线分隔车道，线宽约15厘米、各线笔直平行；中央双黄实线严重褪成苍白暗黄并多处大段磨断，两侧白色分道虚线大面积磨淡发灰、数节虚线仅剩隐约灰白残影",
        "双向两车道按国标极简施划：道路正中仅一条笔直的黄色单实线，左右两侧靠路缘石内侧各一条纤细笔直的白色边缘实线，三条线完全平行；中央黄实线与两侧白边线均严重老化褪色，过半漆面磨薄发暗、多处出现明显断档模糊不清",
        "单向多车道路面按国标简洁施划：各条车道之间仅以单条纤细笔直的白色分道虚线等距平行分隔，线宽约15厘米；这几条白色分道虚线严重磨耗褪淡，大段白漆发灰变暗几近与旧路面融为一体、多处虚线段残缺不全",
        "城市街道按国标规整施划：道路中央为一条笔直双黄实线，右侧紧贴路缘石施划一条笔直的黄色禁停单边线，两条线平直平行；中央双黄线与路侧黄边线均严重褪成暗淡土黄并大段磨穿缺失、模糊不清",
    ],
    ("M3", "highway"): [
        "单幅三车道按国标简洁施划：车道之间仅以两条等距平行的纤细白色单虚线分隔，右侧行车道与硬路肩之间为一条笔直白色实线，各线约15厘米宽笔直平行；白色分道虚线与右侧白实线均严重磨损褪淡，大段发灰磨穿、多节虚线仅余极淡灰痕",
        "双向两车道公路按国标极简施划：路面正中央仅一条笔直的双黄实线，左右两侧边缘各一条笔直纤细的白色实线，三组线条平直平行；中央双黄线与两侧白边线严重老化褪色、漆面磨掉大半并多处断档模糊",
        "单幅多车道快速路按国标简洁施划：车道之间以单条等距笔直的白色分道虚线分隔，两侧边缘各一条笔直白色边线；各条白色虚线与边线均已严重磨淡发灰、多处大段磨断缺失，整体模糊不清",
    ],

    # M4: 导流线 / 黄色网格禁停区 / 减速标线（单图 1 种规整图案 + 重度磨穿褪淡）
    ("M4", "urban"): [
        "路口与出入口前方的车道地面规整施划一个矩形黄色交叉网格禁停区，外框四边笔直、内部交叉斜线等距整齐；这片黄色网格禁停线长期遭车流碾压，网格中部六七成黄漆已严重磨淡发灰甚至磨穿断线，仅边缘残存暗淡土黄轮廓、整体模糊残缺",
        "渠化分流区路面规整施划一个标准白色V形斜纹导流区，外围边线笔直、内部平行白色斜杠等距工整；这片白色导流线已严重磨损褪色，多条斜杠大段磨穿发灰残缺、漆面暗淡与旧路面反差微弱",
        "单向车道两侧对称施划规整的白色纵向车行道边缘减速短块标线，短块间距均匀、沿直车道笔直对齐；这组白色减速短块标线已严重磨耗褪淡，过半短块发灰发暗甚至磨掉半截、明显模糊不清",
    ],
    ("M4", "highway"): [
        "分流鼻端路面规整施划一个大型标准白色V形斜纹导流区，两侧轮廓边线笔直、内部白色平行斜杠等距整齐，相邻主线仅单条笔直白色虚线；这片白色导流线已严重磨损老化，大片斜杠磨淡发灰并多处断缺模糊",
        "主线车道两侧边缘对称施划规整的白色纵向菱形减速短块标线，各短块沿车道边笔直等距排布；这组白色减速标线严重磨淡褪灰、多块短标线近乎磨穿消失，整体模糊不清",
    ],

    # M5: 路面交通文字与图形标志（单车道居中单个简洁标准图形/数字/单字 + 重度磨淡残缺）
    ("M5", "urban"): [
        "靠路侧的非机动车道由一条笔直细白实线分隔，非机动车道正中施划一枚简洁的白色自行车路面图形标志；该白色自行车图形标志与分界实线均已严重褪色磨损，图形大半笔画磨淡发灰残缺、模糊不清",
        "人行横道前方的机动车道正中规整施划一枚标准白色菱形预告标线，菱形四边笔直对称，两侧车道仅单条笔直细白虚线；该白色菱形预告标线已严重磨薄褪色，两条边大段磨穿发灰、仅余极淡灰暗残影",
        "单条机动车道正中端正施划一组标准白色阿拉伯数字“60”路面限速标志，两侧仅单条笔直细白分道虚线；该白色“60”数字标志长期被车轮碾压，数字笔画严重磨淡发灰残缺过半、轮廓朦胧模糊",
        "右侧公交专用道由一条笔直黄色虚线分隔，车道正中规整施划黄色“公交专用”路面文字标志；该黄色路面文字与黄虚线严重褪成苍白暗黄，多处笔画磨穿缺损、整体模糊难辨",
    ],
    ("M5", "highway"): [
        "行车道正中规整施划一组大型标准白色阿拉伯数字“80”或“100”路面限速标志，两侧仅单条笔直细白分道虚线；该白色限速数字严重磨损褪淡，数字中段被轮胎大面积磨穿发灰、仅存浅灰模糊残影",
        "缓弯车道正中端正施划一枚大型黄色“慢”字路面警示文字标志，车道两侧仅单条笔直白线；该黄色“慢”字严重褪淡发暗并多处磨断缺笔、整体模糊不清",
    ],
    ("M5", "control"): [
        "管控车道正中规整施划一枚端正的黄色“慢”字路面警示标志，前方配一枚笔直对称的白色菱形预告标线；这组路面文字与菱形标志均严重褪色磨穿，漆面发灰发暗残缺过半、模糊不清",
        "管控通道地面正中端正施划白色“停让”路面文字标志与前方一条笔直白色停止线；该白色路面文字与停止线均严重磨薄发灰，字迹与线体多处断档缺失、模糊难辨",
    ],

    # M6: 路侧停车泊位框线 / 机非分界 / 管控区泊位通道线（规整矩形框 + 重度磨损断缺）
    ("M6", "urban"): [
        "道路一侧紧贴路缘石整齐施划一排规整的矩形白色路内停车泊位框线，各车位边框直角笔直；这排白色停车泊位框线已严重老化磨损，过半框线大段磨穿发灰断缺、仅留极淡灰白残迹",
        "道路靠边施划一条笔直纤细的白色机非分界实线，路缘石内侧紧贴一条笔直的黄色禁停单边线，两条线平直平行；白色机非分界线与黄色边线均严重褪淡磨损，大段发灰发暗并多处磨断缺失",
    ],
    ("M6", "lot"): [
        "通道两侧整齐施划成排规整的白色矩形停车位框线，各车位分隔线笔直等距；这批白色停车位框线已严重褪色磨耗，多处框线大段发灰磨穿残缺、界线模糊不清",
        "通道地面规整施划单条笔直白色中线与靠侧的矩形白色泊位框线；通道中线与泊位框线均已严重老化褪淡，漆面发灰变薄且多处大段缺失模糊",
    ],
}

# ---------------------------------------------------------------- 4 类加深真实磨损机理（严守 15cm 窄线宽 + 50%~75% 明显磨穿/褪淡，不硬写颜色）
WEAR_DESCS = {
    ("D1", "asphalt"): [
        "所有标线保持原本纤细笔直的排布位置，但车轮高频碾压区段的漆面已磨掉六至七成，大片区段彻底磨穿露出底下灰黑旧沥青，形成醒目的大段空缺断档，轮迹边缘仅残存极淡发灰的斑驳残影，整体明显磨损模糊而走向仍隐约可辨",
        "标线保持原有笔直平行线型，在轮胎长期滚压处原有漆层大面积磨透褪淡，大段标线几乎融入深灰旧沥青底面，仅在局部残存暗淡发灰的断续轮廓，肉眼可见明显的重度磨穿残缺",
    ],
    ("D1", "cement"): [
        "所有标线保持原本纤细笔直的排布位置，但车轮高频碾压区段的漆面已磨掉六至七成，大片区段彻底磨穿露出底下浅灰水泥底面，形成明显的大段空缺断档，仅两侧残存极淡发灰的模糊轮廓与走向隐约可辨",
        "标线保持笔直排布，在车辆轮胎长期滚压区段漆面严重磨淡缺失大半，局部几乎融入灰白水泥板面，仅留隐约浅灰残影可辨",
    ],
    ("D2", "asphalt"): [
        "整组标线保持原本笔直排布，因多年强烈日晒雨淋已严重风化失光褪色，原有漆面褪成与灰旧沥青极为接近的低对比度暗灰半透明薄影，边缘虚化发毛、肉眼看去明显朦胧模糊，仅隐约保留原始几何走向",
        "原有标线保持平直走向，但长期风化使漆层严重粉化变淡、色彩黯淡发乌，逾六成长度淡成极浅灰暗印记贴近旧沥青底色，整体昏暗模糊而轮廓依稀可辨",
    ],
    ("D2", "cement"): [
        "整组标线在浅灰水泥路面上保持笔直排布，因多年曝晒风化已严重褪淡失光，漆面泛成与浅灰水泥极为接近的低对比度暗淡浅影，边缘虚化模糊、难以一眼看清，仅隐约保留原始走向",
        "水泥路面上的标线保持笔直走向，但整体漆色严重风化褪淡发乌、呈极淡朦胧旧痕贴近浅灰水泥面，原始几何轮廓依稀可辨",
    ],
    ("D3", "asphalt"): [
        "在原有约15厘米笔直标线轮廓内部出现密集斑驳掉漆与多处半米至一米长的明显缺失空洞，线体断断续续、残缺不全且残余漆面严重发灰发暗，整体呈现明显的老化破损模糊状而走势仍隐约可辨",
        "标线严守原有笔直窄线宽，但漆面严重老化脱落形成大片斑驳缺漆与多处明显断档空缺，残余标线暗淡模糊、连续性明显受损，原有几何形态依稀可辨",
    ],
    ("D3", "cement"): [
        "水泥板面上的标线严守原有笔直窄线宽，沿伸缩缝及路面多处出现密集斑驳掉漆与半米以上明显缺失断档，线体残缺暗淡、模糊不清，原有几何轮廓依稀可辨",
        "在原有细直标线轮廓内部出现严重斑驳缺漆与多段缺失空洞，整体发灰暗淡、断续模糊，原有位置与走势仍隐约可辨",
    ],
    ("D4", "asphalt"): [
        "新旧色差明显的平整旧沥青修补块与多道横向细裂缝直接覆盖截断大段标线导致整截缺失未复划，未覆盖的残余标线同样严重褪淡沾灰发暗，整体残缺模糊而两端笔直走势仍隐约可辨",
        "几块平整沥青修补补丁横跨覆盖了大段原有标线造成醒目断档缺失，邻近残存标线因陈旧沾灰而严重发暗变淡，整体模糊残缺但原标线走向依稀可辨",
    ],
    ("D4", "cement"): [
        "水泥板面伸缩缝与大块新旧色差明显的浅灰水泥修补板直接截断覆盖大段标线导致整截缺失，残余露出部分也严重褪淡沾灰发暗，整体残缺模糊而两端笔直轮廓仍隐约可辨",
        "平整水泥修补块覆盖了一大段标线形成醒目断档缺失，周边残存标线陈旧暗淡发灰、对比度极低，原有笔直走势依稀可辨",
    ],
}

# ---------------------------------------------------------------- 路面微旧化质感（保持简洁，避免杂乱黑条干扰标线）
ROAD_AGINGS = {
    "asphalt": [
        "旧沥青路面呈自然均匀灰黑色，偶见一两道细微横向裂纹与路边圆形铸铁井盖",
        "风化偏灰的旧沥青表层颗粒细密自然，带有日常使用旧化感与路侧排水篦子",
        "常规城市旧沥青路面质感平整自然，路缘略带薄尘与少量散落树叶",
    ],
    "cement": [
        "浅灰旧水泥混凝土板面平整自然，可见规整细直的板块伸缩缝与圆形井盖",
        "风化浅灰水泥路面质感自然均匀，伸缩缝细直规整，带有日常使用旧化感",
    ],
}

# ---------------------------------------------------------------- 交通流与日常比例尺（短截段仅见车顶，严禁写“远处”）
TRAFFICS = {
    "S1": [
        "该短截段路面此刻较为畅通，仅画面一侧有一辆白色小轿车平稳驶过，磨损模糊标线大面积完整露出",
        "画面内各车道分散行驶着三四辆普通白色、银灰与深色家用小轿车及一辆电动自行车，均仅见车顶，自然衬托真实车道宽度",
        "画面内共有四五辆日常家用轿车与SUV顺车道方向错落行驶，车辆尺度真实自然",
        "一侧车道有两三辆私家车沿车道中心平稳前行，路缘边偶见一辆电动自行车经过",
    ],
    "S2": [
        "路口短截段此刻车流稀少较为畅通，严重磨损的路口标线大面积直接裸露于画面中",
        "路口车道内停候着两三辆白色和深色家用小轿车，相邻车道有一辆小轿车平稳驶过，仅见车顶轮廓",
        "路口内有两三辆普通家用小轿车与一辆电动自行车分散通过，车身轻度遮挡极小一段标线",
        "路口有一两辆家用轿车缓慢通过，人行道边角偶见一两位行人等候过街，整体自然日常",
    ],
    "S3": [
        "该短截段车流稀疏，仅画面内有一辆白色小轿车沿行车道中心平稳行驶，路面磨损标线大面积裸露",
        "画面内车道上分散行驶着两辆普通家用轿车与一辆厢式货车，车距宽裕，自然呈现真实车道宽度",
        "该短截段此刻仅有两辆银色与深色小轿车顺车道平稳前行，画面简洁真实",
    ],
    "S4": [
        "公路短截段此刻较为冷清，仅画面内有一辆白色小轿车顺车道平稳驶过，磨损标线完整显现",
        "双向车道上分别有一辆轻型货车和一辆普通家用轿车错向沿各自车道行驶，尺度比例真实",
        "路面上有两三辆普通家用轿车顺车道分散通行，路侧边角偶有一辆停靠小车",
    ],
    "S5": [
        "管控短截段此刻处于平峰期，仅画面内有一辆小轿车缓慢通过，地面严重磨损的交通标线完整露出",
        "通道内有两三辆家用轿车正顺车道缓慢通过管控区，车身尺度自然真实",
        "管控区车道上有两辆普通小轿车与一辆SUV缓慢驶过，路侧人行道偶见一两位行人",
    ],
    "S6": [
        "该短截段与通道此刻较为畅通，仅路侧泊位停靠着三四辆普通小轿车并留出多处空位，磨损残缺的标线完整露出",
        "通道内有一辆白色小轿车缓慢驶过，一侧路边断续停放着两三辆日常家用轿车",
        "主通道上有一辆小型厢式货车和一辆小轿车顺车道驶过，路面磨损标线完整露出",
    ],
}


# ---------------------------------------------------------------- 确定性配额分配与平滑交错引擎

def _hash01(text):
    return int(sha256(text.encode("utf-8")).hexdigest()[:12], 16) / float(0x1000000000000)


def _uniform_slots(tag, values, total):
    """按均匀配额铺满 total 个槽位并做确定性洗牌。"""
    n = len(values)
    q, r = divmod(total, n)
    order = sorted(range(n), key=lambda i: _hash01(f"{tag}:rem:{i}"))
    slots = []
    for idx in range(n):
        cnt = q + (1 if idx in order[:r] else 0)
        slots.extend([values[idx]] * cnt)
    indices = sorted(range(total), key=lambda i: _hash01(f"{tag}:shuf:{i}"))
    return [slots[i] for i in indices]


def _weighted_slots(tag, entries, total):
    """entries: [(group, text, weight), ...] 按最大余额法精确凑满 total 并确定性洗牌。"""
    wsum = sum(w for _, _, w in entries)
    raw = [total * w / wsum for _, _, w in entries]
    counts = [int(x) for x in raw]
    rem = total - sum(counts)
    by_frac = sorted(
        range(len(entries)),
        key=lambda i: (-(raw[i] - counts[i]), _hash01(f"{tag}:wrem:{i}")),
    )
    for i in by_frac[:rem]:
        counts[i] += 1
    slots = []
    for entry, cnt in zip(entries, counts):
        slots.extend([entry] * cnt)
    indices = sorted(range(total), key=lambda i: _hash01(f"{tag}:wshuf:{i}"))
    return [slots[i] for i in indices]


def _quota_slots(tag, quota_map):
    slots = []
    for k, cnt in quota_map.items():
        slots.extend([k] * cnt)
    indices = sorted(range(len(slots)), key=lambda i: _hash01(f"{tag}:qshuf:{i}"))
    return [slots[i] for i in indices]


def _marking_pool(scene_group, marking_type):
    """根据场景群挑选语义严格自洽的标线描述池。"""
    if marking_type == "M1":
        if scene_group == "S3":
            return MARKING_DESCS[("M1", "highway")]
        if scene_group == "S6":
            return MARKING_DESCS[("M1", "lot")]
        return MARKING_DESCS[("M1", "urban")]
    if marking_type == "M2":
        return MARKING_DESCS[("M2", "general")]
    if marking_type == "M3":
        if scene_group in ("S3", "S4"):
            return MARKING_DESCS[("M3", "highway")]
        return MARKING_DESCS[("M3", "urban")]
    if marking_type == "M4":
        if scene_group == "S3":
            return MARKING_DESCS[("M4", "highway")]
        return MARKING_DESCS[("M4", "urban")]
    if marking_type == "M5":
        if scene_group == "S3":
            return MARKING_DESCS[("M5", "highway")]
        if scene_group == "S5":
            return MARKING_DESCS[("M5", "control")]
        return MARKING_DESCS[("M5", "urban")]
    if marking_type == "M6":
        if scene_group == "S6":
            return MARKING_DESCS[("M6", "lot")]
        return MARKING_DESCS[("M6", "urban")]
    raise KeyError((scene_group, marking_type))


def _orientation_pool(scene_group, marking_type):
    if scene_group == "S2" or (scene_group == "S5" and marking_type == "M2"):
        return ORIENTATIONS["intersection"]
    return ORIENTATIONS["linear"]


def _interleave_records(tag, records, axes):
    """多维联合赤字贪心平滑交错，确保前 SMALL_COUNT（20 张）严格覆盖所有维度且无连续扎堆。"""
    total = len(records)
    target_ratio = {}
    for axis in axes:
        counts = {}
        for rec in records:
            v = rec[axis]
            counts[v] = counts.get(v, 0) + 1
        target_ratio[axis] = {v: c / total for v, c in counts.items()}

    seen_counts = {axis: {} for axis in axes}
    pool = list(range(total))
    ordered = []
    for step in range(total):
        n_next = step + 1
        best_i = None
        best_score = None
        for idx in pool:
            rec = records[idx]
            score = 0.0
            for axis, weight in axes.items():
                v = rec[axis]
                cur = seen_counts[axis].get(v, 0)
                deficit = target_ratio[axis][v] * n_next - cur
                unseen = 3.0 if cur == 0 else 0.0
                score += weight * (deficit + unseen)
            tie = _hash01(f"{tag}:tie:{step}:{idx}") * 1e-4
            cand = score + tie
            if best_score is None or cand > best_score:
                best_score = cand
                best_i = idx
        pool.remove(best_i)
        chosen = records[best_i]
        ordered.append(chosen)
        for axis in axes:
            v = chosen[axis]
            seen_counts[axis][v] = seen_counts[axis].get(v, 0) + 1
    return ordered


def _assemble_prompt(view_text, alt, orient, skeleton, marking_desc, wear_desc, aging, traffic, light_text):
    return (
        f"{view_text}，{alt}，{orient}。"
        f"{skeleton}。"
        f"{marking_desc}，{wear_desc}。"
        f"{aging}，{traffic}。"
        f"{light_text}，{PHOTO_TAIL}。"
    )


def _build_all_items():
    total = COUNTS["road_marking_blur"]
    global_wears = _quota_slots("rmb_v3_wear", WEAR_QUOTAS)
    global_views = _weighted_slots("rmb_v3_view", VIEWS, total)
    global_lights = _weighted_slots("rmb_v3_light", LIGHTS, total)

    base_records = []
    for s in SCENE_GROUPS:
        s_total = sum(QUOTA_MATRIX[s].values())
        s_skels = _uniform_slots(f"rmb_v3_{s}_skel", SKELETONS[s], s_total)
        s_trafs = _uniform_slots(f"rmb_v3_{s}_traf", TRAFFICS[s], s_total)
        cursor = 0
        for m in MARKING_TYPES:
            q = QUOTA_MATRIX[s][m]
            if q <= 0:
                continue
            m_descs = _uniform_slots(f"rmb_v3_{s}_{m}_desc", _marking_pool(s, m), q)
            m_orients = _uniform_slots(f"rmb_v3_{s}_{m}_ori", _orientation_pool(s, m), q)
            for i in range(q):
                surf, skel_text = s_skels[cursor]
                base_records.append({
                    "scene_group": s,
                    "marking_type": m,
                    "surface": surf,
                    "skeleton": skel_text,
                    "marking_desc": m_descs[i],
                    "orient": m_orients[i],
                    "traffic": s_trafs[cursor],
                })
                cursor += 1

    base_records = _interleave_records(
        "rmb_v3_stage1",
        base_records,
        axes={"scene_group": 2.2, "marking_type": 2.2, "surface": 1.6},
    )

    for idx, rec in enumerate(base_records):
        w_type = global_wears[idx]
        v_type, v_text, _ = global_views[idx]
        l_type, l_text, _ = global_lights[idx]
        rec["wear_type"] = w_type
        rec["view_type"] = v_type
        rec["view_text"] = v_text
        rec["light_type"] = l_type
        rec["light_text"] = l_text

    ws_groups = {}
    surf_groups = {}
    view_groups = {}
    for idx, rec in enumerate(base_records):
        ws_groups.setdefault((rec["wear_type"], rec["surface"]), []).append(idx)
        surf_groups.setdefault(rec["surface"], []).append(idx)
        view_groups.setdefault(rec["view_type"], []).append(idx)

    for (w_type, surf), idxs in ws_groups.items():
        descs = _uniform_slots(f"rmb_v3_wd_{w_type}_{surf}", WEAR_DESCS[(w_type, surf)], len(idxs))
        for i, d in zip(idxs, descs):
            base_records[i]["wear_desc"] = d
    for surf, idxs in surf_groups.items():
        agings = _uniform_slots(f"rmb_v3_ag_{surf}", ROAD_AGINGS[surf], len(idxs))
        for i, a in zip(idxs, agings):
            base_records[i]["aging"] = a
    for v_type, idxs in view_groups.items():
        alts = _uniform_slots(f"rmb_v3_alt_{v_type}", ALTITUDES_BY_VIEW[v_type], len(idxs))
        for i, a in zip(idxs, alts):
            base_records[i]["alt"] = a

    ordered = _interleave_records(
        "rmb_v3_stage2",
        base_records,
        axes={
            "scene_group": 2.4,
            "marking_type": 2.4,
            "wear_type": 1.9,
            "view_type": 1.6,
            "light_type": 1.8,
            "surface": 1.5,
        },
    )

    items = []
    seen = set()
    for rec in ordered:
        s = rec["scene_group"]
        m = rec["marking_type"]
        surf = rec["surface"]
        v_type = rec["view_type"]
        alt = rec["alt"]
        orient = rec["orient"]
        traffic = rec["traffic"]
        aging = rec["aging"]

        prompt = _assemble_prompt(
            rec["view_text"], alt, orient, rec["skeleton"],
            rec["marking_desc"], rec["wear_desc"], aging, traffic, rec["light_text"],
        )
        if prompt in seen:
            found = False
            for alt_try in ALTITUDES_BY_VIEW[v_type]:
                for ori_try in _orientation_pool(s, m):
                    for ag_try in ROAD_AGINGS[surf]:
                        for tr_try in TRAFFICS[s]:
                            cand = _assemble_prompt(
                                rec["view_text"], alt_try, ori_try, rec["skeleton"],
                                rec["marking_desc"], rec["wear_desc"], ag_try, tr_try, rec["light_text"],
                            )
                            if cand not in seen:
                                alt, orient, aging, traffic, prompt = alt_try, ori_try, ag_try, tr_try, cand
                                found = True
                                break
                        if found:
                            break
                    if found:
                        break
                if found:
                    break
        seen.add(prompt)
        items.append({
            "task": "road_marking_blur",
            "scene_group": s,
            "marking_type": m,
            "wear_type": rec["wear_type"],
            "surface": surf,
            "view_type": v_type,
            "light_type": rec["light_type"],
            "alt": alt,
            "prompt": prompt,
        })
    return items


ALL_ITEMS = _build_all_items()


def build_items(task="road_marking_blur", count=None):
    """返回指定数量的结构化提示词条目（含多维标签，供 --dry-run 统计与出图使用）。"""
    if task not in COUNTS:
        raise KeyError(task)
    limit = COUNTS[task] if count is None else count
    if limit <= 0:
        raise ValueError("count 必须大于 0")
    if limit > len(ALL_ITEMS):
        raise ValueError(f"{task} 仅有 {len(ALL_ITEMS)} 条独立提示词，无法生成 {limit} 张")
    return [dict(item) for item in ALL_ITEMS[:limit]]


def build_prompts(task="road_marking_blur", count=None):
    """返回指定数量的纯提示词字符串列表。"""
    return [item["prompt"] for item in build_items(task, count)]


# ---------------------------------------------------------------- 导入自检断言（防 v1/v2 问题回退）
_FORBIDDEN_WORDS = (
    # CFG=1 没有负向分支：禁止否定句与排除词
    "不要", "禁止出现", "排除", "没有", "无任何", "严禁", "切忌", "非CG",
    # 满幅俯拍杜绝天空、地平线、广角畸变与飞行器机身
    "天空", "地平线", "广角", "螺旋桨", "云台", "机身",
    # 杜绝标注框、水印文字或鲜亮崭新触发词
    "标注框", "绿色框", "边界框", "高亮轮廓", "测试水印", "字幕",
    "崭新", "鲜亮", "雪白", "清晰锐利", "完全消失", "彻底看不见",
    # v1 试跑踩坑词：低斜角灭点透视、杂乱重线分叉、宽脏白抹痕与复合箭头
    "高架桥墩", "可见车辆顶面与自然侧面", "远处", "自下而上纵向延展", "贯通延伸",
    "实线和虚线", "白漆和黄漆", "并排施划", "复合箭头", "掉头加", "直行加",
    "块状剥离", "成片掀落", "锯齿状", "掉渣", "支离破碎", "鳞片状", "龟裂起皮",
    "分叉", "重线", "杂乱", "杂线", "污痕",
    # v2 试跑踩坑词：削弱磨损感的“清晰利落”词、容易画歪的直行+转弯并排组合
    "边界干净利落", "清晰可辨", "略显旧化", "细小点状", "左转箭头、右侧", "右转箭头",
)
_WEAR_ANCHORS = ("严重磨损", "严重褪色", "严重磨", "磨掉", "磨穿", "磨透", "褪成", "大段", "截断", "缺漆", "模糊")
_RECOGNIZE_ANCHORS = ("可辨", "残影", "轮廓", "走势", "走向", "残存", "隐约", "残迹", "印记")
_GEOMETRY_ANCHORS = ("笔直", "规整", "平行", "端正", "工整")

_expected_total = COUNTS["road_marking_blur"]
if sum(sum(row.values()) for row in QUOTA_MATRIX.values()) != _expected_total:
    raise ValueError(f"QUOTA_MATRIX 合计不等于 {_expected_total}")
if len(ALL_ITEMS) != _expected_total or len({x["prompt"] for x in ALL_ITEMS}) != _expected_total:
    raise ValueError(f"road_marking_blur: 提示词数量或唯一性不满足 {_expected_total}")

_expected_scenes = {"S1": 200, "S2": 176, "S3": 112, "S4": 128, "S5": 104, "S6": 80}
for _sk, _sv in _expected_scenes.items():
    _n = sum(1 for x in ALL_ITEMS if x["scene_group"] == _sk)
    if _n != _sv:
        raise ValueError(f"场景 {_sk} 配额异常：预期 {_sv}，实际 {_n}")

_expected_markings = {"M1": 176, "M2": 176, "M3": 144, "M4": 112, "M5": 112, "M6": 80}
for _mk, _mv in _expected_markings.items():
    _n = sum(1 for x in ALL_ITEMS if x["marking_type"] == _mk)
    if _n != _mv:
        raise ValueError(f"标线类型 {_mk} 配额异常：预期 {_mv}，实际 {_n}")

for _wk, _wv in WEAR_QUOTAS.items():
    _n = sum(1 for x in ALL_ITEMS if x["wear_type"] == _wk)
    if _n != _wv:
        raise ValueError(f"磨损类型 {_wk} 配额异常：预期 {_wv}，实际 {_n}")

_small_slice = ALL_ITEMS[:SMALL_COUNT]
for _key, _expected_set, _name in (
    ("scene_group", set(SCENE_GROUPS), "场景群"),
    ("marking_type", set(MARKING_TYPES), "标线类型"),
    ("wear_type", set(WEAR_TYPES), "磨损机理"),
    ("view_type", set(VIEW_GROUPS), "视角"),
    ("light_type", set(LIGHT_GROUPS), "光影天气"),
    ("surface", {"asphalt", "cement"}, "路面材质"),
):
    _got = {x[_key] for x in _small_slice}
    if _got != _expected_set:
        raise ValueError(f"--small 前 {SMALL_COUNT} 条未覆盖全部{_name}：缺少 {_expected_set - _got}")

for _idx, _item in enumerate(ALL_ITEMS, 1):
    _p = _item["prompt"]
    if not any(k in _p for k in ("填满", "铺满")):
        raise ValueError(f"第 {_idx} 条缺少满幅地面视场锁定")
    if not any(k in _p for k in _WEAR_ANCHORS):
        raise ValueError(f"第 {_idx} 条缺少强磨损/褪色锚点词")
    if not any(k in _p for k in _RECOGNIZE_ANCHORS):
        raise ValueError(f"第 {_idx} 条缺少残影可辨锚点词")
    if not any(k in _p for k in _GEOMETRY_ANCHORS):
        raise ValueError(f"第 {_idx} 条缺少规整几何锚点词")
    if _item["marking_type"] == "M2" and "箭头" in _p:
        raise ValueError(f"第 {_idx} 条 M2 斑马线不应附带额外箭头，避免停止线后逆向/畸形箭头")
    if _item["surface"] == "cement":
        for _bad_m in ("沥青", "柏油"):
            if _bad_m in _p:
                raise ValueError(f"第 {_idx} 条水泥路混入沥青词「{_bad_m}」")
    if _item["scene_group"] == "S3":
        for _bad_hw in ("斑马线", "人行横道", "电动自行车", "三轮车", "路内停车"):
            if _bad_hw in _p:
                raise ValueError(f"第 {_idx} 条高速场景混入违和词「{_bad_hw}」")
    for _bad in _FORBIDDEN_WORDS:
        if _bad in _p:
            raise ValueError(f"第 {_idx} 条混入禁用词「{_bad}」")
