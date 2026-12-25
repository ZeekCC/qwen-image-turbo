# -*- coding: utf-8 -*-
"""交通拥堵检测（800 张纯正样本）高空无人机俯拍文生图提示词库 v3（基于 9b1cc65 初始版精修：减车量 + 单向对向空 + 局部非满塞拥堵）。

设计依据：《交通拥堵提示词设计.md》（v3），完整保留初始 9b1cc65 版本的 80~140m 高空机位、35 套场景骨架、道路走向与材质肌理，
仅针对初始版“车太多、双向所有车道都拥堵、整条车道从头塞到尾”做三项精准调整：
  1. **大幅提高“一个方向比较空、另一个方向比较拥堵”的配额占比（达 95% 以上非对称双向对比）**：
     - `C1` 单向潮汐分段拥堵 + 对向车道宽松空旷：提升至 **288 张（36.0%）**；
     - `C3` 路口单侧进口斑马线前分段积压 + 对向车道较空：提升至 **176 张（22.0%）**；
     - `C4` 单向并道/匝道合流口局部簇状缓行 + 上下游渐疏且对向较空：**128 张（16.0%）**；
     - `C5` 单向转弯/出口专用道局部排队 + 同向邻道与对向车道较空：**112 张（14.0%）**；
     - `C6` 单向临停或路口局部短段缓行 + 下游与对向较空：**56 张（7.0%）**；
     - `C2` 压缩至 **40 张（5.0%）**，且改为“一侧中度分段缓行、对向稀疏正常流”，彻底取消双向全车道塞满。
  2. **拥堵方向绝非整条车道从头塞到尾（分段/簇状积压 + 参差队尾 + 首尾留空）**：
     - 删除 `从画面一端到另一端填满`、`绵延贯通整个画面`、`一直延伸出画面底边`、`全部蓄满`、`完全占满` 等满塞词；
     - 明确拥堵仅集中在路段中段、路口停止线后半段或合流梗阻点附近一段区域，同向各车道队尾长短参差错落，
       队列前方或队尾后方仍留出明显的空置路面段，车与车之间亦有 2~5 米有紧有松的自然跟车间距。
  3. **显著减少单幅汽车数量（从 35~80 辆压减至拥堵侧 10~22 辆、对向空侧 1~4 辆）**：
     - 同步去掉视角、光影、车型段里的 `密集车阵/密集排队` 放大词并写入导入硬断言拦截。
"""

from hashlib import sha256

TASK_NAMES = {
    "traffic_congestion": "交通拥堵检测",
}
TASKS = list(TASK_NAMES)

COUNTS = {
    "traffic_congestion": 800,
}
SMALL_COUNT = 20  # --small 试跑张数（全覆盖 7 场景 × 6 拥堵形态 × 3 高空俯拍视角 × 5 光影 × 双路面材质）

# ---------------------------------------------------------------- 固定实拍尾段（纯正向，低饱和日常交通巡检航拍质感）
PHOTO_TAIL = (
    "真实无人机高空交通巡检航拍实拍照片，低饱和自然克制的城市航拍成像色调，"
    "车顶玻璃天窗、路面标线与周边建筑园林肌理细节丰富真实，光学质感自然柔和，画面干净无水印"
)

# ---------------------------------------------------------------- 3 大高空无人机俯拍视角（45% + 35% + 20% = 100%）
VIEWS = [
    (
        "near_vertical",
        "无人机高空正射垂直俯拍巡检，俯角约88度，中焦航拍镜头正垂直向下俯瞰道路交通走廊与两侧街区环境，"
        "道路两侧边线平直规整、画面内车辆均呈清晰的正俯视车顶轮廓，整幅画幅四周从顶边到底边完全被路面、建筑屋顶与绿地树冠填满",
        23,
    ),
    (
        "near_vertical",
        "无人机高空近垂直俯拍，俯角约84度，标准航拍镜头近似正射向下拍摄城市道路与两侧相邻地块，"
        "各条车道平行舒展、路面车辆的车顶天窗与前后挡风玻璃清晰分明，整幅画幅完全被地表道路、树冠与建筑屋面铺满",
        22,
    ),
    (
        "steep_oblique",
        "无人机高空大倾角陡斜俯拍巡检，俯角约75度，中焦航拍镜头从高空斜向下俯瞰整段道路与周边街景，"
        "既清晰展现拥堵方向局部排队与对向宽松车道的疏密对比，又带出路侧建筑屋顶女儿墙与树冠的立体层次，整幅画幅四周完全被地面与屋顶实景填满",
        18,
    ),
    (
        "steep_oblique",
        "无人机高空陡俯拍，俯角约70度，标准航拍镜头从道路侧上方高空陡斜下瞰局部缓行车流与沿线环境，"
        "车辆顶面与前挡风玻璃朝向清晰可辨、车道纵深感自然平实，整幅画幅从上到下完全被道路、绿化带与周边建筑屋面铺满",
        17,
    ),
    (
        "wide_corridor",
        "无人机高空广域路网鸟瞰巡检，俯角约82度，航拍镜头从更高空域俯瞰较长跨度的道路走廊、上下游车道及周边连片地块，"
        "直观呈现局部拥堵排队区段与对向畅通车道的疏导对比关系，整幅画幅四周完全被地面路网、园林绿植与建筑群屋顶填满",
        10,
    ),
    (
        "wide_corridor",
        "无人机高空大视场交通态势俯拍，俯角约78度，镜头高空俯瞰完整路段瓶颈节点、局部缓行队列及两侧辅路环境，"
        "宏观路网衔接关系与单车车顶几何轮廓兼顾清晰，整幅画幅完全被地表街区、道路与绿化铺满",
        10,
    ),
]

VIEW_GROUPS = ("near_vertical", "steep_oblique", "wide_corridor")
VIEW_LABELS = {
    "near_vertical": "V1·高空正射垂直俯拍(84°~90°)",
    "steep_oblique": "V2·高空陡斜大倾角俯拍(68°~78°)",
    "wide_corridor": "V3·高空广域路网鸟瞰(76°~86°)",
}

