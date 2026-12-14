# -*- coding: utf-8 -*-
"""垃圾桶满溢检测（1400 张纯正样本）无人机文生图提示词库 v3（中焦 45~65m + 1:1 真实物理比例版）。

设计依据：《垃圾桶满溢提示词设计.md》（v3），结合 v1/v2 两轮 15 张 base 试跑实测回改，
面向 Qwen-Image-2.1 原版（base，40 步动态调度，默认不开 CFG / 不传 negative_prompt）深度优化：
  1. **破解「巨型垃圾桶」根因（注意力去过载 + 1:1 邻近物理尺子）**：
     - v2 在 75~110m 广角下又反复在 4 处（桶描述 + SCALES + LIGHTS + PHOTO_TAIL）强调
       「满溢垃圾桶清晰可辨」，导致模型把建筑/车辆画在 100m 尺度、却把垃圾桶单独放大 400% 成轿车大小。
     - v3 **整条提示词仅在街景中点名一次垃圾桶**（彻底从 LIGHTS / PHOTO_TAIL 中移除垃圾桶，
       删除独立的 SCALES 夸大段，禁用「清晰可辨」「细节清晰」等放大触发词）；
     - 垃圾桶严格锚定在人行道边缘树池/圆石墩/电动车泊位旁，直接以身边同等尺度的物体做 1:1 比例尺
       （「宽度与旁边单辆电动车相近」「与路过行人肩宽相当」「远小于旁边小轿车」）。
  2. **优化高度与焦段（45~65m + 中焦/标准镜头，去广角畸变）**：
     - 高度从 v2 的 75~110m 略降至 **45~65m**（画面横跨单条双车道马路 + 两侧人行道 + 楼顶边缘，
       与三张原始参考图完全对齐，1 米约占 50~65 像素，真实尺寸的垃圾桶自然可辨而不必被模型强行放大）；
     - 彻底删除「广角」（消除 v2 图 1 的鱼眼弯曲与天空角），改用 **中焦/标准航拍镜头**；
     - 俯角改为 **72°~78° 高空陡斜俯拍（70%）+ 84°~86° 近垂直俯拍（30%）**，既无天空又能自然看到
       垃圾桶侧面与顶部高出桶口的立体满溢形态。
  3. 保持 1400 张精确分层配额（5 场景 × 3 桶型 × 3 满溢等级 × 2 视角 × 4 光影）与前 15 条全维度平滑交错覆盖。
"""

from hashlib import sha256

TASK_NAMES = {
    "trash_overflow": "垃圾桶满溢",
}
TASKS = list(TASK_NAMES)

COUNTS = {
    "trash_overflow": 1400,
}
SMALL_COUNT = 15  # --small 试跑张数（全覆盖 5 场景 × 3 桶型 × 3 满溢等级 × 4 光影）

# ---------------------------------------------------------------- 画质尾巴（绝不重复提垃圾桶，防注意力放大）
PHOTO_TAIL = (
    "真实城市无人机巡检航拍照片，纪实摄影质感、自然写实、非CG渲染，"
    "低饱和真实监控航拍色调，画面干净无水印"
)

# ---------------------------------------------------------------- 视角与高度（45~65m，中焦/标准镜头，70% 陡斜 + 30% 近垂直）
VIEWS = [
    (
        "steep_oblique",
        "无人机高空陡斜俯拍，俯角约75度，中焦航拍镜头透视平直自然，单条街道纵向笔直延伸，只覆盖街道、两侧人行道与楼顶边缘，整幅画幅从顶边到底边全部被地面与建筑屋顶填满",
        24,
    ),
    (
        "steep_oblique",
        "无人机高空大倾角斜俯拍，俯角约72度，标准航拍镜头高悬于多层楼顶上方俯瞰街面与人行道，可见俯视车辆与路侧设施的自然侧面轮廓，画面四周全为地面街景与屋顶",
        23,
    ),
    (
        "steep_oblique",
        "无人机高空强斜俯视航拍，俯角约78度，中焦航拍镜头平直俯瞰双向马路、人行道铺装与建筑屋顶边角，整幅画面上下左右全部被地面与楼顶铺满",
        23,
    ),
    (
        "near_vertical",
        "无人机高空近垂直俯拍，俯角约84度，标准航拍镜头垂直向下俯瞰路口与街道横断面，车道线近乎平行，画面四周全部被地面铺装与建筑屋顶填满",
        15,
    ),
    (
        "near_vertical",
        "无人机高空接近垂直鸟瞰，俯角约86度，中焦航拍镜头正向下俯瞰街道、斑马线与两侧人行道边缘，整幅画幅完全被地面与屋顶铺满",
        15,
    ),
]

VIEW_LABELS = {
    "steep_oblique": "高空陡斜俯拍(72°~78°·可见侧面)",
    "near_vertical": "高空近垂直俯拍(84°~86°)",
}

ALTITUDES = [
    "飞行高度离地约45米",
    "飞行高度离地约50米",
    "飞行高度离地约55米",
    "飞行高度离地约60米",
    "飞行高度离地约65米",
]

