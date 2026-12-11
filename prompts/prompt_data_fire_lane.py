# -*- coding: utf-8 -*-
"""消防车通道占用检测（400 张纯正样本）无人机文生图提示词库。

设计依据：《消防车通道占用提示词设计.md》，深度对标三张真实城市无人机巡检参考图，
面向 Qwen-Image-2.1-Turbo（8 步权重烘焙调度，CFG=1，不传 negative_prompt）优化：
  1. 全文采用纯正向空间与材质描述，绝不写长否定/排除清单（避免 CFG=1 反向激活）。
  2. 机位锚定城市巡检中低空大倾角至近垂直俯拍（离地 45~70 米、俯角 70°~85°），
     镜头只拍摄地面道路与周边建筑屋顶树冠，画面中没有天空与地平线；单车约占画宽 8%~13%。
  3. 四大场景群精确配额：
     - S1 单位/学校/大型建筑门口广场黄色菱形大网格（25%，100 张，纯网格）
     - S2 老城区小区/单位支路出入口 + 「消防通道 禁止占用」地面黄字（30%，120 张，含文字）
     - S3 单位/园区/小区电动伸缩门及道闸前黄色方框叉号网格（25%，100 张，纯网格）
     - S4 住宅小区内部消防车道 / 商住楼登高操作场地（20%，80 张，含文字）
  4. 占用物精确配额：机动车违停占道 85%（单车 40% + 双车 30% + 三车 15% = 340 张）+
     非机动车扎堆 8%（32 张）+ 杂物货物堆放 7%（28 张）。
  5. 光影精确配额：阴天/多云柔和漫射光 55% + 晴天斜射光带树冠斑驳影 30% +
     傍晚暖光/雨后微湿 15%；标线强调略带磨损与轮胎磨痕的哑光交通黄漆。
  6. 分层配额铺槽 + sha256 独立打乱 + 联合赤字平滑交错排布，保证 400 条提示词
     100% 唯一、跨机器确定性一致，且前 10 条（--small 试跑）自动覆盖全部场景与占用类型。
"""

from hashlib import sha256

TASK_NAMES = {
    "fire_lane_occupancy": "消防车通道占用",
}
TASKS = list(TASK_NAMES)

COUNTS = {
    "fire_lane_occupancy": 400,
}
SMALL_COUNT = 10  # --small 试跑张数

# ---------------------------------------------------------------- 画质尾巴
# 保留项目实测安全的极简纪实画质尾，避免长否定列表在 CFG=1 下产生反效果。
PHOTO_TAIL = (
    "真实城市无人机巡检航拍照片，纪实摄影质感、自然写实、非CG渲染，"
    "路面标线与车辆细节清晰、自然磨损质感，画面干净无水印"
)

# ---------------------------------------------------------------- 视角与高度（45~70m，70°~85°）
# 方位与俯角合并为自洽条目：2 档近垂直（40%）+ 3 档大倾角斜俯拍（60%）。
VIEWS = [
    ("near_vertical", "无人机高空接近垂直俯拍，俯角约85度，镜头垂直向下", 20),
    ("near_vertical", "无人机高空近垂直俯拍，俯角约80度，路面标线与车位边界规整清晰", 20),
    ("steep_oblique", "无人机高空大倾角斜俯拍，俯角约75度，兼顾路面标线与周边建筑屋顶和树冠层次", 20),
    ("steep_oblique", "无人机高空大倾角斜俯拍，俯角约72度，道路走向与出入口纵深关系清晰", 20),
    ("steep_oblique", "无人机高空斜俯拍，俯角约70度，建筑屋顶侧面、门禁设施与路面空间关系清楚", 20),
]

VIEW_LABELS = {
    "near_vertical": "近垂直俯拍(80°~85°)",
    "steep_oblique": "大倾角斜俯拍(70°~75°)",
}

ALTITUDES = [
    "离地约45米",
    "离地约50米",
    "离地约55米",
    "离地约60米",
    "离地约65米",
    "离地约70米",
]