ALTITUDES_BY_VIEW = {
    "near_vertical": [
        "飞行高度离地约80米",
        "飞行高度离地约90米",
        "飞行高度离地约100米",
        "飞行高度离地约115米",
    ],
    "steep_oblique": [
        "飞行高度离地约75米",
        "飞行高度离地约85米",
        "飞行高度离地约95米",
        "飞行高度离地约110米",
    ],
    "wide_corridor": [
        "飞行高度离地约110米",
        "飞行高度离地约120米",
        "飞行高度离地约130米",
        "飞行高度离地约140米",
    ],
}

# 道路在画幅中的走向与构图（保留参考图 1/2 经典纵向居中走廊，并拓展斜向、横向、弧形弯道与路口正交构图）
ORIENTATIONS = {
    "corridor": [
        "主道路走廊位于画面中部偏左或居中位置、正纵向贯穿画面上下边缘，道路约占画幅总宽度的三成，左右两侧大片区域完整展现周边环境",
        "道路走廊自画面上方至下方呈轻微斜向贯穿整幅画面，道路宽度约占画幅三成至四成，两侧对称或不对称展开丰富的街区与绿地肌理",
        "道路走廊沿画幅呈约二十五度斜对角平直穿过画面，车道线平行规整，道路两侧留出充裕空间展示周边屋顶、林木与场地细节",
        "道路走廊横向偏斜贯穿画面左右两端，多条平行车道横跨画幅中部，上下两侧完整呈现沿线建筑屋面、步道与绿化景观",
        "道路呈平缓自然的城市弧形弯道纵贯画面上下两端，车道标线随弯道平滑延伸，弯道内外两侧展开层次分明的绿化与建筑屋顶",
    ],
    "intersection": [
        "多车道主干道自画面下方纵向延伸至画面中上部的信号灯交叉口，道路两侧展开开阔的街角公园绿地、人行广场与现代建筑屋顶",
        "十字交叉口位于画面中部偏上或偏右位置，横向与纵向多条车道正交交汇，四角完整呈现街角绿地树冠、人行道铺装与商业办公楼屋面",
        "主干道与支路构成的丁字路口在画面中部规整交汇，主路纵向贯通画幅上下边缘，一侧衔接支路车道，周边环绕行道树冠与街区屋顶",
        "略带斜角的城市多车道十字路口在画幅内舒展铺开，四向进出口车道标线与斑马线规整对齐，街角两侧分布树池绿化与楼宇平屋顶",
    ],
    "merge": [
        "主干道纵向贯穿画面上下边缘，一侧紧邻的辅路或匝道以平缓夹角斜向汇入主路车道，两侧完整呈现绿化隔离带、园区屋顶或水岸林地",
        "高架或高速主线沿画幅纵向微斜延伸，右侧一条合流匝道顺滑并入主线外侧车道，画面两侧带出防撞护墙外的城市屋顶或边坡林木",
        "多车道道路沿画面纵向延伸并在中段收束汇合，收窄咽喉前后的上游排队段与下游疏解段同框呈现，两侧铺满真实地表环境",
    ],
}

# ---------------------------------------------------------------- 5 大光影与天气（288 / 208 / 128 / 96 / 80 = 800）
LIGHTS = [
    (
        "overcast",
        "阴天均匀柔和漫射自然光，云层漫射使路面与两侧屋顶、树冠明暗过渡平缓细腻，每辆汽车底盘下方均带紧贴车身的自然深色接触暗影",
    ),
    (
        "overcast",
        "多云天气平实柔和昼光，光线均匀无刺眼硬影，平坦路面、各色车顶天窗玻璃与周边秋叶绿植呈现自然低饱和真实质感",
    ),
    (
        "sunny_soft",
        "晴天上午温和斜射自然日光，路侧乔木树冠与建筑屋顶女儿墙在地面投下清晰适度的斜向阴影，排队车辆一侧带短促干净的车身投影",
    ),
    (
        "sunny_soft",
        "晴天午后柔和自然阳光，行道树冠在最外侧车道局部投下斑驳树影，车辆顶部金属漆面与挡风玻璃呈现温和真实的自然反光",
    ),
    (
        "sunny_clear",
        "晴朗日间通透明亮的高空自然昼光，地面道路标线、路面车辆轮廓与两侧园林建筑屋面细节清晰锐利，色彩平实自然",
    ),
    (
        "post_rain",
        "阵雨过后微湿深灰路面与柔和阴天漫射天光，潮湿路面质感深沉稳重并映出车尾微弱漫反射，路侧绿植树冠色泽湿润饱满",
    ),
    (
        "rush_hour_dusk",
        "早晚通勤高峰傍晚或清晨柔和偏暖自然天光，环境光线平缓通透，局部排队缓行的车辆亮起自然柔和的红色尾灯与浅白前照灯",
    ),
]
LIGHT_QUOTAS = {
    "overcast": 288,
    "sunny_soft": 208,
    "sunny_clear": 128,
    "post_rain": 96,
    "rush_hour_dusk": 80,
}
LIGHT_GROUPS = ("overcast", "sunny_soft", "sunny_clear", "post_rain", "rush_hour_dusk")
LIGHT_LABELS = {
    "overcast": "阴天/多云柔和漫射光",
    "sunny_soft": "晴天温和斜射日光带短影",
    "sunny_clear": "晴朗通透明亮高空昼光",
    "post_rain": "雨后湿润微暗路面天光",
    "rush_hour_dusk": "早晚高峰柔暖光带车尾灯",
}

# ---------------------------------------------------------------- 7 大道路场景群与 6 大拥堵形态
SCENE_GROUPS = ("S1", "S2", "S3", "S4", "S5", "S6", "S7")
SCENE_LABELS = {
    "S1": "S1·城市公园林荫与滨水景观干道",
    "S2": "S2·城市信号灯十字/丁字路口",
    "S3": "S3·核心商圈写字楼与住宅干道",
    "S4": "S4·高架快速路与立交上下匝道",
    "S5": "S5·高速公路主线与互通收费区",
    "S6": "S6·跨江跨河大桥与桥头引道",
    "S7": "S7·学校医院园区口与穿镇公路",
}

CONGESTION_TYPES = ("C1", "C2", "C3", "C4", "C5", "C6")
CONGESTION_LABELS = {
    "C1": "C1·单向潮汐分段拥堵+对向较空",
    "C2": "C2·主向中度分段缓行+对向稀疏",
    "C3": "C3·路口单侧斑马线前分段排队+对向较空",
    "C4": "C4·单向并道/匝道口局部簇状拥堵+对向较空",
    "C5": "C5·单向转弯/出口道局部排队+邻道对向较空",
    "C6": "C6·单向路口/临停短段梗阻+对向较空",
}