# ---------------------------------------------------------------- 目标落位（严格贴紧人行道边缘/树池/圆石墩/电动车位，绝不浮在马路中央）
POSITIONS = [
    "紧挨画面左侧人行道外缘的树池旁",
    "紧挨画面右侧人行道外缘的树池旁",
    "紧靠画面中下部偏左人行道边缘的圆石墩旁",
    "紧靠画面中下部偏右人行道边缘的圆石墩旁",
    "紧贴画面中上部偏左步行道树池与电动车位旁",
    "紧贴画面中上部偏右步行道树池与电动车位旁",
    "紧挨画面中部偏左人行道外缘黄色停车框旁",
    "紧挨画面中部偏右人行道内侧墙边",
]

# ---------------------------------------------------------------- 光影天气（不提垃圾桶，只写整街光影）
LIGHTS = [
    (
        "overcast",
        "阴天均匀柔和漫射光，光照平缓无硬影，俯视车辆底部与树冠下方呈自然接触暗影，整体为真实城管无人机巡检的冷灰低饱和色调",
        20,
    ),
    (
        "overcast",
        "多云天气柔和自然昼光，云层漫反射均匀照亮沥青路面、浅灰地砖与建筑屋顶边缘，反差克制写实，路面略显自然车轮磨损感",
        20,
    ),
    (
        "sunny_shadow",
        "晴朗白天斜射阳光，路侧建筑在沥青马路与一侧人行道投下大片清晰的深色斜向阴影，向阳一侧路面与广场受直射光照亮，明暗分界自然",
        18,
    ),
    (
        "sunny_shadow",
        "晴天上午明亮斜射日光，路灯杆、电线杆、行道树冠与过路行人在浅灰沥青路面和人行道上投下细长清晰的斜影，受光地砖轻微泛亮，影向统一自然",
        17,
    ),
    (
        "sunny_bright",
        "晴天正午明亮自然强光，太阳高度角较高、屋顶与车辆阴影短而清晰，浅灰色人行道砖在阳光下自然偏亮，色彩写实通透",
        8,
    ),
    (
        "sunny_bright",
        "晴朗午后清亮自然阳光，道路标线、建筑屋顶与树影层次分明，地面受光面明亮自然",
        7,
    ),
    (
        "evening_damp",
        "晴转多云傍晚偏暖低角度斜射光，拉长的柔和暖色调建筑阴影斜跨整条街道与人行道，屋顶边缘与地面受光质感自然写实",
        5,
    ),
    (
        "evening_damp",
        "雨后初晴多云自然光，深灰色沥青马路与人行道地砖局部微湿并残留零星暗色水渍，标线与微湿路面带有克制的环境反光",
        5,
    ),
]

LIGHT_LABELS = {
    "overcast": "阴天/多云柔光",
    "sunny_shadow": "晴天斜射光(带建筑/树冠强影)",
    "sunny_bright": "晴天正午明亮强光",
    "evening_damp": "傍晚暖光/雨后微湿",
}

# ---------------------------------------------------------------- 五大城市场景群（S1~S5）
SCENE_GROUPS = ("S1", "S2", "S3", "S4", "S5")
SCENE_LABELS = {
    "S1": "S1·城镇/老城区沿街商住主干道",
    "S2": "S2·滨河/广场/十字路口步行道",
    "S3": "S3·商业街/餐饮农贸周边人行道",
    "S4": "S4·老旧小区/居民区通道与楼下点位",
    "S5": "S5·公园/学校/公交站/社区广场边缘",
}

BIN_GROUPS = ("single_bin", "double_bin", "multi_bin")
BIN_LABELS = {
    "single_bin": "单桶满溢",
    "double_bin": "双桶并排满溢",
    "multi_bin": "三至四桶分类点满溢",
}

OVERFLOW_LEVELS = ("crest_light", "heavy_bags", "severe_spill")
OVERFLOW_LABELS = {
    "crest_light": "桶口冒尖+脚下零星散落",
    "heavy_bags": "严重爆满+桶旁成袋倚靠",
    "severe_spill": "重度外溢坍塌成片",
}

# 1400 张精确分层配额表（场景 × 桶型 × 满溢等级）：
# 场景：S1 392(28%) / S2 308(22%) / S3 280(20%) / S4 252(18%) / S5 168(12%)
# 桶型：single_bin 490(35%) / double_bin 560(40%) / multi_bin 350(25%)
# 满溢：crest_light 490(35%) / heavy_bags 560(40%) / severe_spill 350(25%)
QUOTA_MATRIX = {
    "S1": {
        "single_bin": {"crest_light": 48, "heavy_bags": 55, "severe_spill": 34},
        "double_bin": {"crest_light": 55, "heavy_bags": 63, "severe_spill": 39},
        "multi_bin": {"crest_light": 34, "heavy_bags": 39, "severe_spill": 25},
    },
    "S2": {
        "single_bin": {"crest_light": 38, "heavy_bags": 43, "severe_spill": 27},
        "double_bin": {"crest_light": 43, "heavy_bags": 49, "severe_spill": 31},
        "multi_bin": {"crest_light": 27, "heavy_bags": 31, "severe_spill": 19},
    },
    "S3": {
        "single_bin": {"crest_light": 34, "heavy_bags": 39, "severe_spill": 25},
        "double_bin": {"crest_light": 39, "heavy_bags": 45, "severe_spill": 28},
        "multi_bin": {"crest_light": 24, "heavy_bags": 28, "severe_spill": 18},
    },
    "S4": {
        "single_bin": {"crest_light": 31, "heavy_bags": 35, "severe_spill": 22},
        "double_bin": {"crest_light": 35, "heavy_bags": 41, "severe_spill": 25},
        "multi_bin": {"crest_light": 22, "heavy_bags": 25, "severe_spill": 16},
    },
    "S5": {
        "single_bin": {"crest_light": 21, "heavy_bags": 24, "severe_spill": 14},
        "double_bin": {"crest_light": 24, "heavy_bags": 26, "severe_spill": 17},
        "multi_bin": {"crest_light": 15, "heavy_bags": 17, "severe_spill": 10},
    },
}

