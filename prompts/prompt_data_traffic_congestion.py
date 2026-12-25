# -*- coding: utf-8 -*-
"""交通拥堵检测（800 张纯正样本）高空无人机俯拍文生图提示词库 v2（克制车量 + 单向/局部车道非对称拥堵版）。

设计依据：《交通拥堵提示词设计.md》（v2），针对 v1 试跑反馈（“车太多不太真实、所有车道全都塞满拥堵”）做系统性根因重构：
  1. **彻底废除“双向全车道塞满 50~80 辆车”模式，92% 锁定「单向拥堵对向空」或「同向多车道仅部分车道拥堵」**：
     - 第一大类（44.0%，352 张）—— **一个方向拥堵、另一个方向空旷畅通**：
       * `C1` 单向潮汐排队 + 对向全部车道大面积空旷（208 张，26.0%）；
       * `C2` 路口单侧进口道红灯排队 + 对向出口与横向车道空旷（144 张，18.0%）；
     - 第二大类（48.0%，384 张）—— **同一方向多车道中仅部分（1~2 条）车道拥堵、同向其余车道与对向车道畅通**：
       * `C3` 同向多车道仅单条左转/掉头道排队 + 相邻直行车道与对向车道空旷（144 张，18.0%）；
       * `C4` 同向多车道仅最右侧出口/下匝道/转入道排队 + 左侧主车道与对向车道空旷（128 张，16.0%）；
       * `C5` 匝道合流或路侧临停缩窄致同向外侧 1~2 条车道局部排队 + 内侧车道与对向车道畅通（112 张，14.0%）；
     - 第三大类（8.0%，64 张）—— **主向双车道中度缓行 + 边道与对向疏朗留白**（`C6`，整幅仅 16~24 辆车，绝不全车道塞满）。
  2. **大幅压减单幅车辆总数至真实区间（10~24 辆）并清剿全局“车海放大词”**：
     - 清除 v1 中分布在视角、光影、车型段里的全局铺车触发词（`密集排队车流`、`密集车阵`、`密集车顶`、`密密麻麻`、`塞满`、
       `全被填满`、`所有机动车道`、`五十至八十辆`、`数十辆` 等，全部列入 `_FORBIDDEN_WORDS` 导入硬断言拦截）；
     - 显式描写 **空旷车道大面积裸露的深灰沥青/浅灰水泥路面与清晰白色分道虚线**（道路半幅至三分之二以上车道保持空旷留白，
       畅通侧仅零星 1~3 辆车拉开大间距行驶），让模型有明确的正向“空路面”视觉目标可画，拥堵队列内部亦保留 1.5~3.5 米自然跟车间距。
  3. **优化高空航拍高度至 65~115m 黄金视场 + 延续 7 大场景群、3 类满幅俯拍视角与真实中国车流配色**：
     - 75~120 米可见路段长度下，10~22 辆车即可在局部车道构成清晰真实的排队态势，车顶天窗、挡风玻璃与空置车道标线层次分明。
"""

from hashlib import sha256

TASK_NAMES = {
    "traffic_congestion": "交通拥堵检测",
}
TASKS = list(TASK_NAMES)

COUNTS = {
    "traffic_congestion": 800,
}
SMALL_COUNT = 20  # --small 试跑张数（全覆盖 7 场景 × 6 非对称/局部拥堵形态 × 3 高空俯拍视角 × 5 光影 × 双材质）

# ---------------------------------------------------------------- 固定实拍尾段（纯正向，低饱和日常交通巡检航拍质感）
PHOTO_TAIL = (
    "真实无人机高空交通巡检航拍实拍照片，低饱和自然克制的城市航拍成像色调，"
    "车顶玻璃天窗、空置车道标线与周边建筑园林肌理细节丰富真实，光学质感自然柔和，画面干净无水印"
)