# ---------------------------------------------------------------- 光影天气（55% 阴天多云 / 30% 晴天 / 15% 傍晚雨后）
LIGHTS = [
    ("overcast", "阴天均匀柔和漫射光，光照平缓柔和，车辆底部与树冠下方有自然接触暗影，路面呈写实偏冷灰暗色调", 20),
    ("overcast", "多云天气柔和自然昼光，云层散射光均匀照亮沥青路面与建筑屋顶，反差克制自然，黄色标线略显使用陈旧感", 20),
    ("overcast", "多云微阴白天自然光，路面带有轻微车轮磨痕与局部干湿色差，整体呈真实巡检监控低饱和色调", 15),
    ("sunny", "晴朗白天上午自然阳光，行道树冠与车辆在沥青路面上投下清晰的斜向阴影，树影斑驳落在路面与车身", 15),
    ("sunny", "晴天午后自然斜射日光，光照方向统一，车辆、护栏与立杆投影清晰拉长，画面通透写实", 15),
    ("evening_damp", "晴转多云傍晚偏暖低角度自然光，长影柔和落在路面与黄色网格标线上，质感自然真实", 8),
    ("evening_damp", "雨后初晴多云自然光，深灰色沥青与水泥路面局部微湿并有零星暗色水渍，标线与车身带微弱反光", 7),
]

LIGHT_LABELS = {
    "overcast": "阴天/多云柔光",
    "sunny": "晴天斜射光(带树影)",
    "evening_damp": "傍晚暖光/雨后微湿",
}

# ---------------------------------------------------------------- 四大场景群（S1~S4）
SCENE_GROUPS = ("S1", "S2", "S3", "S4")
SCENE_LABELS = {
    "S1": "S1·广场/路口菱形大网格(纯网格)",
    "S2": "S2·老城区支路口+地面黄字",
    "S3": "S3·伸缩门/道闸方框叉号网格(纯网格)",
    "S4": "S4·小区内消防道/登高场地+地面黄字",
}
SCENE_MARKING_TYPES = {
    "S1": "grid_only",
    "S2": "grid_with_text",
    "S3": "grid_only",
    "S4": "grid_with_text",
}
MARKING_LABELS = {
    "grid_only": "纯黄色网格标线",
    "grid_with_text": "黄色网格+路面黄字",
}

# 400 张精确场景×占用配额表（严格满足 S1 25% / S2 30% / S3 25% / S4 20%，
# 以及单车 40% / 双车 30% / 三车 15% / 非机动车 8% / 杂物 7%）。
OCC_GROUPS = ("car_single", "car_double", "car_triple", "ebike_cluster", "cargo_debris")
OCC_LABELS = {
    "car_single": "机动车·单车压占",
    "car_double": "机动车·双车占道",
    "car_triple": "机动车·三车密集占道",
    "ebike_cluster": "非机动车·电动车扎堆",
    "cargo_debris": "杂物/货物/摊位堆放",
}
MOTOR_OCC_GROUPS = {"car_single", "car_double", "car_triple"}

QUOTA_MATRIX = {
    "S1": {"car_single": 40, "car_double": 30, "car_triple": 15, "ebike_cluster": 8, "cargo_debris": 7},
    "S2": {"car_single": 48, "car_double": 36, "car_triple": 18, "ebike_cluster": 10, "cargo_debris": 8},
    "S3": {"car_single": 40, "car_double": 30, "car_triple": 15, "ebike_cluster": 8, "cargo_debris": 7},
    "S4": {"car_single": 32, "car_double": 24, "car_triple": 12, "ebike_cluster": 6, "cargo_debris": 6},
}