# ---------------------------------------------------------------- 五大场景大骨架（单条街道 + 两侧人行道 + 楼顶边缘，还原参考图视场）
SKELETONS = {
    "S1": [
        (
            "中国城镇沿街商住主干道，双车道灰黑色沥青马路居中纵向延伸，路中划有白色虚线与圆形井盖，"
            "一侧路缘划着黄色网格禁停带和黄色非机动车停放框，密密麻麻停满一长排电动自行车，"
            "外侧为浅灰透水砖人行道、圆石阻车墩、小行道树与多层商住楼屋顶边缘；"
            "{pos}，{bin_overflow}；{surround}"
        ),
        (
            "中国中小城市老城区主干道街景，双向两车道略带轮胎磨损的灰黑沥青马路漆有双斑马线、"
            "白色菱形预告标线与导向箭头，两侧紧贴宽阔浅灰地砖人行道、两排黄色电动车泊位与多层建筑屋顶边角；"
            "{pos}，{bin_overflow}；{surround}"
        ),
        (
            "中国县城生活主干道，笔直灰色沥青马路居中贯穿，两侧是浅灰地砖人行道、排列规整的行道树树池"
            "与多层商住楼平屋顶边缘，路缘施划着略带磨损的白色与黄色停车标线；"
            "{pos}，{bin_overflow}；{surround}"
        ),
    ],
    "S2": [
        (
            "中国南方城镇滨河十字路口与沿街步行道，交叉沥青马路路面略有车轮磨损并漆有白色斑马线与导向箭头，"
            "路口一侧紧邻浑浊黄褐色河道、跨河水泥小桥及红绿双色塑胶滨河绿道，另一侧为宽阔浅灰褐色地砖步行道；"
            "{pos}，{bin_overflow}；{surround}"
        ),
        (
            "中国城镇街道与石材小广场交界处，双车道沥青马路一侧衔接浅灰花岗岩铺装广场、"
            "红瓦飞檐古建屋顶一角与多层建筑灰白平屋顶边缘，广场与人行道交界处排着一列灰色圆石墩；"
            "{pos}，{bin_overflow}；{surround}"
        ),
        (
            "中国老城区T字交叉路口与转角步行道，浅灰地砖转角处设有红白花坛绿带与方形树池，"
            "外侧衔接带白色斑马线和导向箭头的沥青交叉马路，画幅边角露出多层屋顶与行道树冠；"
            "{pos}，{bin_overflow}；{surround}"
        ),
    ],
    "S3": [
        (
            "中国城镇生活商业街外侧街道，宽阔浅灰地砖人行道沿双车道沥青马路延伸，"
            "两侧多层旧混凝土平屋顶与局部蓝灰彩钢瓦屋顶边缘入画，人行道边沿划有黄色非机动车停放框并停满成排电动车；"
            "{pos}，{bin_overflow}；{surround}"
        ),
        (
            "中国老城区农贸市场外围街道与宽人行道，多层平屋顶建筑边缘紧贴宽敞灰色水泥地砖步道，"
            "外侧为略显磨损的城市沥青街道与斑马线，路边成排停放着电动三轮车与电瓶车；"
            "{pos}，{bin_overflow}；{surround}"
        ),
        (
            "中国中小城市商住街区临街步道与城市次干道，一侧为连续楼顶边缘与宽阔铺装人行道，"
            "另一侧为双向沥青马路、黄色非机动车泊位及排列整齐的行道树冠；"
            "{pos}，{bin_overflow}；{surround}"
        ),
    ],
    "S4": [
        (
            "中国老旧居民小区内部主通道，两侧为多层住宅楼灰白斑驳平屋顶边缘、"
            "太阳能板与空调外机，楼下灰黑色水泥沥青通道旁划有合法停车位并停着数辆家用轿车；"
            "{pos}，{bin_overflow}；{surround}"
        ),
        (
            "中国成熟社区居民区出入口与沿墙通道，深灰色旧沥青支路衔接外侧带斑马线的城市道路，"
            "两侧为居民楼屋顶边缘、探出的深绿色乔木树冠与沿墙成排停放的电动车；"
            "{pos}，{bin_overflow}；{surround}"
        ),
        (
            "中国城镇混合居民区楼间支路，灰黑色窄沥青路沿多层平屋顶住宅楼与红砖围墙延伸，"
            "路面可见井盖与黑黄减速带，两侧茂密的深绿树冠遮挡部分路面边角；"
            "{pos}，{bin_overflow}；{surround}"
        ),
    ],
    "S5": [
        (
            "中国城市主干道旁宽阔人行道与公交站区，浅灰铺砖人行道紧贴灰蓝色站台顶棚与规整绿化灌木带，"
            "外侧多车道沥青马路划有白色虚线、斑马线与导向箭头，边缘露出建筑屋顶；"
            "{pos}，{bin_overflow}；{surround}"
        ),
        (
            "中国城镇社区公园入口与外围步行绿道，宽敞的灰红拼色透水砖步道衔接深绿乔木树冠与绿篱，"
            "外侧紧邻城市沥青支路与彩色非机动车道；"
            "{pos}，{bin_overflow}；{surround}"
        ),
        (
            "中国中小城市校园围墙外围人行道与社区小广场边缘，浅灰石材铺装广场紧邻圆石墩、"
            "非机动车停放区与城市柏油马路，画幅边角可见建筑平屋顶与行道树冠；"
            "{pos}，{bin_overflow}；{surround}"
        ),
    ],
}

