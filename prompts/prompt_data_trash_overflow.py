# -*- coding: utf-8 -*-
"""垃圾桶满溢检测（1400 张纯正样本）无人机文生图提示词库。

设计依据：《垃圾桶满溢提示词设计.md》，深度对标三张真实城市无人机巡检参考图，
面向 Qwen-Image-2.1 原版（base，40 步动态调度，默认不开 CFG / 不传 negative_prompt）优化：
  1. 全文采用纯正向空间与材质描述，绝不写长否定/排除清单（避免 CFG=1 反向激活）。
  2. 机位锚定城市巡检中低空大倾角至近垂直俯拍（离地 30~55 米，大倾角 65°~75° 占 65%、
     近垂直 78°~85° 占 35%），镜头只拍摄地面街道、人行道与周边建筑屋顶树冠，
     画面中没有天空与地平线；垃圾桶落在画面边缘/偏心位置，杜绝近景居中大特写。
  3. 五大城市场景群精确配额（1400 张）：
     - S1 城镇/老城区沿街商住主干道（28%，392 张，核心对齐参考图 1、图 3）
     - S2 滨河/广场/十字路口步行道（22%，308 张，核心对齐参考图 2、图 1 右侧）
     - S3 商业街/餐饮农贸周边人行道（20%，280 张）
     - S4 老旧小区/居民区通道与楼下点位（18%，252 张）
     - S5 公园/学校/公交站/社区广场边缘（12%，168 张）
  4. 桶型 × 满溢程度正交配额：
     - 桶型：单桶满溢 35%（490 张）+ 双桶并排满溢 40%（560 张）+ 三至四桶分类点 25%（350 张）
     - 满溢：桶口冒尖零星散落 35%（490 张）+ 严重爆满成袋倚靠 40%（560 张）+ 重度外溢成片 25%（350 张）
  5. 光影精确配额：阴天/多云柔和漫射光 40%（560 张）+ 晴天斜射光带建筑/树冠强阴影 35%（490 张）+
     晴天正午明亮强光 15%（210 张）+ 傍晚偏暖低光/雨后微湿 10%（140 张）。
  6. 分层配额铺槽 + sha256 独立打乱 + 多维联合赤字平滑交错排布，保证 1400 条提示词
     100% 唯一、跨机器确定性一致，且前 15 条（--small 试跑）自动完整覆盖全部 5 场景、
     3 桶型、3 满溢等级、4 光影类与 2 视角类。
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

# ---------------------------------------------------------------- 画质尾巴
# 极简纪实监控航拍画质尾，避免长否定列表在 CFG=1 下产生反效果。
PHOTO_TAIL = (
    "真实城市无人机巡检航拍照片，纪实摄影质感、自然写实、非CG渲染，"
    "低饱和真实监控航拍色调，街道与满溢垃圾桶细节清晰，画面干净无水印"
)

# ---------------------------------------------------------------- 视角与高度（30~55m，65°~85°）
# 3 档大倾角斜俯拍（65%）+ 2 档近垂直俯拍（35%）。
VIEWS = [
    ("steep_oblique", "无人机中低空大倾角斜俯拍，俯角约68度，街道纵向贯穿画面，兼顾路面标线、人行道与建筑屋顶立面", 22),
    ("steep_oblique", "无人机中低空大倾角斜俯拍，俯角约72度，道路走向、人行道边缘与街景纵深层次清晰", 22),
    ("steep_oblique", "无人机中低空斜俯拍，俯角约65度，建筑立面局部、行道树冠与地面人行道空间关系清楚", 21),
    ("near_vertical", "无人机中低空近垂直俯拍，俯角约80度，路口斑马线、人行道铺装与路侧布局规整清晰", 18),
    ("near_vertical", "无人机中低空接近垂直俯拍，俯角约85度，镜头垂直向下俯瞰整片街道与人行道", 17),
]

VIEW_LABELS = {
    "steep_oblique": "大倾角斜俯拍(65°~75°)",
    "near_vertical": "近垂直俯拍(78°~85°)",
}

ALTITUDES = [
    "离地约30米",
    "离地约35米",
    "离地约40米",
    "离地约45米",
    "离地约50米",
    "离地约55米",
]

# ---------------------------------------------------------------- 目标落位（8 档非正中边缘/偏心位置）
POSITIONS = [
    "画面左侧人行道边缘",
    "画面右侧人行道边缘",
    "画面中下部偏左的人行道边沿",
    "画面中下部偏右的人行道边沿",
    "画面中上部偏左的步行道旁",
    "画面中上部偏右的步行道旁",
    "画面中部偏左的路缘树池旁",
    "画面中部偏右的路口步行道边",
]

# ---------------------------------------------------------------- 光影天气（40% 阴天多云 / 35% 晴天强斜影 / 15% 晴天正午 / 10% 傍晚雨后）
LIGHTS = [
    (
        "overcast",
        "阴天均匀柔和漫射光，光照平缓无硬影，车辆底盘、树冠下方与垃圾桶底部呈现自然接触暗影，整体呈真实城管巡检的冷灰低饱和色调",
        20,
    ),
    (
        "overcast",
        "多云天气柔和自然昼光，云层漫反射均匀照亮沥青路面、浅灰地砖与周边建筑屋顶，反差克制写实，路面略显自然使用磨损感",
        20,
    ),
    (
        "sunny_shadow",
        "晴朗白天斜射阳光，沿街建筑在沥青马路与人行道一侧投下大片清晰的深色斜向阴影，垃圾桶位于柔和阴影区内但白色满溢垃圾堆依然对比清楚，向阳一侧路面受直射光照亮",
        18,
    ),
    (
        "sunny_shadow",
        "晴天上午明亮斜射日光，路灯杆、电线杆、行道树冠与过路行人在浅灰沥青路面和人行道上投下清晰拉长的斜影，受光地砖轻微泛亮，影向统一自然",
        17,
    ),
    (
        "sunny_bright",
        "晴天正午明亮自然强光，太阳高度角较高、物体阴影短而清晰，浅灰色人行道砖与白色满溢塑料垃圾袋在阳光下自然偏亮，色彩写实通透",
        8,
    ),
    (
        "sunny_bright",
        "晴朗午后清亮自然阳光，路面标线与树影层次分明，建筑墙面与地面受光面明亮自然，细节清晰锐利",
        7,
    ),
    (
        "evening_damp",
        "晴转多云傍晚偏暖低角度斜射光，拉长的柔和暖色调阴影斜跨街道与人行道，建筑檐口与垃圾堆边缘带微暖受光质感",
        5,
    ),
    (
        "evening_damp",
        "雨后初晴多云自然光，深灰色沥青马路与人行道砖局部微湿并残留零星暗色水渍，路面标线与潮湿塑料袋带有微弱环境反光",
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

# ---------------------------------------------------------------- 五大场景大骨架（先大景，后角落小目标）
SKELETONS = {
    "S1": [
        (
            "中国城镇沿街商住主干道，双车道灰黑色沥青马路中央划有白色虚线与圆形铸铁井盖，"
            "一侧路缘划着黄色网格禁停带和黄色非机动车停放框，密密麻麻停满一长排电动自行车；"
            "{pos}，{bin_overflow}；{surround}"
        ),
        (
            "中国中小城市老城区主干道街景，双向两车道略带轮胎磨损的灰黑沥青路面漆有双斑马线、"
            "人行横道白色菱形预告标线与导向箭头，宽阔的浅灰地砖人行道上划有两排黄色电动车泊位并停满各式电瓶车；"
            "{pos}，{bin_overflow}；{surround}"
        ),
        (
            "中国县城繁华生活街道，灰色沥青马路两侧紧贴浅灰透水砖人行道、圆石阻车墩与修剪规整的小行道树，"
            "路缘施划着略带磨损的白色与黄色停车标线；{pos}，{bin_overflow}；{surround}"
        ),
    ],
    "S2": [
        (
            "中国南方城镇滨河十字路口与沿街步行道，交叉沥青马路路面略有车轮磨损，漆有清晰白色斑马线与左转直行箭头，"
            "路口一侧紧邻浑浊黄褐色河道、跨河水泥小桥及红绿双色塑胶滨河绿道；"
            "{pos}，{bin_overflow}；{surround}"
        ),
        (
            "中国城镇街道与开阔石材小广场交界处，沥青道路一侧衔接浅灰花岗岩铺装广场、中式红柱凉亭一角与红瓦飞檐屋顶，"
            "广场与人行道过渡处立着一排灰色圆石墩；{pos}，{bin_overflow}；{surround}"
        ),
        (
            "中国城市老城区T字路口转角步行道，宽阔的浅灰褐色地砖转角处设有红白矮围栏花坛、紫红色三角梅与方形行道树池，"
            "外侧衔接带斑马线和悬臂信号灯的沥青交叉路口；{pos}，{bin_overflow}；{surround}"
        ),
    ],
    "S3": [
        (
            "中国城镇沿街餐饮商铺与生活商业街外侧，宽阔的浅灰人行道地砖略带日常油渍与行人踩踏磨损痕迹，"
            "沿街多层商铺挂着日常中文招牌并支起蓝色或暗红色遮雨棚，门前停着多辆外卖电动车；"
            "{pos}，{bin_overflow}；{surround}"
        ),
        (
            "中国老城区农贸市场外围街道与宽人行道，灰色水泥地砖步道紧贴菜市场入口、水果店与沿街杂货铺，"
            "路边停放着电动三轮车与成排电瓶车，人行道边沿人流往来频繁；"
            "{pos}，{bin_overflow}；{surround}"
        ),
        (
            "中国中小城市商住街区临街步道，一侧为连续底商门面与台阶铺装，另一侧紧邻带黄色非机动车停放框的城市双车道沥青路，"
            "行道树与路灯沿路缘整齐排列；{pos}，{bin_overflow}；{surround}"
        ),
    ],
    "S4": [
        (
            "中国老旧居民小区内部水泥与沥青主通道，通道两侧紧邻多层白墙和米黄色住宅楼，楼顶可见灰白斑驳平屋顶、"
            "太阳能热水器与空调外机，楼下单元门前合法划线的路侧车位停着几辆家用轿车；"
            "{pos}，{bin_overflow}；{surround}"
        ),
        (
            "中国成熟社区居民区出入口与沿墙步道，深灰色旧沥青支路连接外部街巷，通道旁立着小区门卫小岗亭、铁艺围墙与电动道闸，"
            "墙根下停着一排居民电动车和自行车；{pos}，{bin_overflow}；{surround}"
        ),
        (
            "中国城镇混合居民区楼间支路，灰黑色窄沥青路沿多层居民楼与红砖院墙延伸，路面可见井盖与黑黄橡胶减速带，"
            "两侧大片深绿色乔木树冠探出遮挡部分路面边角；{pos}，{bin_overflow}；{surround}"
        ),
    ],
    "S5": [
        (
            "中国城市公交站台旁人行道与主干道交界处，浅灰色铺砖人行道紧贴灰蓝色公交候车亭与绿化灌木带，"
            "外侧沥青机动车道划有白色公交专用虚线与导向箭头；{pos}，{bin_overflow}；{surround}"
        ),
        (
            "中国城镇社区公园入口与外围步行绿道，宽敞的灰红拼色透水砖步道旁设有修剪整齐的绿篱、香樟行道树与木质休憩长椅，"
            "外侧紧邻城市支路与非机动车道；{pos}，{bin_overflow}；{surround}"
        ),
        (
            "中国中小城市学校外围人行道与社区小广场边缘，开阔浅灰石材铺装广场紧邻校园围墙、圆石阻车墩与非机动车停放区，"
            "临街道路有正常行驶的小轿车与电动车；{pos}，{bin_overflow}；{surround}"
        ),
    ],
}

# ---------------------------------------------------------------- 周边真实中国城市肌理（每类 4 条）
SURROUNDS = {
    "S1": [
        "两侧可见沿街多层商住楼、空调外机与浅色防雨棚，路对面露出小广场一角和斑驳混凝土平屋顶，空中斜跨数根黑色架空电线，马路上有白色小货车和骑电动车路人正常行驶",
        "人行道一侧有红墙院落、圆石阻车墩与挂着红旗装饰牌的多球中式路灯杆，马路上有白绿顶出租车和红色电动三轮车正常经过，对侧露出黑瓦房顶与蓝色彩钢瓦屋顶，路边有撑伞行人走过",
        "沿街商铺招牌色彩自然克制，树池内行道树冠枝叶茂密，非机动车泊位里部分电动车撑着遮阳伞，邻近水泥电线杆拉着黑色线缆，人行道上有零星居民独自步行",
        "道路两侧多层建筑屋顶檐口局部入画，露台上摆着零星盆栽绿植，路面井盖与略微褪色的白线清晰真实，主路上有家用轿车、外卖电瓶车正常通行",
    ],
    "S2": [
        "路口立有缠绕黑色线缆的白色电线杆、挂红旗装饰牌的多球中式华灯路灯与信号灯杆，斑马线上有数名过马路的行人与骑电动车市民",
        "沿街商铺灰瓦檐口下挂着几盏小红灯笼，门前停着零星共享单车与电瓶车，邻近沥青路面上有深色轮胎行车印迹，一辆小轿车与三轮货车正沿路驶过",
        "周边多层沿街商住楼与局部坡屋顶自然入画，路边行道树与花坛绿植葱郁，人行道上有散步的居民，马路上有几辆小轿车和电动车有序通行",
        "交叉路面白色箭头与斑马线略带日常磨损，道路旁停放着零星电动车，可见水泥电线杆、石墩与周边建筑屋顶阳台，城市巡检画面饱满写实",
    ],
    "S3": [
        "商铺门前人行道上有零星提着购物袋的行人走过，几辆挂着保温箱的外卖电动车停在黄色非机动车框内，路侧沥青马路车流平稳，空中斜跨几根黑色电线",
        "周边老式商住楼屋顶杂乱排布着空调外机与不锈钢水箱，地面地砖砖缝略显灰尘磨损，路边停着装货三轮车与零星自行车，生活气息浓厚真实",
        "街道两侧行道树冠郁郁葱葱，商铺台阶旁立着蓝色快递柜与灰色圆石墩，相邻道路有出租车、白色SUV与骑车路人正常经过，街景元素丰富写实",
        "沿街小店、水果店和药店门头自然排布且远距字迹略显日常柔和，人行道砖面带有自然旧化色差，路侧电线杆与树池构成真实热闹的城镇商业街风貌",
    ],
    "S4": [
        "画面边角探出多层居民楼灰白平屋顶、防盗网阳台与成片深绿色梧桐树冠，小区绿化带内灌木整齐，不远处白色划线车位内整齐停着几辆家用轿车，有居民步行经过",
        "院墙边可见红色室外消火栓箱、宣传公告栏与停着蓝色遮雨棚的电动车棚，地面水泥路略带局部修补色差和井盖，整体呈现真实中国老旧小区巡检风貌",
        "楼间通道旁种着几棵高大香樟树与低矮灌木，路侧停着零星共享单车和老人代步三轮车，邻近居民楼外墙略显岁月斑驳，生活细节自然真实",
        "社区路侧可见分类宣传栏、白色减速标线与几根架空黑电线，院外连接带斑马线的城市支路，周边多层与小高层住宅屋顶层次自然",
    ],
    "S5": [
        "路侧绿化灌木带修剪平整，人行道上有两三名步行或驻足的市民，外侧主干道上有浅蓝色公交车与白色小轿车正常经过，道路标线清晰自然",
        "步道旁大片香樟与法桐树冠绿荫浓郁，石材与透水砖铺装交错自然，旁边划定区域停放着一排共享单车与电动车，有散步的行人经过",
        "外围可见彩色非机动车道铺装、圆石阻车墩与成排树池，附近沥青马路上有正常行驶的小轿车与骑行者，空间开阔写实",
        "铺装石砖带有自然使用色差与落叶，路旁立着路灯杆与指引牌，远处多层住宅楼屋顶与沿街建筑自然围合，日常城市巡检质感突出",
    ],
}

# ---------------------------------------------------------------- 桶型 × 满溢程度描述（9 组正样本池）
# 严格保证每条均明确含「垃圾桶/果皮箱」+「满溢/高出桶口/溢出」核心正向视觉特征。
BIN_OVERFLOWS = {
    ("single_bin", "crest_light"): [
        "立着一个240升深绿色敞口塑料垃圾桶，桶内垃圾明显满溢、塞满白色与浅黄色塑料袋和纸团并高高堆出桶口形成鼓包，桶脚灰色地砖上零星散落着几个白色纸团和小垃圾袋",
        "摆着一个略带使用灰尘的墨绿色翻盖塑料垃圾桶，桶盖向后大敞，桶内白色塑料袋、快餐盒与废纸高出桶口呈尖堆状满溢，桶底旁地面散落着一两个塑料瓶与纸屑",
        "放置着一个蓝绿色环卫塑料垃圾桶，桶内塞满膨胀的白色、浅褐色塑料袋与日常垃圾，明显高出桶口呈满溢状态，桶周人行道上零星掉着几团白色纸巾和塑料袋",
        "立着一个双口灰绿色金属果皮箱，两侧投口均已被白色塑料袋、饮料杯与纸盒塞到满溢冒出箱口，箱脚地面零星散落着几件白色杂物",
    ],
    ("single_bin", "heavy_bags"): [
        "立着一个绿色翻盖240升塑料垃圾桶，桶盖完全敞开，桶内垃圾严重满溢、白色与杂色塑料袋高高堆起明显高出桶口，桶身前方及侧面地面紧贴散放着两三袋鼓囊囊的白色和浅粉色系口垃圾袋",
        "放着一个深绿色大型塑料垃圾桶，桶内塞满鼓胀的白色、浅褐色及橙色塑料垃圾袋并高高冒出桶口，桶底四周人行道上紧密散落着四五个系口饱满的白色和浅黄色垃圾袋与纸屑",
        "摆着一个深灰色环卫塑料垃圾桶，桶内生活垃圾严重爆满高出沿口形成大鼓包，桶旁紧挨着堆放了三四袋鼓鼓囊囊的白色和黑色塑料垃圾袋以及一个压扁纸箱",
        "立着一个略旧的蓝色240升塑料垃圾桶，桶口堆满高出沿口的白色塑料袋与外卖盒呈严重满溢状态，桶脚地面紧靠桶身堆着四袋满满的白色和浅灰色垃圾袋",
    ],
    ("single_bin", "severe_spill"): [
        "立着一个深绿色塑料垃圾桶，桶内垃圾重度满溢并从桶口向外坍塌滑落，桶口高堆着白色与深色塑料袋、快递纸盒，桶周人行道地面溢出散落成一小片杂乱垃圾堆，夹杂塑料袋、外卖盒与饮料瓶",
        "摆着一个敞口墨绿色240升环卫垃圾桶，垃圾严重爆满高出桶口并沿桶壁外溢到地面，桶脚周围铺散着五六个破口垃圾袋、压扁纸板箱与零散白色纸屑，与周边整洁地砖形成鲜明反差",
        "放置着一个灰绿色公共双口果皮箱，箱口垃圾重度满溢外突，箱体两侧和前方地面堆溢出一小片杂乱的白色塑料袋、快餐盒、饮料瓶与废弃纸箱",
        "立着一个深灰色翻盖塑料垃圾桶，桶内生活垃圾高高冒尖并大量溢出滑落到脚下，桶旁人行道地面成片散落着鼓胀的白色垃圾袋、碎纸团和塑料包装杂物",
    ],
    ("double_bin", "crest_light"): [
        "并排摆放着蓝色和绿色两个240升敞口塑料分类垃圾桶，两桶顶部均有明显垃圾堆积高出桶口呈满溢状态，堆满白色、米黄色塑料袋与纸团，桶脚人行道地面零星散落着几个白色纸团和小垃圾袋",
        "并排立着绿色与深灰色两个塑料分类垃圾桶，两个桶盖均被顶开敞着，桶内白色塑料袋、饮料瓶与生活杂物明显高出桶沿形成满溢鼓包，桶前地砖零星掉着少量纸屑",
        "并排摆着蓝色和深灰色两个环卫塑料垃圾桶，其中一个桶垃圾高高冒尖明显高出桶口、相邻另一桶也已堆满溢出沿口，桶脚地面散落着两三个小塑料袋和纸团",
        "并排放置着红色与绿色两个分类塑料垃圾桶，两桶敞开的桶口上方均鼓起一团杂乱的白色和浅灰塑料袋垃圾堆，呈现明显满溢状态，桶周零星散落着少量包装纸屑",
    ],
    ("double_bin", "heavy_bags"): [
        "并排摆放着蓝色和绿色两个塑料分类垃圾桶，两桶均严重满溢、桶内白色与浅色塑料袋高高堆出桶口，两桶前方及两侧地面紧贴堆放着四五个鼓囊囊的白色、黑色和浅粉色系口垃圾袋",
        "并排立着绿色和灰色两个240升翻盖塑料垃圾桶，桶盖向后大敞，桶口堆满高出沿口的生活垃圾与餐盒，桶旁地面靠桶摆放着五六袋装得满满的白色和浅黄色垃圾袋及废纸盒",
        "并排摆着蓝绿双色塑料垃圾桶，桶内塞满鼓胀的塑料垃圾袋高高冒出桶口呈重度满溢状态，桶前和桶侧地面紧贴放着三四袋白色系口垃圾袋与一叠压扁的棕色纸箱",
        "并排立着两个深绿色环卫塑料垃圾桶，两桶垃圾均已爆满高出桶沿形成厚实鼓包，桶脚人行道上紧靠桶身散放着数袋白色、灰色塑料垃圾袋和几个废弃泡沫餐盒",
    ],
    ("double_bin", "severe_spill"): [
        "并排摆放着蓝色和绿色两个240升分类垃圾桶，两桶垃圾重度满溢并从桶口坍塌溢出，桶顶高堆着白色与彩色塑料袋，桶前及两侧人行道溢出散落成一片杂乱的垃圾袋、压扁纸箱、快餐盒与纸屑",
        "并排立着绿色与深灰色两个塑料垃圾桶，垃圾严重爆满高出桶口并顺着桶身滑落地面，在两桶周围人行道上形成一片明显的溢出垃圾小堆，混杂白色塑料袋、饮料瓶与包装碎屑",
        "并排摆着蓝色和灰色两个环卫垃圾桶，两桶均呈重度满溢外溢状态，桶口垃圾高耸冒尖，桶脚周边铺散着六七个鼓胀或散口的白色、黑色垃圾袋及压扁快递纸箱",
        "并排立着红绿双色塑料分类垃圾桶，桶内生活垃圾严重溢出桶口并向四周坍塌，桶前人行道地面成片散落着塑料袋、外卖包装盒、饮料瓶与废弃纸板",
    ],
    ("multi_bin", "crest_light"): [
        "一字并排摆放着蓝、绿、灰三个240升塑料分类垃圾桶，其中两个桶敞口满溢、白色与浅黄色塑料袋和纸团高高堆出桶口，其余桶也已装满冒尖，桶脚地面零星散落着几个白色纸团和小垃圾袋",
        "沿路缘整齐排开绿、蓝、灰、红四个塑料分类垃圾桶，多个桶盖大敞且桶内生活垃圾明显高出桶口呈满溢鼓包，桶前地砖零星掉着少量塑料袋与饮料瓶",
        "简易灰蓝色小顶棚垃圾分类点内并排摆着三个塑料分类垃圾桶，两只桶口均高高堆满白色塑料袋与废纸盒呈明显满溢状态，点位边缘地面散落着零星纸屑和塑料袋",
        "一字排开三个深绿色与蓝色环卫塑料垃圾桶，每只桶内均塞满高出桶沿的白色与浅灰塑料垃圾袋，呈现成排满溢状态，桶脚地面零星散落着少量生活杂物",
    ],
    ("multi_bin", "heavy_bags"): [
        "一字并排摆放着绿、蓝、灰三个240升塑料分类垃圾桶，多只桶严重爆满、白色与杂色塑料袋高高堆出桶口，这排垃圾桶前方及两端地面紧贴堆放着五六个鼓囊囊的白色、黑色系口垃圾袋与纸箱",
        "沿路边排列着四个彩色塑料分类垃圾桶，桶盖全部敞开，其中三只桶垃圾严重满溢高出桶沿，桶脚外侧紧靠桶身整齐或杂乱堆放着六七袋鼓胀的白色与浅黄色垃圾袋",
        "简易垃圾分类亭下并排摆着三四个塑料分类垃圾桶，多只桶口垃圾高高冒尖顶开桶盖，亭前人行道边缘堆着五六袋装满的白色垃圾袋和一摞压扁的棕色快递纸箱",
        "并排立着三个深绿色与深灰色大型塑料垃圾桶，三桶均严重满溢、桶口高高堆起白色塑料袋与餐盒，桶旁地面紧贴散放着四五袋鼓囊囊的白色和浅粉色垃圾袋",
    ],
    ("multi_bin", "severe_spill"): [
        "一字并排摆放着蓝、绿、灰三个240升分类垃圾桶，多只桶垃圾重度满溢并从桶口溢出滑落，桶顶高耸着杂乱塑料袋，桶前与两侧地面外溢散落成一片明显的垃圾堆，包含白色与黑色垃圾袋、压扁纸箱、餐盒与饮料瓶",
        "沿墙边或路缘排开四个彩色塑料分类垃圾桶，整排桶均呈严重爆满外溢状态，垃圾高出桶口并向外坍塌，桶脚四周铺散着七八袋鼓胀垃圾袋、散落快递纸盒与白色塑料杂物",
        "简易蓝灰顶棚垃圾收集点内并排摆着三个大型塑料垃圾桶，桶内垃圾重度满溢并大面积溢出到点位前方人行道上，形成一片混杂白色塑料袋、快餐盒、泡沫箱碎块与纸板的杂乱外溢区",
        "一字排开三个略旧的绿色与灰色环卫塑料垃圾桶，垃圾高高冒出桶口并沿桶壁坍塌外溢，桶周地面散落成片鼓囊垃圾袋、废弃纸箱与零星白色纸屑，满溢迹象十分突出",
    ],
}

SCALES = {
    "single_bin": (
        "画面中单个满溢垃圾桶尺寸较小、符合真实中低空巡检比例，"
        "连同桶口堆出的垃圾与旁侧散落物仅占画面宽度的2.5%至4.5%，但桶口高出沿口的杂乱垃圾堆仍清晰可辨"
    ),
    "double_bin": (
        "画面中这组并排满溢垃圾桶整体较小、符合真实城市航拍比例，"
        "连同桶旁散落垃圾约占画面宽度的3.5%至5.5%，桶口鼓出的垃圾堆叠清晰可辨"
    ),
    "multi_bin": (
        "画面中这排垃圾分类收集点整体尺寸自然写实、符合真实航拍街道比例，"
        "连同溢出散落的垃圾袋约占画面宽度的4.5%至7%，满溢状态在街道环境中清晰可辨"
    ),
}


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

    # 按一级类别分桶并做桶内确定性打乱
    by_group = {}
    for item, q in zip(weighted_items, quotas):
        g = item[0]
        by_group.setdefault(g, []).extend([item] * q)
    for g, seq in by_group.items():
        perm = sorted(range(len(seq)), key=lambda i: _hash01(f"trash|{axis}|in|{g}|{i}"))
        by_group[g] = [seq[i] for i in perm]

    # 大类赤字平滑交错，确保任意前 K 条逼近全局比例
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
                _hash01(f"trash|{axis}|pick|{step}|{g}"),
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
    perm = sorted(range(count), key=lambda i: _hash01(f"trash|{axis}|{i}"))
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
                _hash01(f"trash_pick|{step}|{s}|{b}|{o}"),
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


def _assemble_prompt(view_text, alt, skeleton, pos, bin_overflow, surround, scale, light_text):
    body = skeleton.format(pos=pos, bin_overflow=bin_overflow, surround=surround)
    return (
        f"{view_text}，{alt}，使用标准镜头拍摄，镜头只拍摄地面街道、人行道与周边建筑屋顶和树冠，"
        f"画面中没有天空与地平线。"
        f"{body}。"
        f"{scale}。"
        f"{light_text}。"
        f"{PHOTO_TAIL}。"
    )


def _build_all_items():
    total = COUNTS["trash_overflow"]
    # 全局视角、高度、落位、光影铺槽；视角与光影走大类赤字平滑交错，确保前 15 条试跑全覆盖
    global_views = _weighted_interleaved_slots("view", VIEWS, total)
    global_alts = _uniform_slots("alt", ALTITUDES, total)
    global_pos = _uniform_slots("pos", POSITIONS, total)
    global_lights = _weighted_interleaved_slots("light", LIGHTS, total)

    # 先为每个 (场景群, 桶型, 满溢等级) 桶生成语义正文（骨架 × 满溢描述 × 周边肌理）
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
        scale = SCALES[entry["bin_group"]]

        prompt = _assemble_prompt(
            view_text, alt, entry["skeleton"], pos,
            entry["bin_overflow"], entry["surround"], scale, light_text,
        )
        # 极低概率撞车时顺延替换高度/落位/周边，保证 100% 唯一
        if prompt in seen:
            s = entry["scene_group"]
            found = False
            for alt_try in ALTITUDES:
                for pos_try in POSITIONS:
                    for surr_try in SURROUNDS[s]:
                        cand = _assemble_prompt(
                            view_text, alt_try, entry["skeleton"], pos_try,
                            entry["bin_overflow"], surr_try, scale, light_text,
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
_FORBIDDEN_NEGATIVE = (
    "排除：", "不要", "禁止出现", "不可出现", "空桶", "盖子关闭", "螺旋桨", "云台", "飞手",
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
    if "画面中没有天空与地平线" not in _p:
        raise ValueError(f"第 {_idx} 条缺少视场空间限定")
    if "垃圾桶" not in _p and "果皮箱" not in _p:
        raise ValueError(f"第 {_idx} 条缺少垃圾桶主体锚点")
    if not any(k in _p for k in ("满溢", "高出桶口", "高出沿口", "溢出")):
        raise ValueError(f"第 {_idx} 条缺少满溢状态锚点")
    for _bad in _FORBIDDEN_NEGATIVE:
        if _bad in _p:
            raise ValueError(f"第 {_idx} 条混入 CFG=1 禁用负向词「{_bad}」")