SKELETONS = {
    "S1": [
        (
            "中国城市主干道旁的公共机构大门口广场，开阔的暗灰色沥青入口处划设有{marking}，"
            "网格边沿立有一排黑白色防撞短柱；紧邻广场外侧是多车道城市柏油马路，"
            "可见红白相间的斑马线、白色导向箭头与中央白色金属隔离护栏；{occupant}；{surround}"
        ),
        (
            "中国城市学校或医院大门前的宽阔沥青出入口广场，大门外侧消防通道地面划设有{marking}，"
            "外接城市主干道与白色斑马线，路侧设有带绿化分隔带的非机动车道；{occupant}；{surround}"
        ),
        (
            "中国城市商业大楼及写字楼临街出入口广场，建筑门前暗灰沥青消防通道地面划设有{marking}，"
            "广场边缘设有石墩与人行道铺装，衔接外侧繁忙的城市柏油道路；{occupant}；{surround}"
        ),
    ],
    "S2": [
        (
            "中国南方老城区居民小区支路出入口，深灰色旧沥青通道斜向通往外侧城市主路，"
            "通道口地面划设有{marking}；出入口旁立有白色小岗亭并铺设黑黄橡胶减速带，"
            "路口衔接主路白色斑马线；{occupant}；{surround}"
        ),
        (
            "中国成熟老旧社区与沿街单位共用消防通道出入口，沥青通道两侧紧贴居民楼与老式坡顶房屋，"
            "通道地面划设有{marking}；路面可见铸铁井盖与减速带，空中斜跨几根黑色架空电线；"
            "{occupant}；{surround}"
        ),
        (
            "中国老城区临街单位大院消防车支路口，灰黑色沥青支路直通外部城市道路，"
            "通道口清晰划设有{marking}；通道两侧绿树成荫、门卫亭紧靠路边，外侧主路车流正常；"
            "{occupant}；{surround}"
        ),
    ],
    "S3": [
        (
            "中国单位大院及厂区大门出入口，白色电动伸缩门与铁皮门卫室横跨灰色水泥沥青通道，"
            "大门紧前方地面划设有{marking}；通道一侧紧邻单位院墙与人行小门；"
            "{occupant}；{surround}"
        ),
        (
            "中国工业园区或社区大院起落道闸出入口，道闸杆、值班岗亭与白色护栏旁的水泥通道地面划设有{marking}；"
            "院外紧贴绿篱人行道与多车道城市柏油马路，路面漆有白色导向箭头；{occupant}；{surround}"
        ),
    ],
    "S4": [
        (
            "中国城市住宅小区内部环形消防车通道，灰黑色沥青小区主路沿居民楼楼下延伸，"
            "路面清晰划设有{marking}；路旁为修剪整齐的小区绿化灌木带、人行步道与少量合法划线的路侧停车位；"
            "{occupant}；{surround}"
        ),
        (
            "中国商住综合体侧面及背街消防车登高操作场地，开阔的灰色水泥沥青通道紧贴建筑外墙与单元门廊，"
            "地面划设有{marking}；一侧有垃圾分类亭、快递柜与沿街商户后门；{occupant}；{surround}"
        ),
    ],
}

MARKINGS = {
    "S1": [
        "大面积略带磨损的哑光黄色菱形交叉网格禁停区，黄色实线外框规整清晰",
        "大片泛旧哑光黄色菱形交叉网格线，网格线条清晰连续并带有自然车轮碾压磨痕",
        "宽大规整的黄色菱形交叉网格禁停区域，哑光交通黄漆略显陈旧自然",
    ],
    "S2": [
        "黄色实线边框与内部黄色大交叉网格，网格一侧沥青路面上清晰漆印着略带磨损的黄色大字「消防通道 禁止占用」",
        "略显陈旧的哑光黄色矩形边框和内部交叉网格线，边线旁地面清晰漆印着黄色字样「消防通道 禁止占用」",
        "黄色单实线边界与大菱形交叉网格禁停区，网格边缘清晰喷涂着略微褪色的黄色路面大字「消防车道 禁止占用」",
        "哑光交通黄色交叉网格禁停标线，紧贴网格外侧清晰漆印着规整的黄色大字「消防通道 禁止占用」",
    ],
    "S3": [
        "三格连排的哑光黄色矩形方框大叉号交叉网格禁停区，线条清晰且略带自然磨损",
        "紧贴大门口划设的黄色方框对角大叉号网格禁停区，泛旧哑光交通黄漆自然贴合灰色路面",
        "规整的黄色实线方框与内部交叉叉号网格禁停区，边缘略带轮胎擦痕，辨识度清晰",
    ],
    "S4": [
        "黄色双实线边界与内部大交叉网格，网格一侧地面清晰漆印着略显磨损的黄色大字「消防车道 禁止占用」",
        "规整的哑光黄色边框消防通道标线与大叉号网格，路面清晰喷涂着黄色醒目字样「消防通道 禁止占用」",
        "黄色实线外框与菱形交叉网格区域，标线旁清晰漆印着泛旧哑光黄色字样「消防车登高操作场地」",
    ],
}