# ---------------------------------------------------------------- 周边真实城市肌理（每类 4 条，强真实尺寸参照）
SURROUNDS = {
    "S1": [
        "马路上有白色小货车、小轿车与骑行电动车正常行驶，人行道上有路人独自行走，街道上方斜跨几根黑色架空电线，两侧建筑屋顶边角自然入画",
        "双向马路上有白绿顶出租车和红色电动三轮车正常经过，黄色停车框里停满带遮阳伞的电动车，路侧立有多球中式路灯杆与行道树，对侧露出黑瓦与蓝色彩钢瓦屋顶",
        "道路标线略微褪色自然，圆形井盖清晰真实，人行道边圆石阻车墩排成一列，两侧多层建筑平屋顶与绿植露台自然入画，马路上车流稀疏有序",
        "沥青马路与浅灰人行道界限分明，行道树冠沿路缘排列，几辆家用轿车与电瓶车沿各自车道通行，街区整体呈现真实城市巡检风貌",
    ],
    "S2": [
        "交叉路口白色斑马线上有数名过马路的行人与骑电动车市民，沥青路面带有深色轮胎行车印迹，路口立有电线杆与多球华灯路灯，一辆小轿车与三轮车正沿路驶过",
        "周边多层建筑灰白平屋顶与局部灰瓦屋顶自然入画，路口花坛紫红三角梅与绿植克制真实，步行道上有零星散步居民，马路上有几辆小轿车有序通行",
        "路面白色箭头与斑马线略带日常磨损，路侧停放着零星共享单车与电动车，横跨路口的细黑色架空电线自然可见，路口整体格局开阔写实",
        "宽阔铺装广场与沥青交叉路对比自然，行道树冠疏密有致，小轿车、电动车与行人分散在各条车道与步行道上，比例真实协调",
    ],
    "S3": [
        "人行道上有零星提袋行走的路人，黄色框内整齐停放着成排电动车，外侧沥青马路车流平稳，几根黑色架空电线横跨街道上方",
        "周边老式商住楼屋顶排布着银色水箱与空调外机，人行道地砖略显灰尘旧化色差，路边停着几辆装货三轮车，城镇生活气息真实",
        "街道两侧行道树冠郁郁葱葱，相邻道路上有出租车、白色轿车与骑车路人正常经过，路侧圆石墩与停车标线自然真实",
        "建筑屋顶边缘与宽阔灰色人行道自然围合，马路路面略带车轮磨损，路侧树池与成排电动车构成真实城镇商业街风貌",
    ],
    "S4": [
        "画面两侧多层居民楼灰白平屋顶与深绿色梧桐树冠自然围合，小区绿化带灌木规整，不远处白色划线车位内停着几辆家用轿车，零星居民步行经过",
        "小区水泥路面略带局部修补色差与井盖，围墙边停放着一排电动车与蓝色顶棚车棚，周边多层住宅屋顶排列整齐，呈现真实老旧小区风貌",
        "楼间通道两侧高大香樟树冠层层叠叠，路侧停着零星共享单车与三轮车，楼顶水箱与杂物真实自然，整体低饱和写实",
        "社区支路路面可见白色减速标线与架空黑电线，院外衔接带斑马线的城市道路，周边多层与小高层平屋顶层次分明",
    ],
    "S5": [
        "路侧绿化灌木带修剪平整，人行道上有两三名步行市民，外侧主干道上有浅蓝色公交车与白色小轿车正常经过，道路标线自然写实",
        "步道旁大片香樟与法桐树冠绿荫浓郁，石材与透水砖铺装交错自然，划定泊位内停放着一排共享单车与电动车，零星行人漫步其间",
        "外围可见彩色非机动车道铺装、圆石阻车墩与成排树池，附近沥青马路上有正常行驶的小轿车与骑行者，空间开阔写实",
        "铺装石砖带有自然使用色差，远处住宅楼平屋顶与沿街建筑边缘自然围合，日常城市无人机巡检质感突出",
    ],
}