# ---------------------------------------------------------------- 3 大高空无人机俯拍视角（中性描述视野，绝不在此处写“密集排队”以免全局铺满车辆）
VIEWS = [
    (
        "near_vertical",
        "无人机高空正射垂直俯拍巡检，俯角约88度，中焦航拍镜头正垂直向下俯瞰道路走廊与两侧街区环境，"
        "道路两侧边线平直规整、路面各条车道分界线与车辆正俯视车顶轮廓清晰分明，整幅画幅四周从顶边到底边完全被路面、建筑屋顶与绿地树冠填满",
        23,
    ),
    (
        "near_vertical",
        "无人机高空近垂直俯拍，俯角约84度，标准航拍镜头近似正射向下拍摄道路断面与两侧相邻地块，"
        "各条平行车道的排队区与空旷畅通路面形成清晰平面对比，整幅画幅完全被地表道路、树冠与建筑屋面铺满",
        22,
    ),
    (
        "steep_oblique",
        "无人机高空大倾角陡斜俯拍巡检，俯角约75度，中焦航拍镜头从高空斜向下俯瞰道路走廊与周边街景，"
        "既清晰展现不同车道之间的车流疏密差异，又带出路侧建筑屋顶女儿墙与树冠的立体层次，整幅画幅四周完全被地面与屋顶实景填满",
        18,
    ),
    (
        "steep_oblique",
        "无人机高空陡俯拍，俯角约70度，标准航拍镜头从道路侧上方高空陡斜下瞰局部排队车道、相邻空旷车道与沿线环境，"
        "车辆顶面与前挡风玻璃朝向清晰可辨、车道纵深感自然平实，整幅画幅从上到下完全被道路、绿化带与周边建筑屋面铺满",
        17,
    ),
    (
        "wide_corridor",
        "无人机高空广域路网鸟瞰巡检，俯角约82度，航拍镜头从高空俯瞰道路走廊、上下游路段及周边连片地块，"
        "直观呈现局部拥堵排队车道与相邻空阔畅通车道的交通疏导对比关系，整幅画幅四周完全被地面路网、园林绿植与建筑群屋顶填满",
        10,
    ),
    (
        "wide_corridor",
        "无人机高空大视场交通态势俯拍，俯角约78度，镜头高空俯瞰路段局部缓行节点、前后延伸车道及两侧街区环境，"
        "路网车道疏密分布与单车车顶几何轮廓兼顾清晰，整幅画幅完全被地表街区、道路与绿化铺满",
        10,
    ),
]

VIEW_GROUPS = ("near_vertical", "steep_oblique", "wide_corridor")
VIEW_LABELS = {
    "near_vertical": "V1·高空正射垂直俯拍(84°~90°)",
    "steep_oblique": "V2·高空陡斜大倾角俯拍(68°~78°)",
    "wide_corridor": "V3·高空广域路网鸟瞰(76°~86°)",
}

# 65~115m 黄金高空视场：可见路段约 75~120m 长，10~22 辆车即可真实呈现局部排队且不显蚁群拥挤
ALTITUDES_BY_VIEW = {
    "near_vertical": [
        "飞行高度离地约70米",
        "飞行高度离地约80米",
        "飞行高度离地约90米",
        "飞行高度离地约100米",
    ],
    "steep_oblique": [
        "飞行高度离地约65米",
        "飞行高度离地约75米",
        "飞行高度离地约85米",
        "飞行高度离地约95米",
    ],
    "wide_corridor": [
        "飞行高度离地约90米",
        "飞行高度离地约100米",
        "飞行高度离地约110米",
        "飞行高度离地约115米",
    ],
}

# 道路在画幅中的走向与构图（道路占画幅 25%~40%，两侧留足真实园林与屋顶环境）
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
        "主干道纵向贯穿画面上下边缘，一侧紧邻的辅路或匝道以平缓夹角斜向汇入主路外侧车道，两侧完整呈现绿化隔离带、园区屋顶或水岸林地",
        "高架或高速主线沿画幅纵向微斜延伸，右侧一条匝道与主线最外侧车道平滑衔接，画面两侧带出防撞护墙外的城市屋顶或边坡林木",
        "多车道道路沿画面纵向延伸并在中段衔接辅道并道口，局部缓行段与相邻空旷畅通车道同框呈现，两侧铺满真实地表环境",
    ],
}