SURROUNDS = {
    "S1": [
        "画面一侧有大片茂密深绿色行道树冠覆盖人行道，主干道上有数辆正常行驶与等红灯的小轿车，路边停着零星电动自行车",
        "路侧行道树冠枝叶茂盛，红白斑马线旁立着白色交通信号灯杆，人行道上有零星行人走过，相邻车道车流正常通行",
        "广场旁可见绿色矮灌木带与停满电动车的非机动车泊位，主路多条车道上车辆有序行驶，地面可见白色行车箭头与停车线",
        "画面边缘探入建筑屋顶檐口与大片香樟树冠，非机动车道上漆有白色自行车标志，邻近主干道上有轿车和公交车正常经过",
    ],
    "S2": [
        "画面左右两侧有大面积茂密梧桐树冠探出并遮蔽部分路面边缘，下方城市主路斑马线上有几名骑电动车行人通过，一辆浅蓝色公交车正沿主路驶过",
        "通道两侧高大梧桐树与香樟树冠层层叠叠，一侧露出红瓦坡顶房屋与略带锈迹的彩钢瓦屋顶，主路上可见正常行驶的轿车与白色车道箭标",
        "大片浓密行道树冠占据画面一角，老旧灰瓦和铁皮屋顶紧贴通道边缘，通道内侧树荫下合法停着几辆小汽车，路边停着零星共享单车",
        "绿意浓郁的街头梧桐树冠在画面两侧自然围合，可见沿街商铺屋顶、电线杆、斑马线以及正常通行的小轿车和外卖电动车",
    ],
    "S3": [
        "院内一侧有灰色顶棚停车棚及整齐停在绿色合法车位内的数辆轿车，旁侧耸立茂密绿树、水泥电线杆与钢架电力铁塔，右侧外接铺砖人行道与城市主干道",
        "画面一侧可见斑驳沧桑的灰色混凝土平屋顶与局部锈迹蓝色彩钢瓦屋顶，大门口外侧散放着两三个红白交通锥桶，旁侧修剪整齐的绿篱中种着几棵低矮棕榈树",
        "通道旁绿树茂密、可见蓝色铁皮小棚与公告栏，外侧人行道铺着透水砖并划有绿色非机动车道，邻近主干道上有白色虚线车道线与路过的电动车",
        "院内地面有局部轻微水渍与白色出口箭头，合法泊位内停放着数辆小汽车作为参照，周围围墙、绿树与老旧办公楼屋顶层次真实",
    ],
    "S4": [
        "画面边缘可见多层或高层居民楼的灰白色平屋顶、太阳能热水器与空调外机平台，楼间大片深绿色乔木树冠探出遮挡部分边角",
        "小区绿化带内乔木与灌木错落有致，不远处白色划线合法车位内整齐停放着几辆家用轿车，人行便道上有零星居民步行经过",
        "通道两侧可见单元门雨棚、红色室外消火栓箱、井盖、减速带与零星停放的自行车，生活气息真实自然",
        "商住楼平屋顶设备管道与周边绿树自然入画，外侧连接城市支路与斑马线，路面上可见轻微磨损痕迹与自然灰尘质感",
    ],
}