# ---------------------------------------------------------------- 桶型 × 满溢程度（精简单次提及 + 紧邻 1:1 物理尺子）
# 严格用旁边的「电动车 / 行人肩宽 / 圆石墩」锚定 1:1 真实大小，彻底杜绝模型把桶放大成轿车。
BIN_OVERFLOWS = {
    ("single_bin", "crest_light"): [
        "立着一个体积小巧、宽度与旁边单辆电动车相近的深绿色敞口塑料垃圾桶，桶口鼓出一小团高出桶沿的白色满溢垃圾，桶脚地砖零星掉着几个小纸团",
        "立着一个与路过行人肩宽差不多的小型墨绿色塑料垃圾桶，桶顶冒出高出桶口的白色满溢垃圾堆，桶底旁地面零星散落少量白色碎屑",
        "立着一个尺寸与旁边圆石墩相近的蓝绿色小型环卫垃圾桶，桶口上方鼓起一小团白色与浅褐色满溢塑料袋，桶脚旁掉着一两团小纸屑",
        "立着一个体积紧凑的小型灰绿色果皮箱，箱口塞满向外冒出的白色满溢垃圾团，箱脚地面零星散落几小件白色杂物",
    ],
    ("single_bin", "heavy_bags"): [
        "立着一个宽度与旁边单辆电动车相近的小型绿色敞口垃圾桶，桶口堆满高出桶沿的白色满溢塑料袋，桶旁地砖紧贴放着两三小袋鼓囊的白色垃圾袋",
        "立着一个与路人肩宽相当的深绿色小型塑料垃圾桶，桶顶鼓出高出桶口的白色与浅褐色满溢垃圾堆，桶脚紧靠散放着三四小袋白色与浅黄色垃圾袋",
        "立着一个尺寸紧凑的深灰色小型环卫垃圾桶，桶内垃圾爆满高出桶口形成白色小鼓包，桶旁紧贴堆着两三小袋白色和深色垃圾袋",
        "立着一个与旁边电动车车头大小相当的蓝色小型垃圾桶，桶口上方堆满高出沿口的白色满溢垃圾，桶脚紧靠桶身放着两三小袋白色垃圾袋",
    ],
    ("single_bin", "severe_spill"): [
        "立着一个宽度与单辆电动车相近的小型深绿色垃圾桶，桶口满溢的白色垃圾向外坍塌滑落，桶脚人行道地面溢散出一小片白色与深色垃圾袋小堆",
        "立着一个与路人肩宽差不多的小型墨绿色环卫垃圾桶，垃圾严重满溢高出桶口并外溢到脚下，桶周地砖铺散着四五个小白色垃圾袋与杂乱碎物",
        "立着一个尺寸紧凑的小型灰绿色果皮箱，箱口垃圾重度满溢外突，箱脚旁地面溢出一小片白色塑料袋与杂物堆",
        "立着一个体积小巧的深灰色塑料垃圾桶，桶顶满溢垃圾冒尖并滑落到脚下，桶旁人行道形成一小片白色溢落垃圾堆",
    ],
    ("double_bin", "crest_light"): [
        "并排立着蓝绿两个体积紧凑、单个宽度与旁边电动车相当的小型塑料分类垃圾桶，两桶顶部均鼓出高出桶口的白色满溢垃圾堆，桶脚零星散落几个小白色纸团",
        "并排立着绿灰两个与路人肩宽相当的小型塑料垃圾桶，两桶敞开的桶口上方均明显堆出白色满溢垃圾小鼓包，桶前地砖零星掉着少量白色碎屑",
        "并排立着蓝灰两个尺寸小巧的环卫垃圾桶，其中一桶顶部白色垃圾高高冒尖、邻桶也已堆满溢出桶口，桶脚零星散落两三个小白色垃圾团",
        "并排立着红绿两个体积紧凑的小型分类垃圾桶，两桶顶部均鼓出一小团杂乱的白色满溢垃圾堆，桶周零星散落少量白色碎屑",
    ],
    ("double_bin", "heavy_bags"): [
        "并排立着蓝绿两个单个宽度与电动车相近的小型塑料分类垃圾桶，两桶均满溢、桶顶堆出高出桶口的白色塑料袋，两桶前方紧贴放着三四小袋白色垃圾袋",
        "并排立着绿灰两个尺寸紧凑的小型塑料垃圾桶，两桶顶部堆满高出桶沿的白色满溢垃圾，桶旁紧靠桶身堆着三四小袋白色与浅黄色垃圾袋",
        "并排立着两个与路人肩宽相当的蓝绿双色小型垃圾桶，桶口上方均鼓出白色满溢垃圾堆，桶前地面紧贴放着两三小袋白色垃圾袋与小纸堆",
        "并排立着两个尺寸小巧的深绿色环卫垃圾桶，两桶垃圾爆满高出桶沿形成白色小鼓包，桶脚人行道紧靠桶身散放着数个小白色垃圾袋",
    ],
    ("double_bin", "severe_spill"): [
        "并排立着蓝绿两个体积小巧、单桶宽度与电动车相当的小型分类垃圾桶，两桶垃圾重度满溢并从桶口坍塌溢出，桶前人行道溢散成一小片白色垃圾袋与杂物堆",
        "并排立着绿灰两个尺寸紧凑的小型塑料垃圾桶，垃圾爆满高出桶口并滑落地面，在两桶脚下人行道形成一小片白色溢落垃圾堆",
        "并排立着蓝灰两个与路人肩宽相近的小型环卫垃圾桶，两桶均呈重度满溢外溢状态，桶顶垃圾冒尖，桶脚周边铺散着四五个小白色与深色垃圾袋",
        "并排立着红绿两个尺寸小巧的分类垃圾桶，桶内垃圾严重溢出桶口并向脚下坍塌，桶前地砖成片散落着小白色塑料袋与杂物",
    ],
    ("multi_bin", "crest_light"): [
        "一字排开三个体积小巧、单桶宽度与旁边电动车相当的蓝绿灰小型塑料分类垃圾桶，其中两桶顶部鼓出高出桶口的白色满溢垃圾，桶脚零星散落几个小白色纸团",
        "沿路缘排开四个尺寸紧凑的彩色小型塑料分类垃圾桶，多只桶顶部堆出高出桶沿的白色满溢垃圾小鼓包，桶前地砖零星掉着少量白色碎屑",
        "简易小顶棚下并排摆着三个与路人肩宽相近的小型塑料分类垃圾桶，多只桶口堆满高出沿口的白色满溢垃圾，点位边缘零星散落少量白色碎物",
        "一字排开三个体积紧凑的深绿与蓝色小型环卫垃圾桶，每只桶顶均鼓出高出桶沿的白色满溢垃圾堆，桶脚零星散落少量白色杂物",
    ],
    ("multi_bin", "heavy_bags"): [
        "一字排开三个单桶宽度与电动车相近的绿蓝灰小型塑料分类垃圾桶，多只桶爆满、顶部堆出高出桶口的白色垃圾，桶前紧贴放着四五小袋白色与深色垃圾袋",
        "沿路边排列四个尺寸小巧的彩色小型塑料分类垃圾桶，其中三只桶垃圾满溢高出桶沿，桶脚外侧紧靠桶身散放着四五小袋白色与浅黄色垃圾袋",
        "简易分类点旁并排三四个体积紧凑的小型塑料垃圾桶，多只桶顶白色满溢垃圾冒尖，桶前人行道边缘紧靠堆着四五小袋白色垃圾袋",
        "并排立着三个与路人肩宽相当的深绿与深灰小型垃圾桶，三桶均满溢、桶顶堆起高出桶口的白色垃圾，桶旁紧贴散放着三四小袋白色垃圾袋",
    ],
    ("multi_bin", "severe_spill"): [
        "一字排开三个体积紧凑、单桶宽度与电动车相当的蓝绿灰小型分类垃圾桶，多只桶重度满溢并从桶口溢出滑落，桶前地面外溢散落成一小片白色垃圾袋杂乱堆",
        "沿路缘排开四个尺寸小巧的彩色小型分类垃圾桶，整排桶均呈严重满溢外溢状态，桶顶垃圾高出桶口并向外坍塌，桶脚铺散着五六个小白色垃圾袋与杂物",
        "简易垃圾收集点内并排三个体积紧凑的小型塑料垃圾桶，桶内垃圾重度满溢并溢出到前方人行道上，形成一小片白色垃圾袋与浅色杂物外溢区",
        "一字排开三个与路人肩宽相近的绿灰小型环卫垃圾桶，垃圾严重满溢冒出桶口并沿桶壁坍塌外溢，桶周地面散落成片小白色垃圾袋与碎杂物",
    ],
}