# 7 × 6 物理合规配额矩阵（总计严格 800 张；高架 S4、高速 S5、大桥 S6 物理隔离斑马线 C3 与街面交叉/临停 C6）
# 行合计：S1=144(18%), S2=160(20%), S3=144(18%), S4=128(16%), S5=96(12%), S6=64(8%), S7=64(8%)
# 列合计：C1=288(36%), C2=40(5%), C3=176(22%), C4=128(16%), C5=112(14%), C6=56(7%)
QUOTA_MATRIX = {
    "S1": {"C1": 56, "C2": 8,  "C3": 32, "C4": 24, "C5": 16, "C6": 8},
    "S2": {"C1": 24, "C2": 4,  "C3": 84, "C4": 0,  "C5": 28, "C6": 20},
    "S3": {"C1": 44, "C2": 8,  "C3": 40, "C4": 20, "C5": 16, "C6": 16},
    "S4": {"C1": 48, "C2": 8,  "C3": 0,  "C4": 44, "C5": 28, "C6": 0},
    "S5": {"C1": 52, "C2": 4,  "C3": 0,  "C4": 24, "C5": 16, "C6": 0},
    "S6": {"C1": 44, "C2": 4,  "C3": 0,  "C4": 16, "C5": 0,  "C6": 0},
    "S7": {"C1": 20, "C2": 4,  "C3": 20, "C4": 0,  "C5": 8,  "C6": 12},
}