# ---------------------------------------------------------------- 占用物描述（几何化写死压占空间关系）
OCCUPANTS = {
    "car_single": [
        "一辆深蓝色三厢轿车斜停在黄色网格禁停区边缘内部，四个车轮直接压在黄色网格标线上，车身明显占用消防通道口",
        "一辆黑色大型SUV正直停放在黄色方框叉号网格中央，车身正面堵在出入口通道前，轮胎完全压占在黄色网格线上",
        "一辆白色三厢家用轿车横向停在黄色消防通道网格区内，车身完全落于黄色实线边框内部，直接阻挡通道通行",
        "一辆银灰色轿车略带偏斜地停放在黄色交叉网格标线上，车头侵入通道中部，压占消防通道核心区域",
        "一辆深灰色SUV停靠在黄色网格禁停区一侧，半幅以上车身压在黄色交叉网格线和边框内部，明显侵占通行空间",
        "一辆白色小型厢式面包车直接停在黄色消防通道网格上，车轮压住黄色网格线，挡住通道入口的大半宽度",
        "一辆蓝牌白色轻型小货车停放在黄色网格禁停区内部，货厢与车身完整压占在黄色交叉网格标线上",
        "一辆红色两厢小轿车斜向违停在黄色网格线拐角处，整车位于黄色禁停边框以内，与旁边畅通道路形成鲜明对比",
    ],
    "car_double": [
        "一辆白色轿车与一辆银灰色轿车一前一后纵向停放在黄色交叉网格禁停区上，两车车轮均压在黄色网格线与边线内侧，将消防通道大幅收窄",
        "一辆黑色SUV与一辆深灰色轿车错位停放在黄色网格禁停区内，两车前后相距约一米并直接压占黄色标线，堵住通道出入口",
        "一辆白色SUV与一辆银色三厢轿车并排停在黄色消防通道网格区域中央，两车完整占据黄色实线边框内部，封堵大半通道宽度",
        "一辆蓝色轿车与一辆白色小型面包车一正一斜停放在黄色交叉网格上，两车均压在黄色网格标线内部，严重妨碍消防车通行",
        "两辆家用轿车（一辆黑色、一辆浅香槟色）沿黄色消防通道边线前后紧贴停放，车身直接压占黄色交叉网格与边缘区域",
        "一辆灰色轿车与一辆黑色MPV商务车停在黄色网格禁停区内部，两车斜向占用黄色网格面积过半",
        "一辆白色微型货车与一辆深蓝色轿车一前一后停放在黄色网格线上，占据通道出入口核心位置",
    ],
    "car_triple": [
        "三辆小汽车（白色轿车、黑色SUV与银灰色轿车）一字纵排连续停放在黄色消防通道网格区内，三车均压占黄色网格标线，几乎堵满整段通道",
        "三辆不同颜色的家用轿车与SUV呈斜向紧凑停放在黄色网格禁停区内部，车身大片覆盖黄色交叉网格线，彻底阻断通道入口",
        "两辆黑色与白色轿车加一辆银色面包车混杂停放在黄色消防通道内，三车前后交错压占黄色网格与实线边框",
        "三辆小汽车（灰色SUV、红色轿车、白色轿车）沿黄色消防通道两侧错位违停，车身全部侵入黄色标线以内，仅留极窄缝隙",
        "一辆小型蓝牌货车与两辆家用轿车依次停放在黄色交叉网格禁停区内，三车密集压占通道出入口",
    ],
    "ebike_cluster": [
        "十余辆电动自行车与外卖电瓶车杂乱成排停放在黄色消防通道网格区内部，车头朝向不一并大片压占黄色网格标线，堵住通道出入口",
        "两排密集停放的共享单车、电动自行车与一辆蓝色电动三轮车挤占在黄色网格禁停区内，车身完全覆盖部分黄色交叉网格线",
        "七八辆电动车和两辆载货电动三轮车横七竖八停在黄色消防通道边线内侧，明显压占黄色标线并缩窄消防车通行宽度",
        "成群杂乱停放的电动自行车与摩托车占据了大门口黄色网格禁停区的半幅路面，车辆密集压在黄色网格线上",
    ],
    "cargo_debris": [
        "黄色消防通道网格区内部成堆摆放着数十个棕色快递纸箱、蓝色塑料周转箱与木托盘货物，明显压占黄色网格标线并阻塞通道",
        "黄色网格禁停区内堆放着成批建筑装修材料、灰色水泥编织袋与成捆管材，杂乱压占在黄色交叉网格线上",
        "两辆带蓝色遮阳棚的移动摊位推车以及散落的塑料筐、折叠桌椅直接摆放在黄色消防通道网格内，侵占通行区域",
        "黄色消防通道网格中央堆放着成排废旧纸板捆、塑料桶与临时拉起的红白塑料水马和锥桶，直接挡住通道出入口",
    ],
}

SCALES = {
    "motor": "画面中每辆小汽车长度约占画面宽度的8%至13%，黄色消防通道网格标线、压占位置与车身轮廓清晰可辨",
    "non_motor": "画面中被占用的黄色消防通道网格区域清晰完整，侵占物与黄色网格标线的压占面积约占画面宽度的10%至18%，细节清晰可辨",
}


# ---------------------------------------------------------------- 确定性配额与平滑交错

def _hash01(text):
    return int(sha256(text.encode("utf-8")).hexdigest()[:12], 16) / 16 ** 12


