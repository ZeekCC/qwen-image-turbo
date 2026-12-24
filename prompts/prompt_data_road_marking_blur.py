# -*- coding: utf-8 -*-
"""交通标志标线模糊检测（800 张纯正样本）无人机文生图提示词库 v1（Qwen-Image-2.1 原版 base / Turbo）。

设计依据：《交通标志标线模糊提示词设计.md》（v1），面向城市道路、公路及交通管控区域无人机 AI 目标检测训练：
  1. **紧贴参考实拍与目标检测需求**：覆盖 6 类高频交通标线与地面交通标志（M1 导向箭头与车道线 /
     M2 人行横道斑马线与停止线 / M3 双黄线、单黄线与车道虚实线 / M4 导流线、黄色网格禁停区与减速标线 /
     M5 路面文字与图形交通标志 / M6 路侧泊位线、机非分界与管控区综合标线）。
  2. **四级真实物理磨损机理正交覆盖**：D1 车轮碾压磨穿断档（轮迹双轨磨损）/ D2 整体风化褪色发灰泛淡 /
     D3 热熔漆皮剥落掉渣与锯齿残缺 / D4 路面修补覆盖、裂缝截断与泥灰油污复合遮损；
     每条提示词均锚定「明显模糊残缺」与「原有轮廓仍可辨识」的双重平衡，既杜绝模型默认画出鲜亮新漆，
     也避免标线彻底消失导致无法标注。
  3. **6 大真实道路与管控场景 × 沥青/水泥双材质严格隔离**：
     S1 城市主次干道 / S2 城市十字与T字路口 / S3 高速公路、快速路与互通匝道 /
     S4 国省道、县乡公路与城郊干线 / S5 交通管控区域（学校、医院、收费站、检查站、枢纽严管路段）/
     S6 工业园区、老旧支路与地面停车场通道；高速场景物理禁用斑马线、路侧泊位与非机动车，
     水泥混凝土道路物理禁用沥青/柏油词汇。
  4. **多高度多倾角满幅无人机俯拍 + 5 类真实光影天气**：
     45% 中低空陡斜俯拍（55°~68°，25~45m）+ 25% 高空大倾角强俯拍（70°~78°，38~65m）+
     30% 低中空近垂直俯拍（82°~88°，18~38m），搭配 4 类道路走向（纵向、斜向、横向、交叉）与
     5 类光照（阴天柔光、晴天斑驳树影、晴天温和日光、雨后微湿反光、清晨傍晚偏暖光），
     全幅地面实景无天空无地平线，纯正向描述零否定触发词。
"""

from hashlib import sha256

TASK_NAMES = {
    "road_marking_blur": "交通标志标线模糊",
}
TASKS = list(TASK_NAMES)

COUNTS = {
    "road_marking_blur": 800,
}
SMALL_COUNT = 20  # --small 试跑张数（全覆盖 6 场景 × 6 标线类型 × 4 磨损机理 × 3 视角 × 5 光影 × 双材质）

# ---------------------------------------------------------------- 固定实拍尾段（纯正向，低饱和日常巡检质感）
PHOTO_TAIL = (
    "真实无人机道路巡检航拍实拍照片，低饱和轻微偏灰的日常监控成像色调，"
    "镜头光学质感柔和自然、纪实摄影风格、色彩还原真实，画面干净无水印"
)

# ---------------------------------------------------------------- 视角配置（45% 陡斜 + 25% 高空强俯 + 30% 近垂直）
VIEWS = [
    (
        "steep_oblique",
        "无人机中低空陡斜俯拍巡检，俯角约58度，标准航拍镜头向下斜拍局部路段与两侧路缘，"
        "可见车辆顶面与自然侧面层次，整幅画幅从顶边到底边全部被路面、路侧铺装与树冠屋顶边角填满",
        22,
    ),
    (
        "steep_oblique",
        "无人机中空陡斜俯拍巡检，俯角约65度，中焦航拍镜头平直俯瞰局部道路横断面与两侧路缘设施，"
        "画面透视自然平稳，整幅画幅上下左右全部被地面实景、通行车辆与周边树冠填满",
        23,
    ),
    (
        "high_oblique",
        "无人机高空大倾角强俯拍巡检，俯角约72度，中焦航拍镜头拉宽视野俯瞰较长路段与多条车道标线，"
        "整幅画面四周完全被道路、绿化带与路侧地面景物铺满",
        13,
    ),
    (
        "high_oblique",
        "无人机高空强俯拍巡检，俯角约77度，标准航拍镜头向下俯瞰宽阔路段及周边交通设施，"
        "画幅从顶边到底边全部被地面实景与道路结构铺满",
        12,
    ),
    (
        "near_vertical",
        "无人机低中空近垂直俯拍巡检，俯角约83度，中焦航拍镜头近乎垂直向下俯瞰路面标线与路侧边缘，"
        "车道与标线几何形态直观平展，整幅画面四周完全被路面与人行道等地面景物填满",
        15,
    ),
    (
        "near_vertical",
        "无人机低中空垂直俯拍巡检，俯角约87度，标准航拍镜头正向下俯拍局部路段与路面纹理细节，"
        "标线走势与路面裂纹胎印一目了然，整幅画幅完全被地面实景铺满",
        15,
    ),
]