# 统一的整景真实物理比例句（简短克制，不再大段单独强调垃圾桶）
SCENE_PROPORTION = (
    "整幅画面中建筑、小汽车、电动自行车、行人与路边小型垃圾桶严格保持真实物理比例，"
    "单个垃圾桶远小于同画面小汽车、仅占整幅画面极小一角"
)


# ---------------------------------------------------------------- 确定性配额与平滑交错

def _hash01(text):
    return int(sha256(text.encode("utf-8")).hexdigest()[:12], 16) / 16 ** 12


def _weighted_interleaved_slots(axis, weighted_items, count):
    """按权重铺满 count 个槽位，并通过大类赤字平滑交错，保证任意前缀（含前 15 条试跑）覆盖全大类。"""
    weights = [w for *_, w in weighted_items]
    total_w = sum(weights)
    raw = [count * w / total_w for w in weights]
    quotas = [int(v) for v in raw]
    left = count - sum(quotas)
    order = sorted(range(len(weighted_items)), key=lambda i: (-(raw[i] - quotas[i]), i))
    for i in order[:left]:
        quotas[i] += 1

    by_group = {}
    for item, q in zip(weighted_items, quotas):
        g = item[0]
        by_group.setdefault(g, []).extend([item] * q)
    for g, seq in by_group.items():
        perm = sorted(range(len(seq)), key=lambda i: _hash01(f"trash_v3|{axis}|in|{g}|{i}"))
        by_group[g] = [seq[i] for i in perm]

    groups = list(by_group)
    targets = {g: len(by_group[g]) / count for g in groups}
    used = {g: 0 for g in groups}
    cursors = {g: 0 for g in groups}
    out = []
    for step in range(1, count + 1):
        best_g = None
        best_score = None
        for g in groups:
            if cursors[g] >= len(by_group[g]):
                continue
            score = (
                targets[g] * step - used[g],
                _hash01(f"trash_v3|{axis}|pick|{step}|{g}"),
            )
            if best_score is None or score > best_score:
                best_score = score
                best_g = g
        out.append(by_group[best_g][cursors[best_g]])
        cursors[best_g] += 1
        used[best_g] += 1
    return out