# ---------------------------------------------------------------- 35 套高差异场景骨架（显式标注 asphalt / cement）
SKELETONS = {
    # S1：直接对标参考图 1、图 2（公园水岸、红褐水杉金黄银杏与常绿树冠、红色透水慢行道、现代办公楼绿化/黑色防水屋顶与空调机组、弧形连廊）
    "S1": [
        (
            "asphalt",
            "中国城市双向四车道深灰沥青景观干道及一侧暗红透水砖非机动车道与侧辅路，道路左侧为开放式城市湿地公园、蜿蜒灰色步道、浅绿池塘水面及红褐色秋叶水杉与金黄梧桐树冠，右侧为成片红黄绿交织的树林与带黑色防水平屋顶和白色通风机组的办公院落",
        ),
        (
            "asphalt",
            "中国城市公园旁双向四车道灰色沥青主干道，道路左侧紧邻几何折线园路广场、红褐色水杉林带、金黄落叶乔木与窄河道水岸，右侧为现代商务园区建筑群，可见绿色草坪平屋顶、白色中央空调冷却管道机组、弧形空中连廊天窗与铺装前广场",
        ),
        (
            "asphalt",
            "中国南方城市滨湖双向六车道沥青林荫大道，中央设细窄双黄线，道路一侧为湖畔木栈道、修剪整洁的草坪与浓密香樟树冠，另一侧为科技园区浅灰玻璃采光顶办公楼、带白色通风设备的平屋顶与内部环形车道",
        ),
        (
            "asphalt",
            "中国城市晚秋双向四车道沥青干道与路侧辅道，两侧行道树呈金黄银杏与橙红枫香树冠，左侧连着社区街头绿地公园、灰石铺装广场与景观浅水池，右侧连着围墙院落、深灰平顶公建屋面及地面划线小停车场",
        ),
        (
            "asphalt",
            "中国城市沿河景观双向四车道沥青大道，一侧紧靠石砌河岸护栏、平静翠绿内河水面与沿岸红褐水杉林步道，另一侧为现代文化中心与写字楼裙房错落平屋顶、灰色花岗岩外广场与整齐树池",
        ),
    ],
    # S2：直接对标参考图 2 路口斑马线 + 多元城市十字/丁字交叉口
    "S2": [
        (
            "asphalt",
            "中国城市大型信号灯十字交叉口深灰沥青路面，四向均为双向四至六车道并施划清晰白色斑马线、停止线与直行左转导向箭头，路口一侧紧邻秋色公园绿地与金黄行道树冠，另一侧为现代商业综合体裙房屋顶与街角铺装广场",
        ),
        (
            "asphalt",
            "中国老城区主次干道交汇信号灯十字路口灰黑旧沥青路面，四角设有灰砖人行道、浅黄盲道、白色悬臂信号灯横杆与茂密梧桐树冠，街角两侧分布多层居民楼平屋顶与沿街商铺屋檐",
        ),
        (
            "asphalt",
            "中国现代城区宽阔渠化十字路口沥青路面，四角带三角形交通导流安全岛、白色人行横道斑马线与中央白色金属隔离护栏，周边环绕高层写字楼裙房绿化屋顶、公交港湾站台与规整绿化带",
        ),
        (
            "asphalt",
            "中国城市主干道与园区支路交汇的信号灯丁字路口沥青路面，主路施划双黄线、停止线与平行白色斑马线，路口一侧为带弧形连廊的现代办公楼群屋顶，另一侧为林荫步道与绿化草坪",
        ),
        (
            "asphalt",
            "中国城市双主干道正交信号灯十字路口灰暗沥青路面，中央设有窄绿化分隔岛与左转待转区虚线，四角可见地铁出入口玻璃顶棚、灰白花岗岩人行广场、行道树池与商业楼宇屋面",
        ),
        (
            "cement",
            "中国南方城镇老街区双向四车道旧水泥混凝土板十字交叉口，浅灰水泥板面带规整细直伸缩缝并施划白色斑马线与停止线，四角连着骑楼商铺平屋顶、灰砖人行道与浓密榕树树冠",
        ),
    ],
    # S3：城市核心商圈写字楼与高密度居住街区主次干道
    "S3": [
        (
            "asphalt",
            "中国城市核心商务区双向六车道深灰沥青主干道，中央设白色金属分隔护栏，两侧带红色非机动车道与灰色人行道，路旁分布现代写字楼玻璃与灰铝板裙房屋顶、下沉广场步道与整齐银杏行道树",
        ),
        (
            "asphalt",
            "中国成熟居住区双向四车道沥青次干道，中央施划双黄实线，两侧行道树冠浓密并设有港湾式公交站台与路侧自行车停放区，周边为成排六层老住宅灰白平屋顶、太阳能热水器与小区院落绿树",
        ),
        (
            "asphalt",
            "中国城市双向六车道中央绿化带沥青大道，道路正中为修剪整齐的冬青灌木与乔木分隔带，两侧辅以机非隔离绿篱，路外侧紧邻大型购物中心平屋顶冷却塔机组、户外商业广场与地面车位",
        ),
        (
            "asphalt",
            "中国老城区生活街区双向四车道灰旧沥青干道，两侧紧挨浅灰人行道铺装、街头口袋绿地与人行过街天桥桥面横跨道路上方，周边为深灰防水卷材平顶居民楼、红瓦坡屋顶与院落树木",
        ),
        (
            "asphalt",
            "中国城市新区双向八车道宽阔沥青主干道，车道分界线笔直规整，两侧配有宽幅生态绿化带、红色慢行绿道与现代科技产业园连片平屋顶厂办楼宇",
        ),
    ],
    # S4：城市高架快速路、立交桥面与上下匝道咽喉（全程无斑马线、无行人非机动车）
    "S4": [
        (
            "asphalt",
            "中国城市双向六车道高架快速路深灰沥青桥面，高架中央为灰色混凝土防撞隔离墩，两侧边缘设深灰金属隔音屏与混凝土防撞护墙，高架桥面外下方低处可见城市地面街道树冠与多层建筑屋顶",
        ),
        (
            "asphalt",
            "中国城市快速路主线与上桥匝道汇合咽喉段沥青桥面，主线单幅三车道与右侧斜向爬升汇入的单车道匝道在白色V形导流线鼻端交汇，高架两侧以外展布城市绿地树林与办公楼平屋顶",
        ),
        (
            "asphalt",
            "中国城市多层互通立交弧形高架桥面与分流主线深灰沥青路面，灰色混凝土护墙勾勒出平缓优美的桥梁线形，桥下及周边可见大片城市公园绿树冠、地面辅路与现代楼宇屋面",
        ),
        (
            "asphalt",
            "中国城市快速路下桥接地出口与地面主辅路衔接咽喉段沥青路面，高架引桥斜坡两侧带灰白混凝土挡墙，与地面辅道在混凝土隔离墩末端并道，两侧紧邻行道树带与园区建筑屋顶",
        ),
        (
            "asphalt",
            "中国城市内环单幅四车道高架桥长直段深灰沥青路面，桥面伸缩缝细直规整，外侧设半透明隔音屏框架与路灯杆，桥面两侧下方为密集的居民区平屋顶与街头绿荫",
        ),
    ],
    # S5：高速公路主线、互通分流区与收费广场前（严格隔离斑马线、非机动车与行人）
    "S5": [
        (
            "asphalt",
            "中国双向六车道高速公路深灰沥青主线段，道路中央为波形钢护栏与修剪规整的绿篱防眩带，两侧配有白色实线分隔的硬路肩应急车道，路外为人工植草护坡与浓密丘陵林木",
        ),
        (
            "asphalt",
            "中国高速公路互通立交分流与合流区深灰沥青路面，主线三车道旁侧衔接一条带白色V形斜纹导流区的互通匝道，分流鼻端置有黄黑防撞桶，公路两侧为开阔秋色林地与草坡",
        ),
        (
            "cement",
            "中国高速公路收费站广场前渐宽引道浅灰水泥混凝土板块路面，多条车道向收费大棚前方扇形展开，水泥板面伸缩缝笔直规整，一侧可见收费站白色钢结构顶棚边缘，外围环绕护坡绿林",
        ),
        (
            "asphalt",
            "中国山区双向四车道高速公路进出隧道洞口前引道深灰沥青路面，中央为灰色混凝土隔离护墙，一侧可见隧道洞门端墙与分级护坡，两侧山坡覆满常绿与金黄混交林冠",
        ),
        (
            "asphalt",
            "中国城郊双向八车道干线高速公路深灰沥青路段，中央隔离带种植低矮圆柏，两侧应急车道笔直清晰，护栏外侧分布成片农田绿地、灌溉沟渠与防护林带",
        ),
    ],
    # S6：跨江跨河大桥桥面与桥头引道瓶颈
    "S6": [
        (
            "asphalt",
            "中国城市跨江大桥双向六车道深灰沥青桥面段，中央设白色金属或混凝土隔离护栏，桥面两侧防撞栏杆外为开阔平静的灰绿色江河水面与桥墩分水尖，水波纹理细腻真实",
        ),
        (
            "asphalt",
            "中国城市跨河大桥桥头引道与滨河道路汇合咽喉段沥青路面，多条引道在此收束上桥，画面一侧为青灰内河水面与石砌驳岸滨河绿道树冠，另一侧为沿河办公楼与住宅平屋顶",
        ),
        (
            "asphalt",
            "中国现代双向四车道城市景观拱桥或斜拉桥桥面沥青主路，桥面两侧设有彩色铺装慢行边道与灰白钢结构护栏，栏杆外两侧均为自然流动的河道水体与近岸湿地水杉树冠",
        ),
        (
            "cement",
            "中国城郊跨河公路大桥旧水泥混凝土板块桥面与桥头衔接段，浅灰水泥桥面带横向钢制伸缩缝，两侧混凝土桥栏外为河滩草洲、灰绿河水与岸边杨树林冠",
        ),
    ],
    # S7：学校医院商圈出入口、产业园区通勤口与国省道穿镇段
    "S7": [
        (
            "asphalt",
            "中国城市大型中小学或三甲医院大门外双向四车道深灰沥青道路，路侧连着单位院墙出入口通道闸机、灰砖人行道、金属隔离护栏与浓密行道树冠，院内可见教学楼或门诊楼平屋顶",
        ),
        (
            "asphalt",
            "中国大型科技软件园区与物流工业园主出入口外双向四车道沥青通勤干道，一侧衔接园区保安岗亭道闸与厂办大楼灰白平屋顶，另一侧为带绿化树池的园区外围林荫带与地面停车场",
        ),
        (
            "cement",
            "中国国省道穿镇路段双向四车道旧水泥混凝土板块公路，浅灰水泥路面分块规整，两侧紧邻乡镇沿街平顶商铺屋面、水泥硬化路肩与路旁高大行道树冠",
        ),
        (
            "asphalt",
            "中国城郊批发市场与交通客运枢纽外围双向四车道旧沥青集散干道，道路两侧可见蓝灰彩钢瓦市场顶棚、站前广场灰色铺装、路缘隔离栏与成排香樟树冠",
        ),
        (
            "cement",
            "中国工业开发区双向四车道水泥混凝土主干道，浅灰水泥板面伸缩缝清晰平直，道路两侧为蓝白钢结构厂房大屋面、厂区围墙绿篱与货车进出通道口",
        ),
    ],
}