VIEW_GROUPS = ("steep_oblique", "high_oblique", "near_vertical")
VIEW_LABELS = {
    "steep_oblique": "中低空陡斜俯拍(58°~65°)",
    "high_oblique": "高空大倾角强俯拍(72°~77°)",
    "near_vertical": "低中空近垂直俯拍(83°~87°)",
}

# 按视角匹配合理飞行高度（避免近垂直太高导致细节失真、高空强俯太低失比例）
ALTITUDES_BY_VIEW = {
    "steep_oblique": [
        "飞行高度离地约26米",
        "飞行高度离地约32米",
        "飞行高度离地约38米",
        "飞行高度离地约44米",
    ],
    "high_oblique": [
        "飞行高度离地约42米",
        "飞行高度离地约48米",
        "飞行高度离地约55米",
        "飞行高度离地约62米",
    ],
    "near_vertical": [
        "飞行高度离地约18米",
        "飞行高度离地约24米",
        "飞行高度离地约30米",
        "飞行高度离地约36米",
    ],
}

# 道路走向（打破单一垂直构图，提升目标检测方向鲁棒性）
ORIENTATIONS = {
    "linear": [
        "道路沿画幅略微倾斜地纵向贯通延伸",
        "道路沿画幅呈斜对角方向平直斜穿画面",
        "道路沿画幅自下而上纵向延展并略有轻微偏角",
        "道路沿画幅横向展开并略带自然斜度",
    ],
    "intersection": [
        "两条道路在画面中呈十字交叉展开，交汇处略带自然偏角",
        "主干道沿画幅斜向延伸并与侧向支路交汇成丁字路口",
        "路口主路沿画幅纵向偏斜延展，横穿斑马线与停止线斜向跨过车道",
        "多向车道在路口处横向与纵向交错铺开，人行横道与导向车道分区明显",
    ],
}