def _weighted_slots(axis, weighted_items, count):
    """按权重将 weighted_items 铺满 count 个槽位（最大余数法），再用位置哈希独立打乱。"""
    weights = [w for *_, w in weighted_items]
    total_w = sum(weights)
    raw = [count * w / total_w for w in weights]
    quotas = [int(v) for v in raw]
    left = count - sum(quotas)
    order = sorted(range(len(weighted_items)), key=lambda i: (-(raw[i] - quotas[i]), i))
    for i in order[:left]:
        quotas[i] += 1
    seq = []
    for item, q in zip(weighted_items, quotas):
        seq.extend([item] * q)
    perm = sorted(range(count), key=lambda i: _hash01(f"fire_lane|{axis}|{i}"))
    return [seq[i] for i in perm]


def _uniform_slots(axis, values, count):
    """均权铺槽 + 位置哈希独立打乱（同一取值出现次数相差不超过 1）。"""
    quota, extra = divmod(count, len(values))
    seq = [v for v in values for _ in range(quota)] + list(values[:extra])
    perm = sorted(range(count), key=lambda i: _hash01(f"fire_lane|{axis}|{i}"))
    return [seq[i] for i in perm]


def _interleave_buckets(buckets):
    """联合赤字平滑交错：保证任意前 K 条（含 --small 前 10 条）都逼近全局场景×占用配比。"""
    total = sum(len(q) for q in buckets.values())
    scene_target = {s: sum(len(buckets[(s, o)]) for o in OCC_GROUPS) / total for s in SCENE_GROUPS}
    occ_target = {o: sum(len(buckets[(s, o)]) for s in SCENE_GROUPS) / total for o in OCC_GROUPS}
    pair_target = {k: len(q) / total for k, q in buckets.items()}

    scene_used = {s: 0 for s in SCENE_GROUPS}
    occ_used = {o: 0 for o in OCC_GROUPS}
    pair_used = {k: 0 for k in buckets}
    cursors = {k: 0 for k in buckets}

    ordered = []
    for step in range(1, total + 1):
        best_key = None
        best_score = None
        for key, items in buckets.items():
            if cursors[key] >= len(items):
                continue
            s, o = key
            # 优先平衡场景群与占用子类赤字，再兼顾二元组合赤字，最后以确定性哈希打破平局
            score = (
                (scene_target[s] * step - scene_used[s]) * 2.0
                + (occ_target[o] * step - occ_used[o]) * 2.0
                + (pair_target[key] * step - pair_used[key]),
                _hash01(f"pick|{step}|{s}|{o}"),
            )
            if best_score is None or score > best_score:
                best_score = score
                best_key = key
        s, o = best_key
        ordered.append(buckets[best_key][cursors[best_key]])
        cursors[best_key] += 1
        scene_used[s] += 1
        occ_used[o] += 1
        pair_used[best_key] += 1
    return ordered


def _assemble_prompt(view_text, alt, skeleton, marking, occupant, surround, scale, light_text):
    body = skeleton.format(marking=marking, occupant=occupant, surround=surround)
    return (
        f"{view_text}，{alt}，使用标准镜头拍摄，镜头只拍摄地面道路与周边建筑屋顶和树冠，"
        f"画面中没有天空与地平线。"
        f"{body}。"
        f"{scale}。"
        f"{light_text}。"
        f"{PHOTO_TAIL}。"
    )