# ---------------------------------------------------------------- 6 大拥堵形态与疏导对比描述（单向拥堵对向较空 + 分段非满塞 + 控车 10~22 辆）
CONGESTION_DESCS = {
    # C1：单向潮汐分段拥堵 + 对向车道宽松空旷（36%）
    ("C1", "urban"): [
        "道路呈现鲜明的单向局部拥堵、对向宽松畅通态势：中央标线一侧的同向车道在中段局部区域聚拢了约十四至二十辆缓行排队的小汽车，各车道队尾长短参差错落，队列前后两端仍留出明显的空置路面段且前后车距有紧有松；而另一侧的对向车道则比较空旷，仅有两三辆小轿车拉开数十米大间距自由行驶",
        "早晚通勤潮汐车流集中在单侧方向：该方向两条至三条车道在中前段形成约十二至十八辆汽车的分段缓行队列，车与车之间保留两至四米不等的自然跟车间距、头尾留有空阔路段；相邻的对向车道车流稀少、大片灰暗路面自然露出，仅有一两辆车平稳驶过，双向一堵一空对比鲜明",
        "仅单侧行车方向发生阶段性拥堵缓行，同向车道局部区段排有约十四至二十辆机动车，各列排队长度自然错落、队尾后方仍有留白路面；反向车道十分宽松顺畅，整段对向车道仅零星分布两三辆正常通行的汽车，两侧通行负荷差异一目了然",
    ],
    ("C1", "express"): [
        "桥面与主线呈现典型的单向局部潮汐拥堵：一幅主线行车道在中段区域聚拢了约十五至二十二辆排队缓行的汽车，各车道队列长短不一、前后两端仍留有开阔路面且应急硬路肩保持净空；中央隔离墩另一侧的对向主线则比较空旷畅通，仅有两三辆轿车保持宽裕车距快速通行",
        "单向主线出现分段压车缓行，该侧车道局部路段排有约十四至二十辆小客车与一两辆厢式车，队列有聚有散、跟车间距自然变化；而对向主线车道车流极少、大片路面空阔顺畅，仅零星两三辆车驶过，双向疏密反差强烈",
    ],

    # C2：主向中度分段缓行 + 对向车道稀疏正常流（5%，彻底取消双向全车道满塞）
    ("C2", "urban"): [
        "双向车流呈现一侧偏堵、另一侧稀疏的自然高峰路况：主通行方向在中段区域分布着约十五至二十二辆分段跟车缓行的汽车，各车道队尾参差错落并留出两至五米自然车距与头尾空段；对向车道则明显宽松许多，仅有四五辆小汽车拉开二三十米大间距正常顺畅通行",
        "道路一侧方向多条车道出现中度局部压车，约十四至二十辆小汽车在路段中部聚成两三小段有松有紧的缓行队列，侧边辅道与队列首尾保持宽松留白；对向车道较为顺畅空阔，仅零星行驶着三四辆间距宽裕的家用轿车",
    ],
    ("C2", "express"): [
        "主线一侧方向的行车道处于中度分段缓行状态，约十六至二十二辆汽车在桥面中段排成错落缓行车流、前后留有自然安全车距与头尾空置路段，最外侧应急硬路肩保持净空；另一侧对向主线明显宽松顺畅，仅有四五辆小客车拉开大间距平稳驶过",
    ],

    # C3：路口单侧进口斑马线前分段积压 + 对向车道比较空（22%）
    ("C3", "urban"): [
        "在白色人行横道斑马线与横向停止线后方，仅单侧进口方向发生红灯分段排队积压：进口车道内约十二至十八辆汽车自停止线向后排成两三列长短参差错落的等候队列，车队在路段中后部便自然收尾、后方仍留出一段空置路面；而中央双黄线另一侧的对向车道与斑马线前方则比较空旷，仅有两三辆小车宽松驶离",
        "信号灯路口呈现单侧进口拥堵、对向宽松的态势：一侧进口导向车道在停止线前聚拢了约十四至二十辆等候放行的小汽车，各车道排队长度不一、队尾后方留有大段空路；相邻的对向出口车道与横向交汇车道车流稀少、大片路面清爽顺畅，仅有一两辆车平稳通过",
        "临近斑马线与停止线的单侧进口车道出现局部红灯压车，十余辆小汽车沿分道虚线在停止线后方排成参差有致的短中段队列，跟车间隙自然真实；与之相对的反向车道十分宽松空阔，仅零星两三辆轿车拉开大车距自由通行",
    ],

    # C4：单向并道/匝道汇入处局部簇状拥堵 + 上下游渐疏且对向车道较空（16%）
    ("C4", "urban"): [
        "单侧路段的辅道与主干道并道合流口形成局部瓶颈拥堵：一侧辅道与主路合流咽喉附近聚拢了约十二至十八辆交替缓行并线的汽车，其中两辆并线车呈自然微斜切入角度，而合流口下游与上游远端车距很快拉开留空；中央标线另一侧的对向车道则比较空旷顺畅，仅有两三辆小车自由驶过",
        "单侧方向由多车道收窄并道处引发局部簇状缓行：仅在收窄咽喉前后一段区域内积压了约十四至二十辆缓慢合流的小汽车，队列首尾以外路段保持宽松；中央线另一侧的对向车道车流稀疏、路面开阔通畅，仅见一两辆车平稳通行",
    ],
    ("C4", "express"): [
        "互通匝道汇入主线的白色V形导流线鼻端形成单向局部合流拥堵：仅在导流线交汇咽喉附近及上游短段内聚拢了约十四至二十辆交替并入的缓行汽车，合流点下游车道迅速疏解拉开大间距；中央护墩另一侧的对向主线车道则比较空旷，仅有两三辆小车宽距快速驶过",
        "快速路单侧主辅道合流咽喉处出现局部簇状压车：十余辆汽车在并道口附近减速汇聚排成参差队列，咽喉前后两端仍留有明显空阔桥面；隔离墩另一侧的对向主线车流稀少、通行十分顺畅",
    ],

    # C5：单向转弯/出口专用道局部排队 + 同向邻道与对向车道较空（14%）
    ("C5", "urban"): [
        "单侧方向的左转或掉头专用车道发生局部排队拥堵：靠中央标线的一至两条转向车道内，在接近路口一段区域排有约十至十六辆等候转向的汽车，队尾在路段中途自然收束留空；同方向外侧直行车道仅有三四辆车顺畅行驶，而对向车道更是比较空旷、仅有一两辆小车疏朗驶过",
        "单侧转向与进出园区专用车道出现中短段拖尾压车：该专用车道局部排起约十二至十六辆缓行小汽车，紧邻的同向直行主车道与中央线另一侧的对向车道均相当宽松顺畅，仅有零星三四辆汽车拉开大间距正常通行",
    ],
    ("C5", "express"): [
        "单侧主线的下匝道出口专用车道发生局部排队缓行：最右侧出口车道及减速匝道口附近排有约十二至十八辆准备驶离的汽车，队列在中段自然收尾而非占满整条主线；同向左侧直行快车道与隔离墩另一侧的对向主线均比较空旷畅通，仅有三四辆车宽距快速驶过",
        "通往出口分流鼻端的外侧车道局部积压了十余辆排队下桥下高速的车辆，形成一段长短适中的单侧缓行队列；同侧内侧快车道以及对向全部主线车道路面开阔宽松，仅零星两三辆车平稳通行",
    ],

    # C6：单向路口局部滞留或路侧临停诱发短段梗阻 + 下游与对向车道较空（7%）
    ("C6", "intersection"): [
        "交叉口单侧流向发生局部车尾滞留缓行：两三辆转弯与直行汽车在路口边缘缓慢交错通过，连带后方单侧进口道在停止线附近短距离积压了约十二至十八辆参差排队的等候车辆，而路口另一侧对向车道与右转边道保持空阔顺畅、仅有两三辆车通行",
        "信号灯交叉口单侧方向出现短段回溢缓行，路口内两三辆转向轿车减速礼让，使单侧进口车道局部排起十余辆有松有紧的等候小汽车，队列后方仍留有空置路段，对向与横向出口车道车流稀疏宽松",
    ],
    ("C6", "curbside"): [
        "单侧最外侧车道边因两三辆临时停靠上下客的轿车与公交车占道，诱发该方向局部短段梗阻：仅在临停点后方一段距离内积压了约十二至十八辆微斜变道绕行与跟车缓行的汽车，梗阻点前方下游很快恢复开阔顺畅，且中央线另一侧的对向车道比较空旷、仅有两三辆车自由驶过",
        "出入口路侧两三辆临停接送小车使单侧通行断面局部收窄，仅在瓶颈后方中短段内聚拢了十余辆减速排队绕行的小汽车，瓶颈上下游远端及对向全部车道均保持宽松通畅、仅零星两三辆车正常行驶",
    ],
}