# ---------------------------------------------------------------- 5 大光影与天气（35/28/15/14/8）
LIGHTS = [
    (
        "overcast",
        "阴天均匀柔和漫射光，光线平缓柔和，车辆底盘与树冠下方呈自然接触暗影，路面明暗过渡平稳",
        18,
    ),
    (
        "overcast",
        "多云天气柔和自然昼光，云层漫射均匀照亮整段路面与两侧绿化，老化标线与旧路面的微弱灰阶反差自然真实",
        17,
    ),
    (
        "sunny_dappled",
        "晴朗上午明亮自然日光，路侧茂密行道树冠与信号灯杆在路面局部投下斑驳自然的斜向树影，受光面颗粒质感清晰",
        14,
    ),
    (
        "sunny_dappled",
        "晴天下午斜射自然阳光，建筑边角、树冠与路灯杆在道路一侧投下清晰深色斜影，向阳路面泛出轻微灰白光泽",
        14,
    ),
    (
        "sunny_soft",
        "晴天中午前后温和自然日光，物体阴影较短而紧贴车底，褪色路面与风化标线呈现真实微灰的自然昼光观感",
        15,
    ),
    (
        "post_rain",
        "阵雨过后微湿路面与阴晴交替自然光，局部车辙带与低洼处残留浅薄水渍与柔和天光漫反射，湿暗路面使磨损标线更显朦胧发暗",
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
    "post_rain": "雨后微湿水渍反光",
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
    "M1": "M1·导向箭头与车道线",
    "M2": "M2·人行横道斑马线与停止线",
    "M3": "M3·双黄线/单黄线/车道虚实线",
    "M4": "M4·导流线/黄色网格线/减速标线",
    "M5": "M5·路面文字与图形交通标志",
    "M6": "M6·泊位标线/机非分界/管控综合标线",
}

# 4 类磨损与模糊物理机理（30% / 28% / 24% / 18% → 240 / 224 / 192 / 144）
WEAR_TYPES = ("D1", "D2", "D3", "D4")
WEAR_LABELS = {
    "D1": "D1·车轮碾压磨穿断档",
    "D2": "D2·整体风化褪色发灰",
    "D3": "D3·热熔漆皮剥落掉渣残缺",
    "D4": "D4·路面修补裂缝截断与泥灰遮损",
}
WEAR_QUOTAS = {"D1": 240, "D2": 224, "D3": 192, "D4": 144}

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

# ---------------------------------------------------------------- 32 套高差异道路骨架（严格标注 asphalt / cement，绝不写鲜亮标线）
SKELETONS = {
    "S1": [
        (
            "asphalt",
            "中国城市双向四车道旧深灰沥青林荫主干道，两侧密布浓绿行道树冠，路侧可见灰色混凝土路缘石、"
            "人行道边角、白色悬臂信号灯杆与局部中央蓝白矮护栏",
        ),
        (
            "asphalt",
            "中国城市双向六车道老化沥青主干道，中央设有绿化隔离带或白色金属栏杆，两侧分布路灯杆、"
            "公交港湾站台边角、行道树与沿街建筑屋顶边缘",
        ),
        (
            "asphalt",
            "中国老城区沿街商业次干道风化灰暗沥青路面，两侧为灰色地砖人行道、街边商铺遮雨棚边角、"
            "行道树树池与零星停靠的电动自行车",
        ),
        (
            "asphalt",
            "中国城市高架桥下辅路老旧沥青多车道，一侧紧邻混凝土高架桥墩与隔离护栏，另一侧为路缘绿化带、"
            "非机动车道与公交站台边缘",
        ),
        (
            "asphalt",
            "中国城市新区宽阔双向四车道泛白旧沥青次干道，两侧为规整花岗岩路缘石、低矮灌木绿篱、"
            "人行道铺装与电子警察龙门架横杆",
        ),
        (
            "asphalt",
            "中国南方城市老旧双车道带机非混行侧带的深灰沥青街道，两旁香樟行道树枝叶伸展至路缘上方，"
            "路边分布红色消防栓、雨水篦子与旧建筑外檐",
        ),
    ],
    "S2": [
        (
            "asphalt",
            "中国老城区城市十字路口风化浅灰沥青路面，街角紧邻混凝土人行道与浅灰条纹盲道砖带，"
            "路缘旁嵌有圆形铸铁雨水井盖，拐角立有交通信号灯杆、路缘隔离柱与茂密绿树",
        ),
        (
            "asphalt",
            "中国城市主次干道丁字交汇路口旧深灰沥青路面，路口上方横跨白色悬臂交通信号灯与监控卡口横杆，"
            "四周分布浓绿行道树、灰色缘石转角与商铺人行道",
        ),
        (
            "asphalt",
            "中国城市繁忙商业街区多车道信号灯交叉口磨损沥青路面，四角为宽阔地砖人行道、护栏隔离转角、"
            "二次过街安全岛与路侧树池",
        ),
        (
            "asphalt",
            "中国居民区与城市次干道衔接路口旧沥青路面，路口一侧连着小区大门石墩与人行道坡道，"
            "路边可见绿篱绿化带、公交站牌边角与路灯杆",
        ),
        (
            "asphalt",
            "中国城市立交桥下多向分流交叉路口陈旧沥青路面，周围分布混凝土桥墩基础、反光防撞桶、"
            "右转渠化小岛与路侧草坪边角",
        ),
        (
            "cement",
            "中国南方老城区旧水泥混凝土板铺设的街道十字路口，浅灰水泥板面纵横分布明显板块伸缩缝，"
            "街角连着旧灰砖人行道、盲道、铁艺护栏与老行道树",
        ),
    ],
    "S3": [
        (
            "asphalt",
            "中国双向四车道老旧沥青高速公路主线路段，中央为波纹钢护栏与防眩绿植隔离带，"
            "两侧为硬路肩与波形金属边护栏，路外可见边坡草地与排水沟",
        ),
        (
            "asphalt",
            "中国高速公路互通立交分流与合流匝道口老化沥青路面，主线与弯道匝道呈V形夹角展开，"
            "分流鼻端设黄黑防撞桶与金属护栏，两侧为修剪绿坡",
        ),
        (
            "asphalt",
            "中国城市高架快速路老化深灰沥青桥面及下桥匝道衔接段，两侧为灰色混凝土防撞墙与声屏障顶部边缘，"
            "路面留有高频车流碾压的发亮车辙带",
        ),
        (
            "asphalt",
            "中国城郊快速路主辅道出入口风化旧沥青路面，主道与辅道之间以低矮混凝土隔离墩和绿化带分隔，"
            "路侧分布金属护栏与指路门架立柱",
        ),
        (
            "asphalt",
            "中国山区高速或城际高速弯道段泛白老化沥青路面，双幅车道顺弯道舒缓延展，中央设水泥隔离墙，"
            "外侧为防撞护栏与翠绿山坡林木边角",
        ),
    ],
    "S4": [
        (
            "asphalt",
            "中国国省道双向两车道风化灰白沥青公路，路面粗糙偏旧，两侧为碎石土路肩、排水边沟、"
            "行道杨树与农田林地边缘",
        ),
        (
            "asphalt",
            "中国城郊重载货车频繁通行的双向四车道旧沥青干线公路，路面车辙压痕深重，"
            "路侧为低矮砖墙、维修厂空地、电线杆与零星灌木",
        ),
        (
            "cement",
            "中国县城老旧水泥混凝土板块街道，双向两至四车道浅灰水泥路面纵横留有黑色灌缝伸缩缝，"
            "两侧为水泥人行道、卷帘门临街商铺边角与行道树",
        ),
        (
            "cement",
            "中国乡镇穿镇水泥混凝土公路与平交道口，灰白风化水泥板面略带尘土与局部起砂，"
            "路侧分布农居院墙边角、石砌水沟、电线杆与路边杂草",
        ),
        (
            "asphalt",
            "中国丘陵或山区二级盘山沥青公路缓弯路段，一侧紧靠石砌挡墙与山坡绿植，"
            "另一侧为钢制波形护栏、路肩碎石与低矮灌丛",
        ),
    ],
    "S5": [
        (
            "asphalt",
            "中国中小学门前城市交通管控路段旧沥青路面，一侧紧邻校园红砖围墙、铁艺校门伸缩门前空地、"
            "隔离防撞柱与人行道护栏，路边立有警示爆闪灯杆",
        ),
        (
            "asphalt",
            "中国大型医院或政务中心出入口交通管控区老化沥青道路，路侧连着院区车道闸口、人行道隔离栏、"
            "锥桶与等待通道，周边行道树与建筑檐口环绕",
        ),
        (
            "cement",
            "中国公路或高速公路收费站外广场水泥混凝土管控区，宽阔浅灰水泥板面分设多条缴费通道安全岛、"
            "黄黑防撞墩、岗亭雨棚边缘与渠化锥桶",
        ),
        (
            "asphalt",
            "中国公路交警检查站与治安卡口交通管控区旧沥青路面，路面以反光锥桶与移动护栏渠化出减速查验通道，"
            "一侧可见蓝色执勤岗亭屋顶、检查棚边角与待检车位",
        ),
        (
            "asphalt",
            "中国火车站或客运枢纽外围严管接驳路段陈旧沥青路面，一侧紧贴站前花岗岩广场与不锈钢隔离栏杆，"
            "另一侧为即停即走通道、电子抓拍横杆与公交车道",
        ),
    ],
    "S6": [
        (
            "cement",
            "中国工业园区与物流园区重型货车常年碾压的旧水泥混凝土主干道，宽厚浅灰水泥板面布满伸缩缝与尘灰，"
            "两侧紧邻蓝灰彩钢瓦厂房檐口、绿化隔离带与卸货院门",
        ),
        (
            "asphalt",
            "中国老旧城区支路单行道与路内泊位带风化旧沥青路面，道路偏窄，两侧为老居民楼底商檐口、"
            "行道树、雨水井盖与局部贴边停靠的居民小轿车",
        ),
        (
            "asphalt",
            "中国商圈背街与写字楼地下车库出入口衔接段旧沥青通道，路侧紧邻花岗岩步街、石球隔离墩、"
            "地库坡道雨棚边角与外卖非机动车停放带",
        ),
        (
            "asphalt",
            "中国大型露天地面停车场内部行车通道与出入口旧沥青场地，通道两侧排列成排划线车位与绿植树池，"
            "场边可见道闸栏杆、照明灯杆与周边围墙",
        ),
        (
            "cement",
            "中国老旧住宅小区出入口与周边机非混行水泥混凝土支路，泛灰水泥路面上分布井盖与修补痕迹，"
            "两侧为社区红砖围墙、门卫岗亭边角与停靠的电动自行车",
        ),
    ],
}

# ---------------------------------------------------------------- 6 大标线与地面标志描述（按场景语境细化，绝不写鲜亮/崭新）
MARKING_DESCS = {
    # M1: 导向箭头 + 伴随车道线（最核心，直接对应图1/图2）
    ("M1", "urban"): [
        "多条车道内施划的白色直行导向箭头、左转及直行右转复合箭头与两侧白色车道分界虚实线、中央双黄线普遍严重磨损模糊",
        "路口上游车道内并排施划的白色直行箭头与左转弯导向箭头，连同相邻白色车道分界实线和虚线均出现大面积褪色发灰与局部残缺",
        "机动车道内白色直行箭头、掉头加左转导向箭头及车道边侧分界线长期受车流碾压，漆面斑驳暗淡、多处边缘破损模糊",
        "多车道路面上的白色直行、右转导向箭头与同向白色分道虚线、中央分隔双黄线呈现明显老化磨损与断续不清",
    ],
    ("M1", "highway"): [
        "主线与分流段车道内施划的大型白色直行与出口导向箭头，连同两侧白色车道分界虚线和边缘实线均严重磨损发灰、局部残缺",
        "快速车道与匝道衔接段上的白色分流导向箭头及白色分道实线长期遭重载车流碾压，漆面褪暗斑驳、箭身局部磨断不清",
        "多车道合流与分流路面施划的白色合流导向箭头与长段白色虚实分道线明显风化褪色，箭头尾端与分界线局部剥落残缺",
    ],
    ("M1", "lot"): [
        "通道与支路路面施划的白色单向行驶导向箭头、转弯指引箭头及通道分界线严重磨损褪色，箭身发灰残缺、边缘斑驳模糊",
        "出入口渠化车道内的白色直行与转弯导向箭头连同路侧分界实线漆面陈旧掉漆，多处磨穿露底、指向轮廓暗淡不清",
    ],

    # M2: 斑马线 + 停止线（直接对应图3）
    ("M2", "general"): [
        "路口横跨车道的白色条状人行横道斑马线与前方白色横向停止线严重磨损模糊，车轮常压处的数条白杠大段磨淡残缺，邻近双黄线与导向箭头同样斑驳发灰",
        "路段过街白色人行横道斑马线连同双侧停止线长期受车辆刹车起步碾压，多条白色横杠中部磨穿断档、漆面发乌掉皮，整体清晰度显著下降",
        "信号灯交叉口宽幅白色人行横道斑马线、白色停止线与待行区边线大面积风化褪色，杠条边缘锯齿状剥落并缺失数段，斑马线明暗不均模糊不清",
        "道路口白色人行横道斑马线及前方横向停止线明显老化残缺，行车道轮迹位置的白漆几乎磨透露底，仅两端与缝隙间残存斑驳灰白漆痕",
    ],

    # M3: 双黄线 / 单黄实线 / 车道虚实线
    ("M3", "urban"): [
        "道路中央双黄实线、黄虚实线及同向白色车道分界虚线大段严重褪色模糊，双黄线泛成暗淡土黄并多处磨断缺口，白色虚线残存灰白断影",
        "双向车道中央黄色实线与路侧禁止停车黄色边缘线、机动车道白色分界虚线普遍老化掉漆，多段标线斑驳断续、难以连贯辨认",
        "城市道路中央双黄分隔线与两侧白色车道实线、虚线经历长期碾压日晒，漆层开裂剥落、局部缺失成段，与旧路面反差显著减弱",
        "多车道白色分界虚线、路口实线变道禁止线与中央双黄线整体暗淡灰白，多处节点被车轮磨穿或修补截断，标线连续性破损模糊",
    ],
    ("M3", "highway"): [
        "路段纵向白色车道分界虚线、行车道与路肩间白色实线及边缘实线大段风化磨损，漆面暗淡发灰、多节虚线磨断残缺",
        "公路中央双黄实线、弯道黄色单实线与两侧白色边缘线严重褪色斑驳，多处热熔漆剥落断档，线型发虚模糊",
        "多条白色分道虚线、边缘实线与中央分隔线在重载车辆长期压线位置严重磨耗，白漆泛灰发黑、局部脱落缺失，仅留隐约残痕",
    ],

    # M4: 导流线 / 黄色网格禁停区 / 减速标线
    ("M4", "urban"): [
        "路面施划的黄色交叉网格禁停区标线严重磨损模糊，网格边框与内部交叉斜线多处磨断剥落、黄漆褪成暗灰黄色",
        "渠化区路面施划的白色斜纹V形导流线与边缘白色实线大面积褪色掉漆，斜纹杠条在车流压过处磨穿残缺、轮廓斑驳浑浊",
        "路段路面施划的白色纵向菱形减速标线及横向白色震荡减速带漆面严重剥落发灰，多段短条残缺模糊不清",
        "分流口与出入口路面上的白色导流线与邻近黄色网格禁停线共同出现严重风化磨损，网纹与斜线断续缺口明显、色彩暗淡难以一眼辨清",
    ],
    ("M4", "highway"): [
        "分流鼻端与出入口路面施划的大面积白色V形斜纹导流线严重磨损褪色，多条斜纹漆皮大片剥落、被重车压出暗黑胎痕而模糊残缺",
        "弯道与主线路段车道两侧施划的白色纵向车行道边缘减速标线（鱼骨线）与横向白色减速线大面积磨淡断缺，短块白漆发灰斑驳",
        "分流三角区白色导流线与相邻白色实线严重老化发乌，边线与斜杠多处掉渣残缺、轮廓发虚不清",
    ],

    # M5: 路面交通文字与图形标志（地面标志）
    ("M5", "urban"): [
        "侧边非机动车道内施划的白色自行车路面图形标志与机非分界实线严重磨损模糊，车轮符号与车架线条剥落残缺、漆面发灰脏污",
        "专道内施划的黄色公交专用路面文字标志与黄色虚线严重褪色斑驳，文字笔画磨穿缺损、黄漆暗淡发白，局部难以辨识",
        "人行横道前方机动车道内施划的白色菱形预告图形标志严重磨损发灰，菱形边框多处断线掉漆、内部泛暗模糊",
        "车道地面施划的白色或黄色限速数字标志（如40或60）及“慢”字提示文字严重风化磨耗，数字与汉字笔画残缺斑驳、与旧路面反差微弱",
    ],
    ("M5", "highway"): [
        "各车道地面施划的大型白色限速数字标志（如80或100）及车道类型文字标线严重磨损发灰，数字笔画被车轮碾压磨穿残缺、轮廓模糊",
        "路段地面施划的黄色“慢”字警告文字标志与白色限速数字标志大幅褪色剥落，笔画断续发暗、辨识度明显降低",
        "行车道与边缘车道地面施划的白色大型路面文字及箭头组合标志长期风化磨耗，漆层起皮掉渣、多处缺角模糊不清",
    ],
    ("M5", "control"): [
        "交通管控路段地面施划的黄色“慢”字或“禁停”警示文字标志与白色菱形预告标线严重磨损褪色，笔画剥落发灰、局部残缺模糊",
        "管控区路面施划的白色“停让”“减速慢行”地面文字标志与导向图形大面积磨花脏污，字迹断续缺损、模糊难辨",
    ],

    # M6: 路侧停车泊位 / 机非分界 / 管控区综合标线
    ("M6", "urban"): [
        "道路一侧施划的白色或浅蓝色路内停车泊位矩形框线与车位编号标线严重磨损残缺，多处框线掉漆断档、漆面发灰污损、界线模糊不清",
        "路段机非分界白色实线、路侧禁停黄色边缘线与路内停车框线共同出现严重老化褪色，线体断续剥落、被尘灰覆盖难以分清边界",
        "管控路段路侧即停即走通道框线、黄色禁停边线及分道实线严重磨耗褪色，多处线角残缺发乌、标线模糊混乱",
    ],
    ("M6", "lot"): [
        "路侧与通道旁施划的成排白色停车泊位框线、通道边线与黄色消防禁停区框线大面积褪色剥落，框线断续不全、磨花模糊",
        "出入口与支路通道内施划的白色分道实线、路侧泊位框线及减速提示标线严重风化发灰，多处漆层磨穿残缺、边界模糊不清",
        "通道地面施划的多条白色车道引导分界线、泊位边线与黄色安全警示线大面积磨损发暗，漆皮脱落残缺、线迹斑驳模糊",
    ],
}

# ---------------------------------------------------------------- 4 类物理磨损机理描述（按材质区分，确保「明显模糊残缺 + 残影仍可辨识」）
WEAR_DESCS = {
    ("D1", "asphalt"): [
        "车辆轮胎长期高频碾压的双轨轮迹位置热熔漆面已彻底磨穿发黑，直接露出底下粗糙深灰沥青骨料，形成顺着行车方向的明显断档，轮迹两侧仍残存斑驳发灰的标线残影与原有轮廓",
        "车流反复滚压与刹车制动使标线中段沿轮胎轨迹大面积磨透褪淡，深色轮胎印叠加在灰白残漆上，标线呈断断续续的磨损状态但几何走势依然可辨",
        "行车道车轮碾压带上的标线漆层被磨薄磨穿、局部几近融入旧沥青底面，非碾压边缘部位尚留有斑驳褪色的残段，整体呈现典型的轮迹局部缺失磨损特征但原有标线轮廓仍可辨识",
    ],
    ("D1", "cement"): [
        "重车与日常车辆轮胎长期碾压的轮迹带将水泥面上的热熔漆磨穿磨光，露出底下浅灰泛白的水泥混凝土基面，形成明显的纵向断档，两侧仍残存发灰斑驳的标线轮廓可辨",
        "车轮反复摩擦使水泥路面上的标线在车辙位置大片磨淡缺失，灰黑胎印与残余浅淡漆痕交错，整体走向与原标线形态仍隐约可辨",
    ],
    ("D2", "asphalt"): [
        "标线长期日晒雨淋整体严重风化褪色失光，白漆变得灰暗发乌、黄漆褪为暗淡土黄或苍白淡黄，与风化发灰的旧沥青路面反差变弱，边缘毛糙发虚但整体轮廓仍可辨识",
        "整段标线漆面严重老化粉化，色彩发闷发暗、表面粗糙无光泽，在远近视野下均显朦胧不清、局部淡成浅灰印记，原有标线位置与走向依稀可辨",
        "多年风化使标线漆膜变薄发淡，白色泛成陈旧灰白、黄色褪成黯淡浅黄，局部区域几乎与灰旧沥青融为一体，边缘模糊但残存外形仍可辨认",
    ],
    ("D2", "cement"): [
        "标线在浅灰水泥混凝土路面上长期曝晒风化后严重褪色发淡，白漆发灰发乌、黄漆泛成暗淡土黄，与浅灰水泥底面对比度明显降低，边缘发虚模糊但原有轮廓仍可辨识",
        "水泥板面上的旧漆层整体粉化泛淡，标线色彩黯淡浑浊、多处淡成模糊浅影，整体排布与走向仍隐约可辨",
    ],
    ("D3", "asphalt"): [
        "老化热熔漆层龟裂起皮并呈片状、鳞片状大面积剥落掉渣，标线边缘呈明显不规则锯齿状残边，局部出现多处掉漆空洞与断裂缺口，露出底下深灰沥青但主干轮廓仍可辨识",
        "标线漆面严重脆化脱落，沿线出现大片斑驳麻点与块状掉漆缺口，原本连贯的线条变得支离破碎、残缺不全，残存斑块仍勾勒出原有标线走势",
        "多处标线发生块状剥离与边角缺损，白漆和黄漆成片掀落缺失，残余漆面布满细密龟裂纹，整体残缺模糊而轮廓依稀可辨",
    ],
    ("D3", "cement"): [
        "附着在水泥板面上的热熔标线漆皮大片翘起剥落，沿水泥伸缩缝和边角处严重掉渣缺损，呈现明显锯齿残边与多处不规则缺口，残余漆块仍保留原有标线轮廓可辨",
        "水泥路面标线因粘结老化呈块状脱落缺失，线条斑驳破碎、局部仅剩断续残片，原有几何形状仍依稀可辨",
    ],
    ("D4", "asphalt"): [
        "路面多道不规则黑色沥青灌缝线与局部方正沥青修补补丁直接横穿截断标线，被重铺覆盖的部分完全缺失未复划，叠加路面胎印与灰尘泥渍附着，使残余标线更加浑浊模糊但两端走向仍可辨识",
        "旧沥青路面的网状裂缝、管沟开挖回填新补丁将原有标线割裂覆盖缺失一截，周围残留灰尘、泥浆干痕与少量落叶污渍，令标线残缺不清而整体轮廓仍可辨认",
        "局部路面修补重铺遮盖了部分标线并造成明显断档，残存标线表面沾染暗黑轮胎擦痕、油污与细碎尘土，清晰度大幅下降但原标线走势依然可辨",
    ],
    ("D4", "cement"): [
        "水泥路面多道横向板块伸缩缝、局部浅色水泥修补块与裂缝将标线直接截断覆盖缺失一截，叠加厚薄不均的灰尘泥渍与胎印污染，使残余标线斑驳模糊但整体轮廓仍可辨识",
        "旧水泥混凝土板面局部破损修补与管槽回填覆盖了部分标线，未重划处形成明显缺口，周围覆盖轮胎黑痕与灰土污渍，标线断续模糊而走势仍可辨认",
    ],
}

# ---------------------------------------------------------------- 路面老化细节（严格区分 asphalt / cement）
ROAD_AGINGS = {
    "asphalt": [
        "旧沥青路面分布细小横向裂纹、修补接缝、零星圆形铸铁井盖与浅暗行车胎印",
        "风化发灰的沥青表层可见细密龟裂、深色沥青灌缝痕迹、路缘薄尘与雨水篦子",
        "老化沥青表面颗粒粗糙、带有长期行车留下的纵向暗色车辙印与局部方正补丁",
        "路段沥青路面色泽新旧不均，混杂局部压实补丁、浅细裂缝与路侧零星散落枯叶",
    ],
    "cement": [
        "浅灰水泥混凝土板面纵横分布明显伸缩缝、局部起砂露石子、圆形井盖与路缘薄尘",
        "老化水泥板块接缝处留有深灰灌缝痕与微裂纹，板面散布长期行车留下的浅暗轮胎印",
        "旧水泥混凝土路面色泽斑驳偏旧，带局部浅灰水泥补丁、伸缩缝破损边角与零星尘土",
    ],
}

# ---------------------------------------------------------------- 交通流与日常比例尺（按场景合规，25% 空旷 + 75% 真实人车）
TRAFFICS = {
    "S1": [
        "该截段路面此刻相对空旷仅远处有一两辆小轿车驶过，大部分老化标线完整裸露在画面中",
        "车道上分散行驶着三四辆日常白色、银灰与深色小轿车及一辆电动自行车，部分车轮正贴近或压过模糊标线",
        "同向与对向车道共有五六辆普通家用轿车、SUV与一辆小型三轮车错落通行，车辆尺度自然真实",
        "一侧车道有两三辆私家车和一辆城市公交车缓慢前行，路缘边零星有行人或电动车经过",
    ],
    "S2": [
        "路口此刻车流稀少较为畅通，磨损的路口交通标线大面积直接裸露于镜头下方",
        "路口车道内停候着两三辆白色和深色小轿车及一两辆电动自行车，对面车道有一辆轿车正驶过路口",
        "路口内有几辆家用小轿车和一辆快递三轮车分散转弯通行，局部车身轻度遮挡一小段磨损标线",
        "路口有少量车辆缓慢通过，人行道边角可见一两位行人等候过街，整体秩序自然日常",
    ],
    "S3": [
        "该段高速或快速路车流稀疏，仅远近各有一两辆小轿车沿行车道平稳行驶，路面标线大面积暴露",
        "车道上分散行驶着两三辆家用轿车与一辆厢式货车，车距宽裕，自然衬托出真实车道宽度",
        "车道上有两辆小轿车正顺着磨损标线边缘平稳行驶并变道汇流，路面视野开阔真实",
        "路段此刻仅有单辆银色SUV和远端一辆中型货车顺车道行驶，车流密度低且真实自然",
    ],
    "S4": [
        "路面此刻较为冷清，偶见一辆白色面包车或小轿车顺车道驶过，老化标线完整显现",
        "双向车道上分别有一辆轻型载货卡车和两辆普通家用小轿车错向行驶，带出真实公路比例",
        "路面上有两三辆家用轿车与一两辆两轮车分散通行，路侧边角偶有停靠小车",
        "道路上驶过一辆中卡货车与一辆深色轿车，轮胎压在磨损发灰的标线边缘",
    ],
    "S5": [
        "管控路段此刻处于平峰期车辆稀少，仅有一两辆小轿车缓慢通过，地面老化交通标线与标志完整露出",
        "通道内有两三辆私家车正排队减速通过管控区，车身局部轻压在褪色标线边角",
        "管控区车道有几辆家用轿车和一辆普通SUV缓慢驶过，路侧偶见少量行人经过",
        "管控通道内分布着三四辆缓慢通行的普通小轿车与轻型货车，车道与磨损标线层次清楚",
    ],
    "S6": [
        "该路段与通道此刻无拥堵，仅停靠着几辆日常小轿车或轻卡，大部分磨损标线直接裸露",
        "通道内有一两辆私家车正缓慢驶过，路侧断续停放着数辆普通家用轿车",
        "主通道上有一辆蓝色厢式货车和一辆小轿车驶过，车旁磨损发灰的路面标线自然可见",
        "路侧或场内划线车位停放着数辆各色普通小轿车并留出多处空位，空位处磨损残缺的标线直接露出",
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
    global_wears = _quota_slots("rmb_wear", WEAR_QUOTAS)
    global_views = _weighted_slots("rmb_view", VIEWS, total)
    global_lights = _weighted_slots("rmb_light", LIGHTS, total)

    # 先按场景 × 标线矩阵生成基础骨架槽位，保证场景内骨架均匀覆盖（含沥青/水泥双材质）
    base_records = []
    for s in SCENE_GROUPS:
        s_total = sum(QUOTA_MATRIX[s].values())
        s_skels = _uniform_slots(f"rmb_{s}_skel", SKELETONS[s], s_total)
        s_trafs = _uniform_slots(f"rmb_{s}_traf", TRAFFICS[s], s_total)
        cursor = 0
        for m in MARKING_TYPES:
            q = QUOTA_MATRIX[s][m]
            if q <= 0:
                continue
            m_descs = _uniform_slots(f"rmb_{s}_{m}_desc", _marking_pool(s, m), q)
            m_orients = _uniform_slots(f"rmb_{s}_{m}_ori", _orientation_pool(s, m), q)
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

    # 第一轮平滑交错：先让场景 × 标线 × 材质在 800 条序列中均匀分布
    base_records = _interleave_records(
        "rmb_stage1",
        base_records,
        axes={"scene_group": 2.2, "marking_type": 2.2, "surface": 1.6},
    )

    # 绑定正交的磨损机理、视角、高度与光照，再按全维度做第二轮联合交错（保证前 20 条全覆盖）
    # 按 (wear_type, surface) 与 (surface) 与 (view_type) 均匀分配具体文案
    for idx, rec in enumerate(base_records):
        w_type = global_wears[idx]
        v_type, v_text, _ = global_views[idx]
        l_type, l_text, _ = global_lights[idx]
        rec["wear_type"] = w_type
        rec["view_type"] = v_type
        rec["view_text"] = v_text
        rec["light_type"] = l_type
        rec["light_text"] = l_text

    # 细化 wear_desc / aging / alt
    ws_groups = {}
    surf_groups = {}
    view_groups = {}
    for idx, rec in enumerate(base_records):
        ws_groups.setdefault((rec["wear_type"], rec["surface"]), []).append(idx)
        surf_groups.setdefault(rec["surface"], []).append(idx)
        view_groups.setdefault(rec["view_type"], []).append(idx)

    for (w_type, surf), idxs in ws_groups.items():
        descs = _uniform_slots(f"rmb_wd_{w_type}_{surf}", WEAR_DESCS[(w_type, surf)], len(idxs))
        for i, d in zip(idxs, descs):
            base_records[i]["wear_desc"] = d
    for surf, idxs in surf_groups.items():
        agings = _uniform_slots(f"rmb_ag_{surf}", ROAD_AGINGS[surf], len(idxs))
        for i, a in zip(idxs, agings):
            base_records[i]["aging"] = a
    for v_type, idxs in view_groups.items():
        alts = _uniform_slots(f"rmb_alt_{v_type}", ALTITUDES_BY_VIEW[v_type], len(idxs))
        for i, a in zip(idxs, alts):
            base_records[i]["alt"] = a

    ordered = _interleave_records(
        "rmb_stage2",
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
        if prompt in seen:  # 极少数撞车：在同材质同场景合法池内依次微调高度 / 走向 / 老化 / 交通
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


# ---------------------------------------------------------------- 导入自检断言（改数据时第一时间报错）
_FORBIDDEN_WORDS = (
    # CFG=1 没有负向分支：禁止否定句与排除词，防止反向招出该物体
    "不要", "禁止出现", "排除", "没有", "无任何", "严禁", "切忌", "非CG",
    # 满幅俯拍杜绝天空、地平线、广角畸变与飞行器机身入画
    "天空", "地平线", "广角", "螺旋桨", "云台", "机身",
    # 杜绝参考图上的绿色标注框、水印文字或鲜亮崭新标线触发词
    "标注框", "绿色框", "边界框", "高亮轮廓", "测试水印", "字幕",
    "崭新", "鲜亮", "雪白", "清晰锐利", "完全消失", "彻底看不见",
)
_WEAR_ANCHORS = ("褪色", "磨损", "磨穿", "磨淡", "剥落", "掉漆", "断续", "残缺", "发灰", "模糊")
_RECOGNIZE_ANCHORS = ("可辨", "残影", "轮廓", "走势", "走向", "残存", "隐约")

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
        raise ValueError(f"第 {_idx} 条缺少磨损/褪色锚点词")
    if not any(k in _p for k in _RECOGNIZE_ANCHORS):
        raise ValueError(f"第 {_idx} 条缺少残影可辨锚点词")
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