def _uniform_slots(axis, values, count):
    """均权铺槽 + 位置哈希独立打乱（同一取值出现次数相差不超过 1）。"""
    quota, extra = divmod(count, len(values))
    seq = [v for v in values for _ in range(quota)] + list(values[:extra])
    perm = sorted(range(count), key=lambda i: _hash01(f"trash_v3|{axis}|{i}"))
    return [seq[i] for i in perm]


def _interleave_buckets(buckets):
    """三维联合赤字平滑交错：保证任意前 K 条（含 --small 前 15 条）覆盖全部场景×桶型×满溢等级。"""
    total = sum(len(q) for q in buckets.values())
    scene_target = {
        s: sum(len(q) for (sk, _, _), q in buckets.items() if sk == s) / total
        for s in SCENE_GROUPS
    }
    bin_target = {
        b: sum(len(q) for (_, bk, _), q in buckets.items() if bk == b) / total
        for b in BIN_GROUPS
    }
    ov_target = {
        o: sum(len(q) for (_, _, ok), q in buckets.items() if ok == o) / total
        for o in OVERFLOW_LEVELS
    }
    triple_target = {k: len(q) / total for k, q in buckets.items()}

    scene_used = {s: 0 for s in SCENE_GROUPS}
    bin_used = {b: 0 for b in BIN_GROUPS}
    ov_used = {o: 0 for o in OVERFLOW_LEVELS}
    triple_used = {k: 0 for k in buckets}
    cursors = {k: 0 for k in buckets}

    ordered = []
    for step in range(1, total + 1):
        best_key = None
        best_score = None
        for key, items in buckets.items():
            if cursors[key] >= len(items):
                continue
            s, b, o = key
            score = (
                (scene_target[s] * step - scene_used[s]) * 2.0
                + (bin_target[b] * step - bin_used[b]) * 2.0
                + (ov_target[o] * step - ov_used[o]) * 2.0
                + (triple_target[key] * step - triple_used[key]),
                _hash01(f"trash_v3_pick|{step}|{s}|{b}|{o}"),
            )
            if best_score is None or score > best_score:
                best_score = score
                best_key = key
        s, b, o = best_key
        ordered.append(buckets[best_key][cursors[best_key]])
        cursors[best_key] += 1
        scene_used[s] += 1
        bin_used[b] += 1
        ov_used[o] += 1
        triple_used[best_key] += 1
    return ordered


def _assemble_prompt(view_text, alt, skeleton, pos, bin_overflow, surround, light_text):
    body = skeleton.format(pos=pos, bin_overflow=bin_overflow, surround=surround)
    return (
        f"{view_text}，{alt}。"
        f"{body}。"
        f"{SCENE_PROPORTION}。"
        f"{light_text}。"
        f"{PHOTO_TAIL}。"
    )


def _build_all_items():
    total = COUNTS["trash_overflow"]
    global_views = _weighted_interleaved_slots("view", VIEWS, total)
    global_alts = _uniform_slots("alt", ALTITUDES, total)
    global_pos = _uniform_slots("pos", POSITIONS, total)
    global_lights = _weighted_interleaved_slots("light", LIGHTS, total)

    raw_buckets = {}
    for s in SCENE_GROUPS:
        s_total = sum(sum(ov_map.values()) for ov_map in QUOTA_MATRIX[s].values())
        s_skels = _uniform_slots(f"{s}_skel", SKELETONS[s], s_total)
        s_surrs = _uniform_slots(f"{s}_surr", SURROUNDS[s], s_total)
        cursor = 0
        for b in BIN_GROUPS:
            for o in OVERFLOW_LEVELS:
                q = QUOTA_MATRIX[s][b][o]
                bo_descs = _uniform_slots(f"{s}_{b}_{o}_bo", BIN_OVERFLOWS[(b, o)], q)
                bucket = []
                for i in range(q):
                    bucket.append({
                        "scene_group": s,
                        "bin_group": b,
                        "overflow_level": o,
                        "skeleton": s_skels[cursor],
                        "surround": s_surrs[cursor],
                        "bin_overflow": bo_descs[i],
                    })
                    cursor += 1
                raw_buckets[(s, b, o)] = bucket

    interleaved = _interleave_buckets(raw_buckets)
    items = []
    seen = set()
    for idx, entry in enumerate(interleaved):
        view_type, view_text, _ = global_views[idx]
        alt = global_alts[idx]
        pos = global_pos[idx]
        light_type, light_text, _ = global_lights[idx]

        prompt = _assemble_prompt(
            view_text, alt, entry["skeleton"], pos,
            entry["bin_overflow"], entry["surround"], light_text,
        )
        if prompt in seen:
            s = entry["scene_group"]
            found = False
            for alt_try in ALTITUDES:
                for pos_try in POSITIONS:
                    for surr_try in SURROUNDS[s]:
                        cand = _assemble_prompt(
                            view_text, alt_try, entry["skeleton"], pos_try,
                            entry["bin_overflow"], surr_try, light_text,
                        )
                        if cand not in seen:
                            alt, pos, prompt = alt_try, pos_try, cand
                            found = True
                            break
                    if found:
                        break
                if found:
                    break
        seen.add(prompt)
        items.append({
            "task": "trash_overflow",
            "scene_group": entry["scene_group"],
            "bin_group": entry["bin_group"],
            "overflow_level": entry["overflow_level"],
            "view_type": view_type,
            "alt": alt,
            "pos": pos,
            "light_type": light_type,
            "prompt": prompt,
        })
    return items