# ---------------------------------------------------------------- 5 大光影与天气（中性光线描述，零“密集车流”触发词）
LIGHTS = [
    (
        "overcast",
        "阴天均匀柔和漫射自然光，云层漫射使开阔路面与两侧屋顶、树冠明暗过渡平缓细腻，每辆汽车底盘下方均带紧贴车身的自然深色接触暗影",
    ),
    (
        "overcast",
        "多云天气平实柔和昼光，光线均匀无刺眼硬影，空置路面、车道分界线、车顶天窗玻璃与周边秋叶绿植呈现自然低饱和真实质感",
    ),
    (
        "sunny_soft",
        "晴天上午温和斜射自然日光，路侧乔木树冠与建筑屋顶女儿墙在地面投下清晰适度的斜向阴影，路面上车辆一侧带短促干净的车身投影",
    ),
    (
        "sunny_soft",
        "晴天午后柔和自然阳光，行道树冠在最外侧车道局部投下斑驳树影，车顶金属漆面、挡风玻璃与大面积裸露路面呈现温和真实的自然光影",
    ),
    (
        "sunny_clear",
        "晴朗日间通透明亮的高空自然昼光，地面车道标线、排队与通行车辆轮廓以及两侧园林建筑屋面细节清晰锐利，色彩平实自然",
    ),
    (
        "post_rain",
        "阵雨过后微湿深暗路面与柔和阴天漫射天光，潮湿空旷路面质感深沉稳重并映出微弱漫反射，路侧绿植树冠色泽湿润饱满",
    ),
    (
        "rush_hour_dusk",
        "早晚通勤时段傍晚或清晨柔和偏暖自然天光，环境光线平缓通透，排队缓行车道内的车辆亮起自然柔和的红色刹车尾灯，畅通车道视野开阔清晰",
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
    "rush_hour_dusk": "早晚高峰柔暖光带刹车尾灯",
}

# ---------------------------------------------------------------- 7 大道路场景群与 6 大非对称/局部车道拥堵形态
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
    "C1": "C1·单向潮汐拥堵+对向车道空旷",
    "C2": "C2·路口单向红灯排队+对向横路空旷",
    "C3": "C3·同向仅左转/掉头道拥堵+直行空旷",
    "C4": "C4·同向仅右侧出口道拥堵+主道空旷",
    "C5": "C5·并道/临停致外侧局部缓行+内侧对向空旷",
    "C6": "C6·主向双道中度缓行+边道对向疏朗",
}

# 7 × 6 物理合规配额矩阵（合计严格 800 张；C1+C2 单向拥堵对向空占 44%，C3+C4+C5 同向部分车道拥堵占 48%，C6 适度双道缓行占 8%）
# 高架 S4、高速 S5、大桥 S6 物理隔离信号灯斑马线 C2 与地面中央左转掉头道 C3（设为 0）
# 行合计：S1=144(18%), S2=160(20%), S3=144(18%), S4=128(16%), S5=96(12%), S6=64(8%), S7=64(8%)
# 列合计：C1=208(26%), C2=144(18%), C3=144(18%), C4=128(16%), C5=112(14%), C6=64(8%)
QUOTA_MATRIX = {
    "S1": {"C1": 40, "C2": 24, "C3": 28, "C4": 16, "C5": 24, "C6": 12},
    "S2": {"C1": 16, "C2": 68, "C3": 56, "C4": 12, "C5": 0,  "C6": 8},
    "S3": {"C1": 24, "C2": 36, "C3": 44, "C4": 16, "C5": 16, "C6": 8},
    "S4": {"C1": 36, "C2": 0,  "C3": 0,  "C4": 44, "C5": 36, "C6": 12},
    "S5": {"C1": 44, "C2": 0,  "C3": 0,  "C4": 24, "C5": 16, "C6": 12},
    "S6": {"C1": 36, "C2": 0,  "C3": 0,  "C4": 8,  "C5": 12, "C6": 8},
    "S7": {"C1": 12, "C2": 16, "C3": 16, "C4": 8,  "C5": 8,  "C6": 4},
}