# ---------------------------------------------------------------- 真实中国车流车型配色与 1:1 高空物理尺度池
VEHICLE_COMPOSITIONS = {
    "urban": [
        "排队车流呈现真实中国城市机动车构成：八成以上为白色、黑色、深灰与银灰色日常家用轿车和SUV，零星穿插一两辆暗红色小轿车、浅蓝色新能源轿车及一辆长方形白色或蓝色城市公交大巴；单辆小车车顶宽仅占单条车道宽度的六成左右，深色全景天窗与前后挡风玻璃细节清晰",
        "路面车流以白色、炭黑、铁灰与银色普通乘用车为主体，队列中自然混入一两辆双色出租车、白色轻型厢式配送车与深红家用车；所有车辆尺寸比例严格一致，单车车长约四点五米，顺着各自车道中心线规整排列",
        "高空俯视下的车队主要由白、黑、灰、银四色私家轿车与城市SUV组成，偶见一辆公交车与一两辆蓝色或酒红色小轿车点缀其间，路侧红色或灰色非机动车道上另有几辆微小的电动自行车顺向通行作为1比1真实比例参照",
        "车流色彩克制写实，绝大部分为白色、深灰、黑色与银色家用小汽车，车顶深色天窗玻璃、前机舱盖与后风挡轮廓分明，队列中偶见一辆白色面包车和一辆城市公交车，单车尺度小巧真实、与三点五米标准车道宽度精准匹配",
    ],
    "express": [
        "排队车流符合真实中国快速路与高速车型比例：以白色、黑色、深灰和银灰色家用轿车与SUV为主力，队列中自然穿插一两辆白色厢式货车、深蓝卡车或大客车；小轿车与大型货车保持真实的长度与宽度比例，车顶轮廓清晰规整",
        "高空俯视下的车流八成以上为白、黑、银、深灰色乘用车，间或夹杂一两辆带白色或灰蓝色长方车厢的厢式货车；每辆小汽车仅占单条车道宽度的六成左右，车身全部顺沿车道线方向规整排列，比例严谨真实",
        "主线车流主要由白色、黑色、深灰与银灰色小客车构成，零星点缀一两辆暗红色SUV及一两辆中型厢式运输车，各车车顶玻璃天窗与车厢顶板边缘干净分明，与车道分界虚线及护栏尺度完全吻合",
    ],
}

# ---------------------------------------------------------------- 路面标线与周边真实微肌理（按材质严格分池）
ROAD_DETAILS = {
    "asphalt": [
        "深灰微旧沥青路面上施划笔直清晰的白色车道分道虚线、边缘实线或中央双黄线，路缘可见细微排水篦子、街边路灯杆顶端与真实日常使用痕迹",
        "常规灰黑色城市沥青路面平整自然，车道标线与导向箭头排布规整，路侧树冠枝叶、人行道铺装缝隙与周边屋顶空调风管细节细腻写实",
        "略带岁月风化灰调的沥青路面上各条白色分道线平行舒展，路旁绿植层次、护栏线条及邻近建筑屋面的女儿墙与设备细节清晰自然",
    ],
    "cement": [
        "浅灰微旧水泥混凝土板块路面上分布规整笔直的纵横板块伸缩缝，白色车道标线与黄色分界线平直清晰，路侧排水沟、树冠与建筑屋面肌理自然真实",
        "风化浅灰水泥混凝土路面质感平实均匀，板块接缝细直工整，路面标线与两侧人行路肩、行道树及周边平顶建筑细节协调统一",
    ],
}