def _build_all_items():
    total = COUNTS["fire_lane_occupancy"]
    # 先在全局为视角、高度、光影铺槽并打乱，确保全局配比精确无偏
    global_views = _weighted_slots("view", VIEWS, total)
    global_alts = _uniform_slots("alt", ALTITUDES, total)
    global_lights = _weighted_slots("light", LIGHTS, total)

    # 先为每个 (场景群, 占用子类) 桶生成语义正文（骨架 × 标线 × 占用物 × 周边肌理）
    raw_buckets = {}
    for s in SCENE_GROUPS:
        s_total = sum(QUOTA_MATRIX[s].values())
        s_skels = _uniform_slots(f"{s}_skel", SKELETONS[s], s_total)
        s_marks = _uniform_slots(f"{s}_mark", MARKINGS[s], s_total)
        s_surrs = _uniform_slots(f"{s}_surr", SURROUNDS[s], s_total)
        pos = 0
        for o in OCC_GROUPS:
            q = QUOTA_MATRIX[s][o]
            o_descs = _uniform_slots(f"{s}_{o}_occ", OCCUPANTS[o], q)
            bucket = []
            for i in range(q):
                bucket.append({
                    "scene_group": s,
                    "marking_type": SCENE_MARKING_TYPES[s],
                    "occ_group": o,
                    "is_motor": o in MOTOR_OCC_GROUPS,
                    "skeleton": s_skels[pos],
                    "marking": s_marks[pos],
                    "surround": s_surrs[pos],
                    "occupant": o_descs[i],
                })
                pos += 1
            raw_buckets[(s, o)] = bucket

    # 平滑交错排布后再依次绑定全局配额的视角 / 高度 / 光影，让前 10 张试跑同样在光影和视角上均衡
    interleaved = _interleave_buckets(raw_buckets)
    items = []
    seen = set()
    for idx, entry in enumerate(interleaved):
        view_type, view_text, _ = global_views[idx]
        alt = global_alts[idx]
        light_type, light_text, _ = global_lights[idx]
        scale = SCALES["motor"] if entry["is_motor"] else SCALES["non_motor"]

        prompt = _assemble_prompt(
            view_text, alt, entry["skeleton"], entry["marking"],
            entry["occupant"], entry["surround"], scale, light_text,
        )
        # 极低概率撞车时顺延替换高度/周边，保证 100% 唯一
        if prompt in seen:
            s = entry["scene_group"]
            for alt_try in ALTITUDES:
                for surr_try in SURROUNDS[s]:
                    cand = _assemble_prompt(
                        view_text, alt_try, entry["skeleton"], entry["marking"],
                        entry["occupant"], surr_try, scale, light_text,
                    )
                    if cand not in seen:
                        alt = alt_try
                        prompt = cand
                        break
                if prompt not in seen:
                    break
        seen.add(prompt)
        items.append({
            "task": "fire_lane_occupancy",
            "scene_group": entry["scene_group"],
            "marking_type": entry["marking_type"],
            "occ_group": entry["occ_group"],
            "is_motor": entry["is_motor"],
            "view_type": view_type,
            "alt": alt,
            "light_type": light_type,
            "prompt": prompt,
        })
    return items


ALL_ITEMS = _build_all_items()


def build_items(task="fire_lane_occupancy", count=None):
    """返回指定数量的结构化提示词条目（含维度标签，供 --dry-run 统计与出图使用）。"""
    if task not in COUNTS:
        raise KeyError(task)
    limit = COUNTS[task] if count is None else count
    if limit <= 0:
        raise ValueError("count 必须大于 0")
    if limit > len(ALL_ITEMS):
        raise ValueError(f"{task} 仅有 {len(ALL_ITEMS)} 条独立提示词，无法生成 {limit} 张")
    return [dict(item) for item in ALL_ITEMS[:limit]]


def build_prompts(task="fire_lane_occupancy", count=None):
    """返回指定数量的纯提示词字符串列表。"""
    return [item["prompt"] for item in build_items(task, count)]


PROMPTS = {task: build_prompts(task) for task in TASKS}

# ---------------------------------------------------------------- 导入自检断言
_FORBIDDEN_NEGATIVE = ("排除：", "不要", "禁止出现", "不可出现", "螺旋桨", "云台", "飞手")
_expected_total = COUNTS["fire_lane_occupancy"]
if len(ALL_ITEMS) != _expected_total or len({x["prompt"] for x in ALL_ITEMS}) != _expected_total:
    raise ValueError(f"fire_lane_occupancy: 提示词数量或唯一性不满足 {_expected_total}")

_motor_cnt = sum(1 for x in ALL_ITEMS if x["is_motor"])
if _motor_cnt != 340:
    raise ValueError(f"机动车占比异常：预期 340（85%），实际 {_motor_cnt}")

for _idx, _item in enumerate(ALL_ITEMS, 1):
    _p = _item["prompt"]
    if "画面中没有天空与地平线" not in _p:
        raise ValueError(f"第 {_idx} 条缺少视场空间限定")
    if "黄色" not in _p or ("网格" not in _p and "消防通道" not in _p and "消防车道" not in _p):
        raise ValueError(f"第 {_idx} 条缺少黄色消防通道标线锚点")
    for _bad in _FORBIDDEN_NEGATIVE:
        if _bad in _p:
            raise ValueError(f"第 {_idx} 条混入 CFG=1 禁用负向词「{_bad}」")