# ---------------------------------------------------------------- 35 套高差异场景骨架（显式标注 asphalt / cement）
SKELETONS = {
    # S1：城市公园林荫与滨水景观干道（还原参考图 1、2 湿地水岸、红褐水杉金黄银杏、暗红慢行道、现代办公平屋顶与弧形连廊）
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
            "中国城市晚秋双向四车道沥青干道与路侧辅道，两侧行道树呈金黄银杏与橙红枫香树冠，左侧连着社区街头绿地公园、灰石铺装广场与景观浅水池，右侧连着围墙院落、深灰平顶公建屋面及地面划线车位",
        ),
        (
            "asphalt",
            "中国城市沿河景观双向四车道沥青大道，一侧紧靠石砌河岸护栏、平静翠绿内河水面与沿岸红褐水杉林步道，另一侧为现代文化中心与写字楼裙房错落平屋顶、灰色花岗岩外广场与整齐树池",
        ),
    ],
    # S2：城市信号灯十字/丁字路口与斑马线区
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
    # S3：城市核心商圈写字楼与居住街区主次干道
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
            "中国城市新区双向六车道宽阔沥青主干道，车道分界线笔直规整，两侧配有宽幅生态绿化带、红色慢行绿道与现代科技产业园连片平屋顶厂办楼宇",
        ),
    ],
    # S4：城市高架快速路、立交桥面与上下匝道咽喉
    "S4": [
        (
            "asphalt",
            "中国城市双向六车道高架快速路深灰沥青桥面，高架中央为灰色混凝土防撞隔离墩，两侧边缘设深灰金属隔音屏与混凝土防撞护墙，高架桥面外下方低处可见城市地面街道树冠与多层建筑屋顶",
        ),
        (
            "asphalt",
            "中国城市快速路主线与匝道衔接段沥青桥面，主线单幅三车道与右侧单车道匝道在白色V形导流线鼻端交汇，高架两侧以外展布城市绿地树林与办公楼平屋顶",
        ),
        (
            "asphalt",
            "中国城市多层互通立交弧形高架桥面与分流主线深灰沥青路面，灰色混凝土护墙勾勒出平缓优美的桥梁线形，桥下及周边可见大片城市公园绿树冠、地面辅路与现代楼宇屋面",
        ),
        (
            "asphalt",
            "中国城市快速路下桥接地段与地面主辅路衔接段沥青路面，高架引桥斜坡两侧带灰白混凝土挡墙，与地面辅道在混凝土隔离墩末端交汇，两侧紧邻行道树带与园区建筑屋顶",
        ),
        (
            "asphalt",
            "中国城市内环双向六车道高架桥平直段深灰沥青路面，桥面伸缩缝细直规整，外侧设半透明隔音屏框架与路灯杆，桥面两侧下方为居民区平屋顶与街头绿荫",
        ),
    ],
    # S5：高速公路主线、互通分流区与收费广场前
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
            "中国高速公路收费站广场前引道浅灰水泥混凝土板块路面，多条车道向收费大棚前方展开，水泥板面伸缩缝笔直规整，一侧可见收费站白色钢结构顶棚边缘，外围环绕护坡绿林",
        ),
        (
            "asphalt",
            "中国山区双向四车道高速公路隧道洞口前引道深灰沥青路面，中央为灰色混凝土隔离护墙，一侧可见隧道洞门端墙与分级护坡，两侧山坡覆满常绿与金黄混交林冠",
        ),
        (
            "asphalt",
            "中国城郊双向六车道干线高速公路深灰沥青路段，中央隔离带种植低矮圆柏，两侧应急车道笔直清晰，护栏外侧分布成片农田绿地、灌溉沟渠与防护林带",
        ),
    ],
    # S6：跨江跨河大桥桥面与桥头引道
    "S6": [
        (
            "asphalt",
            "中国城市跨江大桥双向六车道深灰沥青桥面段，中央设白色金属或混凝土隔离护栏，桥面两侧防撞栏杆外为开阔平静的灰绿色江河水面与桥墩分水尖，水波纹理细腻真实",
        ),
        (
            "asphalt",
            "中国城市跨河大桥桥头引道与滨河道路衔接段沥青路面，引道在此顺滑上桥，画面一侧为青灰内河水面与石砌驳岸滨河绿道树冠，另一侧为沿河办公楼与住宅平屋顶",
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
    # S7：学校医院园区口与国省道穿镇段
    "S7": [
        (
            "asphalt",
            "中国城市大型中小学或三甲医院大门外双向四车道深灰沥青道路，路侧连着单位院墙出入口通道闸机、灰砖人行道、金属隔离护栏与浓密行道树冠，院内可见教学楼或门诊楼平屋顶",
        ),
        (
            "asphalt",
            "中国大型科技软件园区与物流工业园主出入口外双向四车道沥青通勤干道，一侧衔接园区保安岗亭道闸与厂办大楼灰白平屋顶，另一侧为带绿化树池的园区外围林荫带与地面车位",
        ),
        (
            "cement",
            "中国国省道穿镇路段双向四车道旧水泥混凝土板块公路，浅灰水泥路面分块规整，两侧紧邻乡镇沿街平顶商铺屋面、水泥硬化路肩与路旁高大行道树冠",
        ),
        (
            "asphalt",
            "中国城郊商贸市场与交通客运站外围双向四车道旧沥青干道，道路两侧可见蓝灰彩钢瓦市场顶棚、站前广场灰色铺装、路缘隔离栏与成排香樟树冠",
        ),
        (
            "cement",
            "中国工业开发区双向四车道水泥混凝土主干道，浅灰水泥板面伸缩缝清晰平直，道路两侧为蓝白钢结构厂房大屋面、厂区围墙绿篱与园区进出通道口",
        ),
    ],
}

# ---------------------------------------------------------------- 6 大非对称/局部车道拥堵形态（严格控车量 10~24 辆 + 显式锁定大面积裸露空旷车道）
CONGESTION_DESCS = {
    # C1：单向潮汐拥堵 + 对向全部车道大面积空旷畅通（26.0% = 208 张）
    ("C1", "urban"): [
        "道路呈现鲜明的单向拥堵、对向空旷态势：仅中央双黄线一侧的同向两条车道出现缓行拥堵，约十四至二十辆汽车顺着车道线排成两列队列，前后车距保持约两米自然间距；而中央分隔线另一侧的对向全部车道大面积空旷露底，整段对向灰暗路面与白色分道虚线完整裸露，仅有一两辆小轿车拉开大间距自由驶过",
        "车流呈现典型的早晚潮汐单侧排队特征：仅单侧行车方向积压了约十五至二十二辆排队缓行的小汽车，车身沿车道规整成列；相邻的对向半幅道路十分空旷畅通，大片干净路面与清晰车道标线直接裸露，对向整段仅见一两辆车疏朗通行，半幅拥堵与半幅空路反差鲜明",
        "仅一侧通行方向的机动车道发生局部排队拥堵，该侧车道内约十二至十八辆汽车依次跟车缓行、前后留有自然安全车距；中线另一侧的反向车道几乎空置，整幅道路约一半以上的路面空间保持空旷顺畅，仅零星一两辆车正常驶过",
    ],
    ("C1", "express"): [
        "桥面与主线呈现鲜明的单向潮汐拥堵、对向畅通格局：仅中央隔离护墩一侧的主线车道出现排队缓行，约十六至二十四辆汽车沿车道排成整齐队列且最外侧应急路肩保持空置；中央护墩另一侧的对向全部三至四条主线车道大面积空旷畅通，大片路面与白色虚线完整裸露，仅有两三辆小车远距自由通行",
        "单向主线出现阶段性压车缓行，该方向行车道内共有约十五至二十二辆汽车保持两三米自然车距排队慢行；而隔离带另一侧的反向主线十分空旷，大面积平坦路面完全裸露、仅偶见一两辆轿车快速驶过，双向通行负荷一堵一空对比强烈",
    ],

    # C2：路口单侧进口道红灯排队 + 对向出口道与横向道路空旷（18.0% = 144 张）
    ("C2", "urban"): [
        "信号灯路口仅单侧进口方向出现红灯排队拥堵：在白色斑马线与停止线后方，仅这一个进口方向的两条车道内有序停候着约十二至十八辆汽车，车与车之间保留自然跟车间隙；而中央双黄线另一侧的对向出口车道以及路口横向车道均大面积空旷畅通，大片路面与斑马线完整裸露，仅有两三辆车疏朗通过",
        "交叉口呈现单向局部等灯积压态势：仅画面下方一侧进口道在停止线前排起约十四至二十辆小汽车的等候队列；路口中心区域完全净空，对向车道与交汇支路车流极少、大面积灰暗路面与导向箭头清晰裸露，仅有一两辆转弯或直行小车顺畅驶离",
        "临近斑马线停止线的一侧进口车道发生周期性红灯排队，约十二至十六辆汽车沿两条进口车道规整停靠等候；与之相对的反向全部车道及路口另一侧道路十分空阔顺畅，超过六成以上的路面空间空置露底、仅零星两辆轿车平稳驶过",
    ],

    # C3：同向多车道中仅单条左转/掉头车道拥堵 + 同向相邻直行车道与对向车道空旷（18.0% = 144 张）
    ("C3", "urban"): [
        "同一行驶方向的多条车道呈现明显的部分车道拥堵：仅紧贴中央分隔线的一条左转或掉头专用车道发生排队拥堵，约十至十五辆汽车在该单条车道内排成一列细长单队等候转向；而同方向的相邻两条直行车道以及对向全部车道均十分空旷畅通，大面积干净路面与白色虚线完整裸露，仅有两三辆直行车自由驶过",
        "局部流向拥堵仅集中于单条内侧左转车道：该左转车道内约十二至十六辆小汽车首尾依次排成单列长队，队尾略微延伸；而紧挨着它的同向右侧两条直行车道空阔顺畅、大片路面空置露底，对向车道同样空旷仅有一两辆车通行，整幅画面超过三分之二的车道完全畅通",
        "同向三车道中仅最左侧一条转向车道出现压车缓行，十余辆汽车沿该条车道中心线规整排成一线单列；同方向其余直行车道与中央线另一侧的对向车道均空旷通畅，仅零星分布两三辆正常行驶的小轿车，单车道排队与多车道留白对比一目了然",
    ],

    # C4：同向多车道中仅最右侧出口/下匝道/转入道排队 + 左侧主车道与对向空旷（16.0% = 128 张）
    ("C4", "urban"): [
        "同向多车道中仅最右侧一条准备右转或驶入辅路出入口的车道发生局部排队拥堵：约十至十六辆汽车在最外侧单条车道内依次紧跟排成一列缓行单队；而同方向左侧的两条主干直行车道与对向全部车道均十分空旷顺畅，大面积裸露路面上仅有两三辆小车拉开大间距平稳通行",
        "仅靠路缘一侧的单条右转与进出通道专用道出现车辆积压，十二至十七辆小汽车沿最右侧车道规整排成单列慢行队列；紧邻的同向内侧快车道与对向半幅道路大片空置露底、白色分道线清晰连续，仅有一两辆轿车快速通过",
    ],
    ("C4", "express"): [
        "同向多车道主线中仅最右侧一条下匝道出口专用车道发生排队拥堵：约十二至十八辆准备下桥或驶离高速的汽车沿最右侧车道及减速匝道口排成一条单列长队；而同向左侧的两条主线直行快车道以及对向全部主线车道均空旷畅通，大面积路面与分道虚线完整裸露，仅有三四辆车宽距快速驶过",
        "出口分流咽喉仅导致外侧单条减速出口车道出现局部压车，十余辆汽车在最右道排成一线缓行等待驶出V形导流口；同方向内侧两条直行主车道与隔离护墩另一侧的对向车道全部空阔通畅，整幅桥面逾七成车道空间干净空置",
    ],

    # C5：匝道汇入或路侧占道致同向外侧 1~2 条车道局部缓行 + 内侧车道与对向空旷（14.0% = 112 张）
    ("C5", "urban"): [
        "路侧辅道汇入主路外侧口或港湾站台旁三两辆临停上下客车辆诱发同向局部车道缓行：仅同向靠外侧的一至两条车道在并道点后方积压了约十二至十八辆减速并线与跟车排队的小汽车，其中两辆车呈自然微斜并线角度；而同方向最内侧快车道与中央线另一侧的对向全部车道均空旷顺畅，大片路面裸露、仅有一两辆车通行",
        "仅单侧外缘并道咽喉处出现局部两车道短距排队拥堵，约十二至十六辆汽车在外侧车道与辅道合流口交替缓行；同向内侧车道及反向全部车道路面开阔空置，仅零星两三辆小车拉开数十米间距顺畅驶过，瓶颈前方下游路段亦迅速恢复空旷",
    ],
    ("C5", "express"): [
        "右侧上桥匝道汇入主线处仅引发外侧局部车道缓行拥堵：匝道口与主线最外侧一条车道内共有约十二至十八辆汽车在白色V形导流线末端交替合流排队，一两辆汇入车呈自然微斜角度；而同向内侧的两条快车道与对向全部主线车道均大面积空旷畅通，大片路面裸露，仅有两三辆小车顺畅驶过",
        "合流咽喉处的拥堵严格局限于右侧匝道与主线最外侧合流车道，十余辆汽车在此减速排队并入；同方向内侧超车道、行车道以及中央护墩另一侧的对向主线均空阔通畅、仅零星两三辆车远距行驶，局部合流缓行与周边畅通车道层次分明",
    ],

    # C6：主向双车道中度缓行 + 外侧边道与对向车道疏朗留白（8.0% = 64 张，克制总车量杜绝满屏塞车）
    ("C6", "urban"): [
        "道路主通行方向的两条直行车道处于高峰中度排队缓行状态，共有约十六至二十二辆小汽车沿这两条车道保持两至四米自然车距有序跟车慢行，队列中间清晰可见深色路面间隙；而同向外侧边道与对向全部车道车流十分稀疏，大段空阔路面上仅分散行驶着三四辆间距宽裕的汽车",
    ],
    ("C6", "express"): [
        "主线一侧方向的两条中间行车道出现中度排队缓行，约十六至二十四辆汽车沿车道线保持两至四米自然间距成列慢行，同侧最内侧超车道与应急硬路肩空旷留白；中央护墩另一侧的对向主线车流稀疏顺畅，大片裸露路面上仅有三四辆轿车拉开大间距正常通行",
    ],
}

# ---------------------------------------------------------------- 真实中国车流车型配色与 1:1 高空物理尺度池（中性描述，零“密集车阵”词）
VEHICLE_COMPOSITIONS = {
    "urban": [
        "画面内的机动车呈现真实中国城市日常车型与配色：八成以上为白色、黑色、深灰与银灰色家用轿车和SUV，零星穿插一两辆暗红色小轿车、浅蓝色新能源轿车或一辆长方形城市公交大巴；单辆小车车顶宽仅占单条车道宽度的六成左右，深色全景天窗与前后挡风玻璃细节清晰",
        "路上车辆以白色、炭黑、铁灰与银色普通乘用车为主体，自然混入一两辆出租车或白色轻型厢式小货车；所有车辆尺寸比例严格一致，单车车长约四点五米，顺着各自车道中心线规整行驶或排队",
        "高空俯视下的车辆主要由白、黑、灰、银四色私家轿车与城市SUV组成，偶见一辆公交车与一两辆蓝色或酒红色小轿车点缀其间，路侧非机动车道上另有两三辆微小的电动自行车顺向通行作为1比1真实比例参照",
        "车辆色彩克制写实，绝大部分为白色、深灰、黑色与银色家用小汽车，车顶深色天窗玻璃、前机舱盖与后风挡轮廓分明，偶见一辆白色面包车，单车尺度小巧真实、与三点五米标准车道宽度精准匹配",
    ],
    "express": [
        "画面内的车辆符合真实中国快速路与高速车型构成：以白色、黑色、深灰和银灰色家用轿车与SUV为主力，队列中自然穿插一两辆白色厢式货车或中型卡车；小轿车与货车保持真实的长度与宽度比例，车顶轮廓清晰规整",
        "高空俯视下的车辆八成以上为白、黑、银、深灰色乘用车，间或夹杂一两辆带白色或灰蓝色长方车厢的厢式货车；每辆小汽车宽仅占单条车道宽度的六成左右，车身全部顺沿车道线方向规整排列，比例严谨真实",
        "主线上的车辆主要由白色、黑色、深灰与银灰色小客车构成，零星点缀一两辆暗红色SUV及一两辆中型厢式运输车，各车车顶玻璃天窗与车厢顶板边缘干净分明，与车道分界虚线及护栏尺度完全吻合",
    ],
}

# ---------------------------------------------------------------- 路面标线与周边真实微肌理（按材质严格分池）
ROAD_DETAILS = {
    "asphalt": [
        "大面积裸露的深灰微旧沥青路面上施划笔直清晰的白色车道分道虚线、边缘实线或中央双黄线，路缘可见细微排水篦子、街边路灯杆顶端与真实日常使用痕迹",
        "常规灰黑色城市沥青路面平整自然，空旷车道的白色分道线与导向箭头完整清晰露出，路侧树冠枝叶、人行道铺装缝隙与周边屋顶空调风管细节细腻写实",
        "略带岁月风化灰调的沥青路面上各条白色分道虚线平行舒展，畅通车道大段灰暗路面干净清晰，路旁绿植层次、护栏线条及邻近建筑屋面的女儿墙与设备细节自然真实",
    ],
    "cement": [
        "大面积裸露的浅灰微旧水泥混凝土板块路面上分布规整笔直的纵横板块伸缩缝，白色车道标线与黄色分界线平直清晰，路侧排水沟、树冠与建筑屋面肌理自然真实",
        "风化浅灰水泥混凝土路面质感平实均匀，板块接缝细直工整，空置车道的路面标线完整露出，与两侧人行路肩、行道树及周边平顶建筑细节协调统一",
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
    if c_type in ("C1", "C4", "C5", "C6"):
        return CONGESTION_DESCS[(c_type, "express" if is_exp else "urban")]
    if c_type in ("C2", "C3"):
        return CONGESTION_DESCS[(c_type, "urban")]
    raise KeyError((scene_group, c_type))


def _orientation_pool(scene_group, c_type):
    if scene_group == "S2":
        return ORIENTATIONS["intersection"]
    if c_type == "C5":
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
    global_views = _weighted_slots("tc_v2_view", VIEWS, total)
    global_lights = _light_slots("tc_v2_light")

    base_records = []
    for s in SCENE_GROUPS:
        s_total = sum(QUOTA_MATRIX[s].values())
        s_skels = _uniform_slots(f"tc_v2_{s}_skel", SKELETONS[s], s_total)
        s_vehs = _uniform_slots(f"tc_v2_{s}_veh", _vehicle_pool(s), s_total)
        cursor = 0
        for c in CONGESTION_TYPES:
            q = QUOTA_MATRIX[s][c]
            if q <= 0:
                continue
            c_descs = _uniform_slots(f"tc_v2_{s}_{c}_desc", _congestion_pool(s, c), q)
            c_orients = _uniform_slots(f"tc_v2_{s}_{c}_ori", _orientation_pool(s, c), q)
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
        "tc_v2_stage1",
        base_records,
        axes={"scene_group": 2.3, "congestion_type": 2.4, "surface": 1.6},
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
        details = _uniform_slots(f"tc_v2_rd_{surf}", ROAD_DETAILS[surf], len(idxs))
        for i, d in zip(idxs, details):
            base_records[i]["road_detail"] = d
    for v_type, idxs in view_groups.items():
        alts = _uniform_slots(f"tc_v2_alt_{v_type}", ALTITUDES_BY_VIEW[v_type], len(idxs))
        for i, a in zip(idxs, alts):
            base_records[i]["alt"] = a

    ordered = _interleave_records(
        "tc_v2_stage2",
        base_records,
        axes={
            "scene_group": 2.5,
            "congestion_type": 2.5,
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


# ---------------------------------------------------------------- 导入自检硬断言（防 v1 满屏车海回退、确保空旷车道留白对比）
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
    # v1 踩坑词：严禁诱发“全车道塞满车海”的夸大车量词与全局铺满词
    "密密麻麻", "塞满", "全被紧密", "全被汽车", "全被车", "全部占满", "全部蓄满", "所有机动车道", "全部行车道",
    "全线压车", "全断面", "长蛇阵", "漫长车龙", "车海",
    "密集车阵", "密集车顶", "密集车辆", "密集车队", "密集排队",
    "五十", "五十五", "六十", "七十", "七十五", "八十", "四十余辆", "四十五辆", "数十辆",
)
_CONGESTION_ANCHORS = ("拥堵", "排队", "缓行", "压车", "积压")
_OPEN_LANE_ANCHORS = ("空旷", "空置", "空阔", "裸露", "留白", "畅通", "通畅")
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

_expected_congs = {"C1": 208, "C2": 144, "C3": 144, "C4": 128, "C5": 112, "C6": 64}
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
    if not any(k in _p for k in _OPEN_LANE_ANCHORS):
        raise ValueError(f"第 {_idx} 条缺少空旷畅通车道留白对比锚点词")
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