# ---------------------------------------------------------------- 确定性配额分配与多维平滑交错引擎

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


def _light_slots(tag):
    """按 LIGHT_QUOTAS 精确分配 800 个光影槽位，组内子文案均匀切分。"""
    by_group = {}
    for l_type, l_text in LIGHTS:
        by_group.setdefault(l_type, []).append(l_text)
    slots = []
    for l_type in LIGHT_GROUPS:
        q = LIGHT_QUOTAS[l_type]
        texts = _uniform_slots(f"{tag}:{l_type}", by_group[l_type], q)
        for t in texts:
            slots.append((l_type, t))
    indices = sorted(range(len(slots)), key=lambda i: _hash01(f"{tag}:shuf:{i}"))
    return [slots[i] for i in indices]


def _congestion_pool(scene_group, c_type):
    is_exp = scene_group in ("S4", "S5", "S6")
    if c_type in ("C1", "C2", "C4", "C5"):
        return CONGESTION_DESCS[(c_type, "express" if is_exp else "urban")]
    if c_type == "C3":
        return CONGESTION_DESCS[("C3", "urban")]
    if c_type == "C6":
        if scene_group == "S2":
            return CONGESTION_DESCS[("C6", "intersection")]
        return CONGESTION_DESCS[("C6", "curbside")]
    raise KeyError((scene_group, c_type))


def _orientation_pool(scene_group, c_type):
    if scene_group == "S2":
        return ORIENTATIONS["intersection"]
    if c_type == "C4":
        return ORIENTATIONS["merge"]
    return ORIENTATIONS["corridor"]


def _vehicle_pool(scene_group):
    if scene_group in ("S4", "S5"):
        return VEHICLE_COMPOSITIONS["express"]
    return VEHICLE_COMPOSITIONS["urban"]


def _interleave_records(tag, records, axes):
    """多维联合赤字贪心平滑交错，确保前 SMALL_COUNT（20 张）严格覆盖全部维度且无同景连拍感。"""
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
                unseen = 3.2 if cur == 0 else 0.0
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


def _assemble_prompt(view_text, alt, orient, skeleton, cong_desc, veh_desc, road_detail, light_text):
    return (
        f"{view_text}，{alt}，{orient}。"
        f"{skeleton}。"
        f"{cong_desc}。"
        f"{veh_desc}，{road_detail}。"
        f"{light_text}，{PHOTO_TAIL}。"
    )


def _build_all_items():
    total = COUNTS["traffic_congestion"]
    global_views = _weighted_slots("tc_v1_view", VIEWS, total)
    global_lights = _light_slots("tc_v1_light")

    base_records = []
    for s in SCENE_GROUPS:
        s_total = sum(QUOTA_MATRIX[s].values())
        s_skels = _uniform_slots(f"tc_v1_{s}_skel", SKELETONS[s], s_total)
        s_vehs = _uniform_slots(f"tc_v1_{s}_veh", _vehicle_pool(s), s_total)
        cursor = 0
        for c in CONGESTION_TYPES:
            q = QUOTA_MATRIX[s][c]
            if q <= 0:
                continue
            c_descs = _uniform_slots(f"tc_v1_{s}_{c}_desc", _congestion_pool(s, c), q)
            c_orients = _uniform_slots(f"tc_v1_{s}_{c}_ori", _orientation_pool(s, c), q)
            for i in range(q):
                surf, skel_text = s_skels[cursor]
                base_records.append({
                    "scene_group": s,
                    "congestion_type": c,
                    "surface": surf,
                    "skeleton": skel_text,
                    "cong_desc": c_descs[i],
                    "orient": c_orients[i],
                    "veh_desc": s_vehs[cursor],
                })
                cursor += 1

    base_records = _interleave_records(
        "tc_v1_stage1",
        base_records,
        axes={"scene_group": 2.3, "congestion_type": 2.3, "surface": 1.6},
    )

    for idx, rec in enumerate(base_records):
        v_type, v_text, _ = global_views[idx]
        l_type, l_text = global_lights[idx]
        rec["view_type"] = v_type
        rec["view_text"] = v_text
        rec["light_type"] = l_type
        rec["light_text"] = l_text

    surf_groups = {}
    view_groups = {}
    for idx, rec in enumerate(base_records):
        surf_groups.setdefault(rec["surface"], []).append(idx)
        view_groups.setdefault(rec["view_type"], []).append(idx)

    for surf, idxs in surf_groups.items():
        details = _uniform_slots(f"tc_v1_rd_{surf}", ROAD_DETAILS[surf], len(idxs))
        for i, d in zip(idxs, details):
            base_records[i]["road_detail"] = d
    for v_type, idxs in view_groups.items():
        alts = _uniform_slots(f"tc_v1_alt_{v_type}", ALTITUDES_BY_VIEW[v_type], len(idxs))
        for i, a in zip(idxs, alts):
            base_records[i]["alt"] = a

    ordered = _interleave_records(
        "tc_v1_stage2",
        base_records,
        axes={
            "scene_group": 2.5,
            "congestion_type": 2.4,
            "view_type": 1.8,
            "light_type": 1.9,
            "surface": 1.5,
        },
    )

    items = []
    seen = set()
    for rec in ordered:
        s = rec["scene_group"]
        c = rec["congestion_type"]
        surf = rec["surface"]
        v_type = rec["view_type"]
        alt = rec["alt"]
        orient = rec["orient"]
        veh_desc = rec["veh_desc"]
        road_detail = rec["road_detail"]

        prompt = _assemble_prompt(
            rec["view_text"], alt, orient, rec["skeleton"],
            rec["cong_desc"], veh_desc, road_detail, rec["light_text"],
        )
        if prompt in seen:
            found = False
            for alt_try in ALTITUDES_BY_VIEW[v_type]:
                for ori_try in _orientation_pool(s, c):
                    for veh_try in _vehicle_pool(s):
                        for rd_try in ROAD_DETAILS[surf]:
                            cand = _assemble_prompt(
                                rec["view_text"], alt_try, ori_try, rec["skeleton"],
                                rec["cong_desc"], veh_try, rd_try, rec["light_text"],
                            )
                            if cand not in seen:
                                alt, orient, veh_desc, road_detail, prompt = (
                                    alt_try, ori_try, veh_try, rd_try, cand
                                )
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
            "task": "traffic_congestion",
            "scene_group": s,
            "congestion_type": c,
            "surface": surf,
            "view_type": v_type,
            "light_type": rec["light_type"],
            "alt": alt,
            "prompt": prompt,
        })
    return items