ALL_ITEMS = _build_all_items()


def build_items(task="trash_overflow", count=None):
    """返回指定数量的结构化提示词条目（含维度标签，供 --dry-run 统计与出图使用）。"""
    if task not in COUNTS:
        raise KeyError(task)
    limit = COUNTS[task] if count is None else count
    if limit <= 0:
        raise ValueError("count 必须大于 0")
    if limit > len(ALL_ITEMS):
        raise ValueError(f"{task} 仅有 {len(ALL_ITEMS)} 条独立提示词，无法生成 {limit} 张")
    return [dict(item) for item in ALL_ITEMS[:limit]]


def build_prompts(task="trash_overflow", count=None):
    """返回指定数量的纯提示词字符串列表。"""
    return [item["prompt"] for item in build_items(task, count)]


PROMPTS = {task: build_prompts(task) for task in TASKS}

# ---------------------------------------------------------------- 导入自检断言
_FORBIDDEN_WORDS = (
    # CFG=1 禁用负向与天空词
    "排除：", "不要", "禁止出现", "不可出现", "空桶", "盖子关闭",
    "天空", "地平线", "螺旋桨", "云台", "飞手",
    # 诱发鱼眼变形、低空立面或模型强行放大垃圾桶的词
    "广角", "中低空", "建筑立面", "商铺门头", "快递柜", "240升",
    "餐盒", "饮料瓶", "泡沫箱", "清晰可辨", "细节清晰",
)
_expected_total = COUNTS["trash_overflow"]
if len(ALL_ITEMS) != _expected_total or len({x["prompt"] for x in ALL_ITEMS}) != _expected_total:
    raise ValueError(f"trash_overflow: 提示词数量或唯一性不满足 {_expected_total}")

_expected_bins = {"single_bin": 490, "double_bin": 560, "multi_bin": 350}
for _bk, _bv in _expected_bins.items():
    _actual = sum(1 for x in ALL_ITEMS if x["bin_group"] == _bk)
    if _actual != _bv:
        raise ValueError(f"桶型 {_bk} 配额异常：预期 {_bv}，实际 {_actual}")

_expected_ovs = {"crest_light": 490, "heavy_bags": 560, "severe_spill": 350}
for _ok, _ov in _expected_ovs.items():
    _actual = sum(1 for x in ALL_ITEMS if x["overflow_level"] == _ok)
    if _actual != _ov:
        raise ValueError(f"满溢等级 {_ok} 配额异常：预期 {_ov}，实际 {_actual}")

_expected_views = {"steep_oblique": 980, "near_vertical": 420}
for _vk, _vv in _expected_views.items():
    _actual = sum(1 for x in ALL_ITEMS if x["view_type"] == _vk)
    if _actual != _vv:
        raise ValueError(f"视角 {_vk} 配额异常：预期 {_vv}，实际 {_actual}")

_small_slice = ALL_ITEMS[:SMALL_COUNT]
if len({x["scene_group"] for x in _small_slice}) != len(SCENE_GROUPS):
    raise ValueError("--small 前 15 条未覆盖全部 5 个场景群")
if len({x["bin_group"] for x in _small_slice}) != len(BIN_GROUPS):
    raise ValueError("--small 前 15 条未覆盖全部 3 类桶型")
if len({x["overflow_level"] for x in _small_slice}) != len(OVERFLOW_LEVELS):
    raise ValueError("--small 前 15 条未覆盖全部 3 级满溢程度")
if len({x["light_type"] for x in _small_slice}) != len(LIGHT_LABELS):
    raise ValueError("--small 前 15 条未覆盖全部 4 类光影")
if len({x["view_type"] for x in _small_slice}) != len(VIEW_LABELS):
    raise ValueError("--small 前 15 条未覆盖全部 2 类视角")

for _idx, _item in enumerate(ALL_ITEMS, 1):
    _p = _item["prompt"]
    if "填满" not in _p and "铺满" not in _p and "全为地面" not in _p:
        raise ValueError(f"第 {_idx} 条缺少满幅地面屋顶视场锁定")
    if "垃圾桶" not in _p and "果皮箱" not in _p:
        raise ValueError(f"第 {_idx} 条缺少垃圾桶主体锚点")
    if not any(k in _p for k in ("满溢", "高出桶口", "高出桶沿", "溢出")):
        raise ValueError(f"第 {_idx} 条缺少满溢状态锚点")
    for _bad in _FORBIDDEN_WORDS:
        if _bad in _p:
            raise ValueError(f"第 {_idx} 条混入禁用词「{_bad}」")
