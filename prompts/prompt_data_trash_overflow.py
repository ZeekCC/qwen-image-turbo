# -*- coding: utf-8 -*-
"""垃圾桶满溢检测（1400 张纯正样本）无人机文生图提示词库 v2（高空强俯视 + 极小目标版）。

设计依据：《垃圾桶满溢提示词设计.md》（v2），结合首轮 15 张 base 试跑实测回改，
面向 Qwen-Image-2.1 原版（base，40 步动态调度，默认不开 CFG / 不传 negative_prompt）深度优化：
  1. **拉高机位 + 强化强俯视（解决首轮视角过低、甚至拍出天空的问题）**：
     - 高度从 v1 的 30~55m 抬高至 **75~110m 高空**（抵消扩散模型在城市街景下的高度压缩偏置，
       实际视觉落点精准对齐参考图的 40~60m 高空鸟瞰尺度）；
     - 俯角收紧至 **78°~90°**（高空正俯视/近垂直 85°~90° 占 60% + 高空极陡俯拍 78°~82° 占 40%）；
     - 删除 v1 中的「画面中没有天空与地平线」（CFG=1 下提及“天空/地平线”会反向画出天空），
       改为纯正向满幅锁定：「整幅画面从顶边到底边全部被地面街道、人行道铺装与建筑屋顶顶面填满」；
     - 彻底剔除建筑立面、门头、灯笼、快递柜、遮雨棚等诱发低空平视的垂直细节词，
       全部替换为纯高空俯视屋顶顶面、圆团树冠顶面与道路平面肌理。
  2. **大幅缩小垃圾桶画面占比 + 强推偏心角落（解决首轮垃圾桶过大、居中特写的问题）**：
     - 精简桶内近景微细节（去掉 240 升、翻盖结构、餐盒、饮料瓶、泡沫箱等会逼迫模型拉近镜头的词），
       只保留高空俯视下真正可见的「极小彩色垃圾桶 + 桶顶鼓出的白色满溢垃圾堆 + 桶脚微小白色散落垃圾袋」；
     - 画面绝大部分权重放在宽阔多车道街道、大片建筑屋顶与如火柴盒般小巧的俯视车流上；
     - 占比收紧为 **单桶 1.5%~2.5%、双桶 2%~3.5%、多桶点位 3%~4.5%**，并绑定相对物理尺度锚点
       （「远小于单条机动车道宽度」「比旁边的小汽车小得多」）。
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

# ---------------------------------------------------------------- 画质尾巴
PHOTO_TAIL = (
    "真实高空无人机城市巡检航拍照片，纪实摄影质感、自然写实、非CG渲染，"
    "低饱和真实监控航拍色调，整片街区与角落微小满溢垃圾桶细节清晰，画面干净无水印"
)

# ---------------------------------------------------------------- 视角与高度（75~110m，78°~90° 强俯视）
# 3 档高空正俯视/近垂直（85°~90°，占 60%）+ 2 档高空大倾角强俯拍（78°~82°，占 40%）。
VIEWS = [
    (
        "near_vertical",
        "无人机高空垂直正俯拍，俯角约90度，镜头正向下垂直俯瞰整片城市街区，道路与车道线近乎平行、不向远处汇聚，整幅画面从顶边到底边全部被地面街道、人行道铺装、行道树冠顶面与建筑屋顶顶面填满",
        20,
    ),
    (
        "near_vertical",
        "无人机高空近垂直鸟瞰俯拍，俯角约88度，纯平面鸟瞰视角，居高临下俯瞰大范围道路横断面与两侧多层建筑平屋顶顶面，画面四周全部被地面与楼顶填满",
        20,
    ),
    (
        "near_vertical",
        "无人机高空强俯视航拍，俯角约85度，高悬于多层建筑群正上方远距离俯瞰整段城市道路、宽阔人行道与建筑屋顶，整幅画幅完全被街道平面与楼顶铺满",
        20,
    ),
    (
        "steep_oblique",
        "无人机高空大倾角强俯拍，俯角约82度，远远高于多层住宅与商住楼屋顶向下陡角俯瞰，纵向延伸的宽阔街道与两侧大片屋顶铺满整个画面",
        20,
    ),
    (
        "steep_oblique",
        "无人机高空大倾角强俯视航拍，俯角约78度，高空广角俯瞰大范围城市主干道、交叉路口与周边连片楼顶及树冠顶面，画面从上到下全为地面街景与屋顶",
        20,
    ),
]

VIEW_LABELS = {
    "near_vertical": "高空正俯视/近垂直(85°~90°)",
    "steep_oblique": "高空大倾角强俯拍(78°~82°)",
}

ALTITUDES = [
    "飞行高度离地约75米",
    "飞行高度离地约80米",
    "飞行高度离地约85米",
    "飞行高度离地约95米",
    "飞行高度离地约100米",
    "飞行高度离地约110米",
]

# ---------------------------------------------------------------- 目标落位（8 档边缘/偏心远端位置，绝不居中）
POSITIONS = [
    "在画面最左侧人行道边缘的远处角落",
    "在画面最右侧人行道边缘的远处角落",
    "在画面左下方靠近画幅边缘的人行道树池旁",
    "在画面右下方靠近画幅边缘的人行道树池旁",
    "在画面左上方较远处的步行道边沿",
    "在画面右上方较远处的步行道边沿",
    "在画面中部最左侧紧挨路缘的人行道边",
    "在画面中部最右侧紧挨路缘的人行道边",
]

# ---------------------------------------------------------------- 光影天气（40% 阴天多云 / 35% 晴天强斜影 / 15% 晴天正午 / 10% 傍晚雨后）
LIGHTS = [
    (
        "overcast",
        "阴天均匀柔和漫射光，光照平缓无硬影，俯视车辆底部、圆团树冠下与垃圾桶底部呈自然接触暗影，整体为真实城管无人机巡检的冷灰低饱和色调",
        20,
    ),
    (
        "overcast",
        "多云天气柔和自然昼光，云层漫反射均匀照亮沥青路面、浅灰地砖与大片建筑屋顶，反差克制写实，路面略显自然车轮磨损感",
        20,
    ),
    (
        "sunny_shadow",
        "晴朗白天斜射阳光，路侧高层建筑在宽阔沥青马路与人行道一侧投下大片清晰的深色斜向建筑阴影，角落里的满溢垃圾桶位于柔和阴影区内但桶顶白色垃圾堆依然对比清楚，另一侧路面与广场受直射光照亮",
        18,
    ),
    (
        "sunny_shadow",
        "晴天上午明亮斜射日光，路灯杆、电线杆、树冠顶面与微小俯视行人在浅灰沥青路面和人行道上投下细长清晰的斜影，受光地砖轻微泛亮，影向统一自然",
        17,
    ),
    (
        "sunny_bright",
        "晴天正午明亮自然强光，太阳高度角较高、屋顶与车辆阴影短而清晰，浅灰色人行道砖与垃圾桶顶白色满溢垃圾堆在阳光下自然偏亮，色彩写实通透",
        8,
    ),
    (
        "sunny_bright",
        "晴朗午后清亮自然阳光，道路标线、建筑屋顶与树影层次分明，地面受光面明亮自然，高空细节清晰锐利",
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

# ---------------------------------------------------------------- 五大场景大骨架（纯高空俯视地图感）
# 画面绝大部分被宽阔街道、建筑屋顶顶面与圆团树冠占据，先锚定俯视小车尺度，再放角落极小满溢桶。
SKELETONS = {
    "S1": [
        (
            "画面绝大部分是宽阔的中国城镇主干道与两侧大片多层建筑屋顶，整条双车道灰黑色沥青马路贯穿画面，"
            "路中划有白色虚线与圆形井盖，一侧路缘划着醒目的黄色网格禁停带和黄色非机动车框，密密麻麻停满一长排俯视电动自行车，"
            "外侧为宽阔浅灰地砖人行道、圆石墩与圆团状行道树冠顶面；"
            "{pos}，可见{bin_overflow}；{surround}"
        ),
        (
            "画面主体是大范围中国中小城市老城区主干道高空俯瞰街景，双向两车道磨损灰黑沥青马路漆有双斑马线、"
            "白色菱形预告标线与导向箭头，两侧紧贴宽阔浅灰地砖人行道、两排黄色电动车泊位以及大片灰白平屋顶与红瓦蓝彩钢屋顶；"
            "{pos}，可见{bin_overflow}；{surround}"
        ),
        (
            "高空大视场鸟瞰中国县城生活主干道，笔直的灰色沥青马路与两侧浅灰透水砖人行道、成排小行道树冠顶面"
            "以及成片多层商住楼平屋顶占据整个画面，路缘施划着略带磨损的白色与黄色停车标线；"
            "{pos}，可见{bin_overflow}；{surround}"
        ),
    ],
    "S2": [
        (
            "高空大视场鸟瞰中国南方城镇滨河十字路口，交叉沥青马路路面略有车轮磨损并漆有白色斑马线与导向箭头，"
            "路口一侧紧邻宽阔的浑浊黄褐色河道、跨河水泥小桥及红绿双色塑胶滨河绿道，另一侧为宽阔浅灰褐色地砖步行道与建筑屋顶；"
            "{pos}，可见{bin_overflow}；{surround}"
        ),
        (
            "高空广角俯瞰中国城镇街道与开阔石材小广场交界处，双车道沥青道路一侧衔接大片浅灰花岗岩铺装广场、"
            "红瓦飞檐古建屋顶一角与多层建筑灰白平屋顶，广场与人行道交界处排着一列灰色圆石墩；"
            "{pos}，可见{bin_overflow}；{surround}"
        ),
        (
            "高空大范围鸟瞰中国老城区T字交叉路口与宽阔转角步行道，浅灰地砖转角处设有红白花坛绿带与方形树池，"
            "外侧衔接带多组白色斑马线和导向箭头的沥青交叉马路，画幅四周露出连片多层屋顶与深绿树冠顶面；"
            "{pos}，可见{bin_overflow}；{surround}"
        ),
    ],
    "S3": [
        (
            "高空大视场鸟瞰中国城镇商业街与沿街商住街区，宽阔的浅灰地砖人行道沿双车道沥青马路延伸，"
            "两侧大片旧混凝土平屋顶与局部蓝灰彩钢瓦屋顶占据画幅边缘，人行道边沿划有黄色非机动车停放框并停满成排俯视电动车；"
            "{pos}，可见{bin_overflow}；{surround}"
        ),
        (
            "高空鸟瞰中国老城区农贸市场外围道路与宽阔人行道，大片灰白色平屋顶建筑紧贴宽敞灰色水泥地砖步道，"
            "外侧为略显磨损的城市沥青街道与斑马线，路边成排停放着俯视电动三轮车与电瓶车；"
            "{pos}，可见{bin_overflow}；{surround}"
        ),
        (
            "高空广角俯瞰中国中小城市临街商业步道与城市次干道，一侧是连续建筑屋顶与宽阔铺装人行道，"
            "另一侧为双向沥青马路、黄色非机动车泊位及排列整齐的圆团状行道树冠顶面；"
            "{pos}，可见{bin_overflow}；{surround}"
        ),
    ],
    "S4": [
        (
            "高空大视场鸟瞰中国老旧居民小区内部道路与楼间空地，多栋多层住宅楼的灰白斑驳平屋顶、"
            "太阳能板与空调外机顶面占据画面两侧，楼下灰黑色水泥沥青主路旁划有合法停车位并停着多辆如火柴盒般小巧的家用轿车；"
            "{pos}，可见{bin_overflow}；{surround}"
        ),
        (
            "高空鸟瞰中国成熟社区居民区出入口与外部街巷，深灰色旧沥青支路衔接外侧带斑马线的城市道路，"
            "四周为连片居民楼屋顶、大片探出的深绿色乔木树冠顶面与沿墙成排停放的微小电动车；"
            "{pos}，可见{bin_overflow}；{surround}"
        ),
        (
            "高空大范围俯瞰中国城镇混合居民区楼间支路，灰黑色窄沥青路沿多层平屋顶住宅楼与红砖围墙延伸，"
            "路面可见井盖与黑黄减速带，两侧茂密的深绿树冠顶面遮挡部分路面边角；"
            "{pos}，可见{bin_overflow}；{surround}"
        ),
    ],
    "S5": [
        (
            "高空大视场鸟瞰中国城市主干道旁宽阔人行道与公交站区，浅灰铺砖人行道紧贴灰蓝色站台顶棚与规整绿化灌木带，"
            "外侧多车道沥青马路划有白色虚线、斑马线与导向箭头，边缘露出成片建筑屋顶；"
            "{pos}，可见{bin_overflow}；{surround}"
        ),
        (
            "高空鸟瞰中国城镇社区公园入口广场与外围步行绿道，宽阔的灰红拼色透水砖步道衔接大片深绿乔木树冠顶面与绿篱，"
            "外侧紧邻城市沥青支路与彩色非机动车道；"
            "{pos}，可见{bin_overflow}；{surround}"
        ),
        (
            "高空广角俯瞰中国中小城市校园围墙外围人行道与社区开阔小广场，大片浅灰石材铺装广场紧邻圆石墩、"
            "非机动车停放区与宽阔城市柏油马路，画幅四周可见建筑平屋顶与行道树冠顶面；"
            "{pos}，可见{bin_overflow}；{surround}"
        ),
    ],
}

# ---------------------------------------------------------------- 周边纯高空俯视城市肌理（每类 4 条，强尺度参照）
SURROUNDS = {
    "S1": [
        "马路上有如火柴盒般小巧的俯视白色小货车、小轿车与骑行电动车正常行驶，人行道上有微小俯视行人独自行走，街道上方斜跨几根细黑色架空电线，两侧建筑平屋顶清晰完整",
        "双向马路上有俯视白绿顶出租车和红色电动三轮车正常经过，两排黄色停车框里停满带遮阳伞的微小电动车，路侧可见俯视路灯杆顶与圆团树冠，对侧露出黑瓦与蓝色彩钢瓦屋顶",
        "道路标线略微褪色自然，圆形井盖清晰可见，人行道边圆石阻车墩排成一列，周边多层建筑斑驳混凝土平屋顶与绿植露台自然入画，马路上车流稀疏有序",
        "宽阔沥青马路与浅灰人行道界限分明，行道树冠呈自然圆团状排列，几辆微小俯视家用轿车与电瓶车沿各自车道通行，街区整体呈现真实高空巡检地图感",
    ],
    "S2": [
        "交叉路口白色斑马线上有数名微小俯视行人与骑电动车市民通过，沥青路面带有深色轮胎行车印迹，路口立有细长电线杆与多球路灯杆顶，一辆小轿车与三轮车正沿路驶过",
        "周边多层建筑灰白平屋顶与局部灰瓦屋顶自然入画，路口花坛绿植与紫红花带色彩克制真实，人行道上有零星微小俯视散步居民，马路上有几辆俯视小轿车有序通行",
        "路面白色箭头与斑马线略带日常磨损，路侧停放着零星微小共享单车与电动车，横跨路口的细黑色架空电线隐约可见，整片路口高空巡检格局开阔写实",
        "宽阔铺装广场与沥青交叉路对比鲜明，行道树冠顶面疏密自然，微小俯视车辆与行人分散在各条车道与步行道上，整体比例真实克制",
    ],
    "S3": [
        "宽阔人行道上有零星微小俯视行人走过，黄色框内整齐停放着成排微小电动车，外侧沥青马路车流平稳，几根细黑色架空电线横跨街道上方",
        "周边大片老式商住楼平屋顶上排布着银色水箱与白色空调外机顶面，人行道地砖略显灰尘旧化色差，路边停着几辆微小装货三轮车，城镇生活气息真实",
        "街道两侧圆团状行道树冠郁郁葱葱，相邻道路上有俯视出租车、白色小轿车与骑车路人正常经过，路侧圆石墩与停车标线清晰自然",
        "大片连片屋顶与宽阔灰色人行道占据画幅主要区域，马路路面略带自然车轮磨损，路侧树池与停放密集的微小电动车群构成真实城镇商业街俯视风貌",
    ],
    "S4": [
        "画面两侧大片多层居民楼灰白平屋顶与深绿色梧桐树冠顶面自然围合，小区绿化带内灌木规整，不远处白色划线车位内停着数辆微小俯视家用轿车，零星居民步行经过",
        "小区院内水泥路面略带局部修补色差与井盖，围墙边停放着一排微小电动车与蓝色顶棚车棚，周边多层住宅屋顶排列整齐，呈现真实老旧小区高空巡检风貌",
        "楼间通道两侧高大香樟树冠顶面层层叠叠，路侧停着零星微小共享单车与三轮车，楼顶杂物与水箱真实自然，整体低饱和写实",
        "社区支路路面可见白色减速标线与细黑色架空电线，院外衔接带斑马线的城市道路，周边多层与小高层平屋顶层次分明",
    ],
    "S5": [
        "路侧绿化灌木带修剪平整，人行道上有两三名微小俯视步行市民，外侧主干道上有俯视浅蓝色公交车与白色小轿车正常经过，道路标线清晰自然",
        "步道旁大片香樟与法桐圆团树冠绿荫浓郁，石材与透水砖铺装交错自然，划定泊位内停放着一排微小共享单车与电动车，零星行人漫步其间",
        "外围可见彩色非机动车道铺装、圆石阻车墩与成排树池，附近宽阔沥青马路上有微小俯视小轿车与骑行者正常通行，高空视野开阔写实",
        "大面积铺装石砖带有自然使用色差，远处连片住宅楼平屋顶与沿街建筑顶面自然围合，日常城市无人机高空巡检质感突出",
    ],
}

# ---------------------------------------------------------------- 桶型 × 满溢程度描述（高空极简俯视视觉词，防模型拉近特写）
# 不写餐盒/饮料瓶/240升/翻盖等近景微词；只保留高空俯视下高对比的「极小桶身 + 顶部鼓出白色满溢堆 + 脚下微小散落白袋」。
BIN_OVERFLOWS = {
    ("single_bin", "crest_light"): [
        "一个极小的深绿色敞口垃圾桶，桶顶鼓出一小团明显高出桶口的白色与浅黄色杂乱满溢垃圾堆，桶脚灰色地砖上零星散落几个微小白色纸团",
        "一个极小的墨绿色塑料垃圾桶，桶内垃圾明显满溢并高出桶沿形成浅白色尖堆，桶底旁地面零星掉着一两处微小白色碎垃圾",
        "一个极小的蓝绿色环卫垃圾桶，桶口上方鼓起一团白色与浅褐色满溢塑料袋堆，桶周人行道上零星散落少量白色小杂物",
        "一个极小的灰绿色双口果皮箱，顶部与投口处塞满向外冒出的白色满溢垃圾团，箱脚地面零星散落几个微小白色杂物",
    ],
    ("single_bin", "heavy_bags"): [
        "一个极小的深绿色敞口垃圾桶，桶口高高堆满白色与浅色塑料袋呈明显满溢状态，桶旁地面紧贴散放着两三个微小鼓囊的白色垃圾袋",
        "一个极小的墨绿色塑料垃圾桶，桶顶鼓出厚实的白色与浅褐色满溢垃圾堆，桶脚四周人行道上紧靠桶身散落着三四个微小白色与浅黄色垃圾袋",
        "一个极小的深灰色环卫垃圾桶，桶内垃圾严重爆满高出桶口形成白色鼓包，桶旁地面紧贴堆着三四个微小白色和深色垃圾袋",
        "一个极小的蓝色塑料垃圾桶，桶口上方堆满明显高出桶沿的白色满溢垃圾堆，桶脚地面靠桶堆放着两三袋微小白色垃圾袋",
    ],
    ("single_bin", "severe_spill"): [
        "一个极小的深绿色垃圾桶，桶内垃圾重度满溢并从桶口坍塌溢出，桶顶高堆白色杂乱垃圾，桶周人行道地面溢散出一小片白色与深色垃圾袋小堆",
        "一个极小的墨绿色环卫垃圾桶，垃圾严重爆满高出桶口并沿桶身外溢到脚下，桶周地砖铺散着四五个微小白色垃圾袋与杂乱碎垃圾",
        "一个极小的灰绿色公共果皮箱，箱口垃圾重度满溢外突，箱体旁地面溢出一小片白色塑料袋与浅色杂物堆",
        "一个极小的深灰色塑料垃圾桶，桶顶垃圾高耸冒尖并大量溢出滑落到脚下，桶旁人行道形成一小片杂乱的白色溢落垃圾堆",
    ],
    ("double_bin", "crest_light"): [
        "并排摆放的两个极小的蓝色和绿色塑料分类垃圾桶，两桶顶部均鼓出高出桶口的白色与米黄色满溢垃圾堆，桶脚地砖零星散落几个微小白色纸团",
        "并排立着的两个极小的绿色和深灰色塑料垃圾桶，两桶敞开的桶口上方均明显堆出白色满溢垃圾鼓包，桶前地面零星掉着少量白色碎屑",
        "并排摆着的两个极小的蓝色和灰色环卫垃圾桶，其中一桶顶部白色垃圾高高冒尖、相邻另一桶也已堆满溢出桶口，桶脚零星散落两三个微小白色垃圾团",
        "并排放置的两个极小的红色和绿色分类垃圾桶，两桶顶部均鼓出一团杂乱的白色与浅灰满溢垃圾堆，桶周零星散落少量白色碎垃圾",
    ],
    ("double_bin", "heavy_bags"): [
        "并排摆放的两个极小的蓝色和绿色塑料分类垃圾桶，两桶均严重满溢、桶顶高高堆出白色塑料袋，两桶前方及两侧地面紧贴散放着三四个微小白色与浅色垃圾袋",
        "并排立着的两个极小的绿色和灰色塑料垃圾桶，两桶顶部堆满高出桶沿的白色满溢垃圾堆，桶旁地面靠桶堆着四五个微小白色和浅黄色垃圾袋",
        "并排摆着的两个极小的蓝绿双色垃圾桶，桶口上方均明显鼓出白色满溢垃圾堆，桶前和桶侧地面紧贴放着三四个微小白色垃圾袋与棕色小纸堆",
        "并排立着的两个极小的深绿色环卫垃圾桶，两桶垃圾均已爆满高出桶沿形成厚实白色鼓包，桶脚人行道上紧靠桶身散放着数个微小白色与灰色垃圾袋",
    ],
    ("double_bin", "severe_spill"): [
        "并排摆放的两个极小的蓝色和绿色分类垃圾桶，两桶垃圾重度满溢并从桶口坍塌溢出，桶顶高堆白色垃圾，桶前及两侧人行道溢散成一小片白色垃圾袋与棕色杂物小堆",
        "并排立着的两个极小的绿色和深灰色垃圾桶，垃圾严重爆满高出桶口并滑落地面，在两桶周围人行道上形成一小片明显的白色溢落垃圾堆",
        "并排摆着的两个极小的蓝色和灰色环卫垃圾桶，两桶均呈重度满溢外溢状态，桶顶垃圾高耸冒尖，桶脚周边铺散着五六个微小白色与深色垃圾袋",
        "并排立着的两个极小的红绿双色分类垃圾桶，桶内垃圾严重溢出桶口并向四周坍塌，桶前人行道地面成片散落着微小白色塑料袋与浅色杂物",
    ],
    ("multi_bin", "crest_light"): [
        "一字并排的三个极小的蓝、绿、灰塑料分类垃圾桶，其中两桶顶部鼓出高出桶口的白色满溢垃圾堆，其余桶也已装满冒尖，桶脚零星散落几个微小白色垃圾团",
        "沿路缘排开的四个极小的彩色塑料分类垃圾桶，多只桶顶部明显堆出白色满溢垃圾鼓包，桶前地砖零星掉着少量白色碎垃圾",
        "简易蓝灰小顶棚下并排的三个极小的塑料分类垃圾桶，多只桶口高高堆满白色满溢垃圾，点位边缘地面零星散落少量白色碎垃圾",
        "一字排开的三个极小的深绿色与蓝色环卫垃圾桶，每只桶顶均鼓出高出桶沿的白色满溢垃圾堆，桶脚零星散落少量白色杂物",
    ],
    ("multi_bin", "heavy_bags"): [
        "一字并排的三个极小的绿、蓝、灰塑料分类垃圾桶，多只桶严重爆满、顶部高高堆出白色垃圾，这排桶前方及两端地面紧贴堆放着四五个微小白色与深色垃圾袋",
        "沿路边排列的四个极小的彩色塑料分类垃圾桶，其中三只桶垃圾严重满溢高出桶沿，桶脚外侧紧靠桶身散放着五六个微小白色与浅黄色垃圾袋",
        "简易分类亭旁并排的三四个极小的塑料垃圾桶，多只桶顶白色满溢垃圾高高冒尖，桶前人行道边缘堆着四五个微小白色垃圾袋与棕色纸板堆",
        "并排立着的三个极小的深绿色与深灰色垃圾桶，三桶均严重满溢、桶顶高高堆起白色垃圾，桶旁地面紧贴散放着四五个微小白色垃圾袋",
    ],
    ("multi_bin", "severe_spill"): [
        "一字并排的三个极小的蓝、绿、灰分类垃圾桶，多只桶垃圾重度满溢并从桶口溢出滑落，桶前与两侧地面外溢散落成一小片白色与深色垃圾袋杂乱堆",
        "沿路缘排开的四个极小的彩色分类垃圾桶，整排桶均呈严重爆满外溢状态，桶顶垃圾高出桶口并向外坍塌，桶脚四周铺散着六七个微小白色垃圾袋与杂物",
        "简易垃圾收集点内并排的三个极小的塑料垃圾桶，桶内垃圾重度满溢并大面积溢出到点位前方人行道上，形成一小片白色垃圾袋与浅色杂物外溢区",
        "一字排开的三个极小的绿色与灰色环卫垃圾桶，垃圾高高冒出桶口并沿桶壁坍塌外溢，桶周地面散落成片微小白色垃圾袋与碎杂物，满溢迹象突出",
    ],
}

# 紧缩占比 + 绑定物理参照（相对车道宽度与同画面小汽车长度），强抑制模型放大垃圾桶
SCALES = {
    "single_bin": (
        "该满溢垃圾桶只是整片宽阔城市街景里极其渺小的局部小目标，位于画面靠边缘的远处角落，"
        "单个垃圾桶宽度仅占整幅画面宽度的1.5%至2.5%，远小于旁边单条机动车道宽度且比同画面小汽车小得多，"
        "但深色桶顶鼓出的白色满溢垃圾堆与旁侧微小白色垃圾袋依然清晰可辨"
    ),
    "double_bin": (
        "这组并排满溢垃圾桶只是整片宽阔城市街景里非常小的局部目标，位于画面靠边缘的远处角落，"
        "两桶整体宽度仅占整幅画面宽度的2%至3.5%，明显小于旁边一辆小汽车的车长，"
        "但桶顶鼓出的白色满溢垃圾堆与桶脚散落白袋依然清晰可辨"
    ),
    "multi_bin": (
        "这排满溢分类垃圾桶只是整片宽阔城市街景里的局部小目标，位于画面靠边缘的远处角落，"
        "整排垃圾桶总宽仅占整幅画面宽度的3%至4.5%，顶部鼓出的白色满溢垃圾堆与桶周溢落白袋在灰色人行道上清晰可辨"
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

    by_group = {}
    for item, q in zip(weighted_items, quotas):
        g = item[0]
        by_group.setdefault(g, []).extend([item] * q)
    for g, seq in by_group.items():
        perm = sorted(range(len(seq)), key=lambda i: _hash01(f"trash_v2|{axis}|in|{g}|{i}"))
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
                _hash01(f"trash_v2|{axis}|pick|{step}|{g}"),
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
    perm = sorted(range(count), key=lambda i: _hash01(f"trash_v2|{axis}|{i}"))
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
                _hash01(f"trash_v2_pick|{step}|{s}|{b}|{o}"),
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
        f"{view_text}，{alt}，使用标准航拍广角镜头拍摄。"
        f"{body}。"
        f"{scale}。"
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
        scale = SCALES[entry["bin_group"]]

        prompt = _assemble_prompt(
            view_text, alt, entry["skeleton"], pos,
            entry["bin_overflow"], entry["surround"], scale, light_text,
        )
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
_FORBIDDEN_WORDS = (
    # CFG=1 禁用负向与天空词（写"没有天空"也会把天空画出来）
    "排除：", "不要", "禁止出现", "不可出现", "空桶", "盖子关闭",
    "天空", "地平线", "螺旋桨", "云台", "飞手",
    # 诱发低空平视或近景特写放大的词
    "中低空", "建筑立面", "商铺门头", "快递柜", "240升", "餐盒", "饮料瓶", "泡沫箱",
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

_expected_views = {"near_vertical": 840, "steep_oblique": 560}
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