ALL_ITEMS = _build_all_items()


def build_items(task="traffic_congestion", count=None):
    """返回指定数量的结构化提示词条目（含多维标签，供 --dry-run 统计与出图使用）。"""
    if task not in COUNTS:
        raise KeyError(task)
    limit = COUNTS[task] if count is None else count
    if limit <= 0:
        raise ValueError("count 必须大于 0")
    if limit > len(ALL_ITEMS):
        raise ValueError(f"{task} 仅有 {len(ALL_ITEMS)} 条独立提示词，无法生成 {limit} 张")
    return [dict(item) for item in ALL_ITEMS[:limit]]


def build_prompts(task="traffic_congestion", count=None):
    """返回指定数量的纯提示词字符串列表。"""
    return [item["prompt"] for item in build_items(task, count)]


# ---------------------------------------------------------------- 导入自检硬断言（确保 800 条唯一、配额精确、零违和串词）
_FORBIDDEN_WORDS = (
    # CFG=1 没有负向分支：严禁否定句与排除词
    "不要", "禁止出现", "排除", "没有", "无任何", "严禁", "切忌", "非CG", "无天空", "无地平线",
    # 满幅高空俯拍杜绝地平线、低空平视、广角鱼眼与飞行器入画
    "天空", "地平线", "广角", "鱼眼", "平视", "螺旋桨", "云台", "机身",
    # 杜绝参考图1中的橙色检测框与参考图2中的测试水印被写进提示词
    "标注框", "橙色框", "橘色框", "绿色框", "矩形框", "检测框", "边界框", "高亮框", "测试水印", "字幕", "UI",
    # 杜绝玩具车/彩虹车与交通事故起火撞毁串类词
    "五颜六色", "色彩斑斓", "鲜艳夺目", "玩具", "微缩",
    "追尾", "撞毁", "车祸", "起火", "浓烟", "侧翻", "碎片散落",
    # 严禁诱发“整条车道塞满”与“双向全塞车海”的夸大车量与满塞词
    "密密麻麻", "塞满", "全部蓄满", "完全占满", "绵延贯通整个画面", "从画面一端到另一端", "延伸出画面", "贯通至画面边缘",
    "密集车", "密集排", "三十五", "四十", "四十五", "五十", "五十五", "六十", "七十", "七十五", "八十", "数十辆",
)
_CONGESTION_ANCHORS = ("拥堵", "排队", "缓行", "压车", "积压")
_ASYMMETRY_ANCHORS = ("空旷", "宽松", "稀疏", "稀少", "空阔")
_DRONE_ANCHORS = ("无人机高空", "俯角")

_expected_total = COUNTS["traffic_congestion"]
if sum(sum(row.values()) for row in QUOTA_MATRIX.values()) != _expected_total:
    raise ValueError(f"QUOTA_MATRIX 合计不等于 {_expected_total}")
if len(ALL_ITEMS) != _expected_total or len({x["prompt"] for x in ALL_ITEMS}) != _expected_total:
    raise ValueError(f"traffic_congestion: 提示词数量或唯一性不满足 {_expected_total}")

_expected_scenes = {"S1": 144, "S2": 160, "S3": 144, "S4": 128, "S5": 96, "S6": 64, "S7": 64}
for _sk, _sv in _expected_scenes.items():
    _n = sum(1 for x in ALL_ITEMS if x["scene_group"] == _sk)
    if _n != _sv:
        raise ValueError(f"场景 {_sk} 配额异常：预期 {_sv}，实际 {_n}")

_expected_congs = {"C1": 288, "C2": 40, "C3": 176, "C4": 128, "C5": 112, "C6": 56}
for _ck, _cv in _expected_congs.items():
    _n = sum(1 for x in ALL_ITEMS if x["congestion_type"] == _ck)
    if _n != _cv:
        raise ValueError(f"拥堵形态 {_ck} 配额异常：预期 {_cv}，实际 {_n}")

_expected_views = {"near_vertical": 360, "steep_oblique": 280, "wide_corridor": 160}
for _vk, _vv in _expected_views.items():
    _n = sum(1 for x in ALL_ITEMS if x["view_type"] == _vk)
    if _n != _vv:
        raise ValueError(f"视角 {_vk} 配额异常：预期 {_vv}，实际 {_n}")

for _lk, _lv in LIGHT_QUOTAS.items():
    _n = sum(1 for x in ALL_ITEMS if x["light_type"] == _lk)
    if _n != _lv:
        raise ValueError(f"光影 {_lk} 配额异常：预期 {_lv}，实际 {_n}")

_small_slice = ALL_ITEMS[:SMALL_COUNT]
for _key, _expected_set, _name in (
    ("scene_group", set(SCENE_GROUPS), "场景群"),
    ("congestion_type", set(CONGESTION_TYPES), "拥堵形态"),
    ("view_type", set(VIEW_GROUPS), "高空俯拍视角"),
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
    if not all(k in _p for k in _DRONE_ANCHORS):
        raise ValueError(f"第 {_idx} 条缺少高空无人机俯角锚点")
    if not any(k in _p for k in _CONGESTION_ANCHORS):
        raise ValueError(f"第 {_idx} 条缺少交通拥堵排队锚点词")
    if not any(k in _p for k in _ASYMMETRY_ANCHORS):
        raise ValueError(f"第 {_idx} 条缺少对向/邻道宽松留白对比词")
    if _item["surface"] == "cement":
        for _bad_m in ("沥青", "柏油"):
            if _bad_m in _p:
                raise ValueError(f"第 {_idx} 条水泥路混入沥青词「{_bad_m}」")
    if _item["scene_group"] in ("S4", "S5"):
        for _bad_hw in ("斑马线", "人行横道", "电动自行车", "公交站台", "盲道"):
            if _bad_hw in _p:
                raise ValueError(f"第 {_idx} 条高架/高速场景混入违和词「{_bad_hw}」")
    for _bad in _FORBIDDEN_WORDS:
        if _bad in _p:
            raise ValueError(f"第 {_idx} 条混入禁用词「{_bad}」")
