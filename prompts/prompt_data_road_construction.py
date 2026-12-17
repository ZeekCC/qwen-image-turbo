# -*- coding: utf-8 -*-
"""道路施工检测（1400 张纯正样本）无人机文生图提示词库 v1（重构自 data_v3 B 类）。

设计依据：《道路施工提示词设计.md》。旧 v3 B 类 1400 张图质检暴露三个问题，本库逐条对症重构：
  1. **场景几乎全是高速公路** → 高速只占 1/4（350 张），城市道路 / 县城乡镇 / 乡村道路占 3/4（1050 张）。
  2. **施工区几乎都是规整长条形车道封闭** → 长条形摊铺 / 铣刨只占 15%（210 张），
     其余 85% 为真实路政常见的小范围作业：小块坑槽修补、锥桶局部维修、管线开挖短段、
     检查井维修、路面板块破除重浇。每条施工描述都给出 1:1 物理尺寸锚点
     （"约两个小轿车车位大小""约一辆公交车长"），压住模型把作业区拉成整条车道的倾向。
  3. **施工痕迹与周边路面色差小、现场过分干净** → 每条施工描述写死强色差痕迹
     （黄褐色开挖泥土 / 乌黑新沥青 vs 灰白旧路面 / 浅灰新水泥 vs 黑沥青 / 铣刨深黑凹槽 / 灰白泥浆），
     并单独加一段「作业区外的脏乱」：泥土轮胎印、碎石料渣、渣土堆、水泥袋、泥浆水渍、浮尘。

机位：取消旧版 ≥120m 硬约束（小范围作业在 120m 以上只剩几个像素）。
  高速 60~110m，城市 / 县城 / 乡村 35~80m；陡斜俯拍（50°~75°）65% + 近垂直俯拍（85°~90°）35%。
光照：阴天 25% / 晴天 35% / 雨后微湿 20% / 黄昏 10% / 夜间施工照明 10%（参考图 2 为夜间）。

模型：Qwen-Image-2.1 原版 base 40 步、默认不开 CFG（无 negative prompt），因此全部写正向描述、不写否定句；
不写"违规 / 事故"等结论词；施工牌面一律"文字模糊不可辨"。
"""

from hashlib import sha256

TASK_NAMES = {
    "road_construction": "道路施工",
}
TASKS = list(TASK_NAMES)

COUNTS = {
    "road_construction": 1400,
}
SMALL_COUNT = 20  # --small 试跑张数（全覆盖 4 场景群 × 6 类施工形态 × 5 类光照 × 2 类视角）

# ---------------------------------------------------------------- 固定尾段
PROPORTION = (
    "锥桶、水马、围挡、工人、施工机械与周边车辆、路面严格保持真实物理比例，"
    "施工区域轮廓完整、位置明确，施工痕迹与周边路面色差明显、一眼可辨"
)

PHOTO_TAIL = (
    "真实无人机道路巡检航拍照片，纪实摄影质感、自然写实、非CG渲染，"
    "路面带有真实的磨损、污渍与灰尘，无水印"
)

# ---------------------------------------------------------------- 视角（65% 陡斜 + 35% 近垂直；画面锁定满幅地面）
VIEWS = [
    (
        "steep_oblique",
        "无人机航拍陡斜俯拍，俯角约50度，中焦航拍镜头透视自然，道路从画面下方纵向延伸至上方，"
        "画面顶边仍是远处的道路与地面景物，整幅画面被路面、路侧设施与地面景物填满",
        16,
    ),
    (
        "steep_oblique",
        "无人机航拍陡斜俯拍，俯角约60度，中焦航拍镜头透视平直，道路斜向贯穿画面，"
        "画面上下左右全部被路面、路侧设施与地面景物填满",
        17,
    ),
    (
        "steep_oblique",
        "无人机航拍大倾角斜俯拍，俯角约70度，标准航拍镜头俯瞰路面与路侧环境，"
        "可见车辆、机械与围挡的自然侧面轮廓，画面四周全部被地面景物填满",
        16,
    ),
    (
        "steep_oblique",
        "无人机航拍强斜俯视，俯角约75度，中焦航拍镜头平直俯瞰道路横断面与路侧设施，"
        "整幅画面上下左右全部被路面与地面景物铺满",
        16,
    ),
    (
        "near_vertical",
        "无人机近垂直俯拍，俯角约85度，标准航拍镜头向下俯瞰道路横断面，车道线近乎平行，"
        "画面四周全部被路面与路侧地面铺满",
        18,
    ),
    (
        "near_vertical",
        "无人机正上方垂直俯拍，俯角约90度，车道线近乎平行、不向远处汇聚，"
        "路面颗粒与施工痕迹细节真实，整幅画面完全被地面铺满",
        17,
    ),
]

VIEW_LABELS = {
    "steep_oblique": "陡斜俯拍(50°~75°)",
    "near_vertical": "近垂直俯拍(85°~90°)",
}

# ---------------------------------------------------------------- 场景群与配额（高速 1/4，城市 / 县城乡镇 / 乡村 3/4）
SCENE_GROUPS = ("HW", "CT", "CO", "RU")
SCENE_LABELS = {
    "HW": "HW·高速公路",
    "CT": "CT·城市道路",
    "CO": "CO·县城/乡镇街道",
    "RU": "RU·乡村道路",
}

ALTITUDES = {
    "HW": ["飞行高度离地约60米", "飞行高度离地约70米", "飞行高度离地约80米",
           "飞行高度离地约90米", "飞行高度离地约100米", "飞行高度离地约110米"],
    "CT": ["飞行高度离地约40米", "飞行高度离地约50米", "飞行高度离地约60米",
           "飞行高度离地约70米", "飞行高度离地约80米"],
    "CO": ["飞行高度离地约35米", "飞行高度离地约45米", "飞行高度离地约55米",
           "飞行高度离地约65米", "飞行高度离地约75米"],
    "RU": ["飞行高度离地约35米", "飞行高度离地约45米", "飞行高度离地约55米",
           "飞行高度离地约65米", "飞行高度离地约75米"],
}

# ---------------------------------------------------------------- 施工形态（长条形仅 15%，其余为小范围作业）
ZONE_TYPES = ("Z1", "Z2", "Z3", "Z4", "Z5", "Z6")
ZONE_LABELS = {
    "Z1": "Z1·小块坑槽修补(水马/锥桶小矩形)",
    "Z2": "Z2·锥桶局部维修(灌缝/铣刨/破损)",
    "Z3": "Z3·管线开挖短段(围挡+沟槽)",
    "Z4": "Z4·检查井维修(水马小方框)",
    "Z5": "Z5·长条形车道封闭(摊铺/铣刨)",
    "Z6": "Z6·路面板块破除重浇",
}

# 场景 × 施工形态配额（合计 1400）：
#   场景：HW 350(25%) / CT 420(30%) / CO 350(25%) / RU 280(20%)
#   形态：Z1 368(26.3%) / Z2 315(22.5%) / Z3 217(15.5%) / Z4 136(9.7%) / Z5 210(15%) / Z6 154(11%)
QUOTA_MATRIX = {
    "HW": {"Z1": 105, "Z2": 105, "Z5": 140},
    "CT": {"Z1": 91, "Z2": 70, "Z3": 105, "Z4": 84, "Z5": 70},
    "CO": {"Z1": 88, "Z2": 70, "Z3": 70, "Z4": 52, "Z6": 70},
    "RU": {"Z1": 84, "Z2": 70, "Z3": 42, "Z6": 84},
}

# ---------------------------------------------------------------- 道路骨架（只写道路形态，不含施工词）
SKELETONS = {
    "HW": [
        "中国双向分离式高速公路长直路段，中央隔离带绿化连续，单向三条机动车道，车道之间为白色虚线分隔线，"
        "最外侧为一条连续白色实线边缘线，实线外侧为应急车道、波形梁护栏与路侧绿化林带",
        "中国高速公路缓弯路段，周围为丘陵与农田，单向两条机动车道，车道之间为白色虚线分隔线，"
        "最外侧为一条连续白色实线边缘线，实线外侧为硬路肩与波形梁护栏",
        "中国高速公路高架桥段，桥面外侧为混凝土护栏，单向三条机动车道，车道之间为白色虚线分隔线，"
        "最外侧为一条连续白色实线边缘线，桥下可见地面道路与厂房屋顶",
        "中国高速公路互通附近主线路段，单向四条机动车道，车道之间为白色虚线分隔线，"
        "最外侧为一条连续白色实线边缘线，路侧有出口匝道分流与草皮护坡",
        "中国山区高速公路路段，单向两条机动车道，车道之间为白色虚线分隔线，"
        "最外侧为一条连续白色实线边缘线，护栏外侧为山体边坡与灌木",
    ],
    "CT": [
        "中国城市主干道，双向六车道灰黑色沥青路面，中央设绿化隔离带，车道之间为白色虚线分隔，"
        "路边为非机动车道、行道树与浅灰地砖人行道",
        "中国城市十字交叉路口附近路段，双向四车道沥青路面漆有斑马线、导向箭头与停止线，"
        "路口四角为人行道、行道树与沿街建筑屋顶边缘",
        "中国城市次干道，双向四车道略显老旧的灰色沥青路面，中间为黄色双实线，"
        "两侧路边停车位停着轿车，外侧为人行道与行道树",
        "中国城市新区宽阔大道，双向八车道沥青路面，机非隔离绿化带连续，两侧为写字楼与住宅小区围墙",
        "中国老城区城市街道，双向两车道沥青路面，路边紧贴多层老旧住宅楼与沿街商铺屋顶，架空电线横跨街道",
    ],
    "CO": [
        "中国县城主街，双向两车道沥青路面带有多处旧修补痕迹，两侧为多层商住楼屋顶与蓝色彩钢遮阳棚，"
        "路边停满电动车和三轮车",
        "中国乡镇集镇街道，浅灰色水泥混凝土路面带有横向接缝与细裂缝，两侧是两三层自建房平屋顶，"
        "路边摆着零星摊位",
        "中国县城环城路，双向四车道沥青路面，路侧有绿化带与新建小区，部分路段外侧为空地与工地围墙",
        "中国县城老街路口，两条窄沥青路交叉，路面标线褪色，转角是低层商铺屋顶与电线杆",
        "中国乡镇过境省道穿镇路段，双向两车道沥青路面，路肩为碎石，两侧是农机门市、加油站与自建房",
    ],
    "RU": [
        "中国乡村水泥路，宽约五米的浅灰色混凝土路面，两侧为农田与灌溉水渠，路边种着成排杨树",
        "中国乡村双车道县道，灰色沥青路面中间为白色虚线，两侧为稻田与零散农家院落屋顶",
        "中国村庄内部道路，浅灰色水泥路面，两侧是红砖围墙、农家平房屋顶与堆放的柴草",
        "中国丘陵地区乡道，双车道水泥路沿山脚蜿蜒延伸，一侧为梯田，一侧为灌木坡地",
    ],
}

# ---------------------------------------------------------------- 作业区落位 + 占道判据（每条都写死"占用 / 侵入"机动车道）
POSITIONS = {
    "HW": [
        ("最右侧行车道内", "施工区域明确侵入最外侧白色实线以内的行车道，其余车道车辆正常通行"),
        ("最右侧两条行车道内", "施工区域侵入最外侧白色实线以内、占用两条行车道，开放车道车辆顺序通行"),
        ("中间行车道内", "施工区域占用白色虚线分隔线之间的中间行车道，两侧车道车辆绕行通过"),
        ("靠中央隔离带的最内侧行车道内", "施工区域占用最内侧行车道，外侧车道车辆正常通行"),
    ],
    "CT": [
        ("靠近路口的右侧机动车道内", "施工区域占用机动车道路面，相邻车道车辆减速绕行"),
        ("道路中间的机动车道上", "施工区域占用中间机动车道，两侧车道车辆从旁通过"),
        ("靠近人行道的最外侧机动车道内", "施工区域占用最外侧机动车道，内侧车道车辆正常通行"),
        ("路口停止线前方的机动车道内", "施工区域占用进口车道，车辆在施工点前并入相邻车道"),
        ("中央隔离带旁的内侧机动车道内", "施工区域占用内侧机动车道，外侧车道车辆正常通行"),
    ],
    "CO": [
        ("路面中间偏右的位置", "施工区域占用半幅机动车道路面，车辆从另一侧缓慢通过"),
        ("靠近路口的车道内", "施工区域占用路口车道，过往车辆减速绕行"),
        ("靠近路边店铺一侧的车道上", "施工区域占用外侧车道，车辆与电动车从内侧通过"),
        ("路面正中央", "施工区域占用道路中央的机动车道，两侧仅留窄道供车辆通过"),
    ],
    "RU": [
        ("路面靠一侧的半幅位置", "施工区域占用半幅路面，剩余半幅供车辆减速通过"),
        ("路面正中央", "施工区域占用道路中央，两侧仅留窄道供农用车辆通过"),
        ("靠近村口岔路的路面上", "施工区域占用主路行车路面，车辆从岔路口一侧绕行"),
        ("弯道附近的路面上", "施工区域占用弯道内侧车道，车辆从外侧减速通过"),
    ],
}

# ---------------------------------------------------------------- 施工形态描述（围挡方式 + 强色差痕迹 + 机械 / 工人，含 1:1 尺寸锚点）
ZONES = {
    "Z1": [
        "由六七个红色塑料水马首尾相连围成一个约两个小轿车车位大小的小矩形作业区，区内路面被切割出一块方形坑槽，"
        "坑底露出黄褐色碎石基层，坑边整齐的切缝呈浅灰白色，与周边深灰色路面形成强烈色差，"
        "两名穿橙色反光背心的工人正在用铁锹填料",
        "一圈红白交通锥桶和黄黑警示带围出一块约三四米见方的小范围作业区，区内一块刚填补的新鲜沥青补丁乌黑发亮，"
        "与周边灰白褪色的旧路面反差极为明显，一台小型手扶式振动压路机正在碾压补丁，旁边站着一名工人",
        "黄色塑料水马围成的小方形作业区仅比一辆小轿车略大，区内一处坑槽刚浇筑了新水泥补块，表面湿润呈深灰发亮，"
        "与周边干燥老旧路面色差强烈，一名工人蹲着用抹子抹平表面",
        "几个蓝白色铁马护栏围出一处约两辆小轿车大小的作业区，区内旧路面被凿开成不规则的破碎坑面，"
        "碎块与黄土翻起堆在坑边，颜色与完好路面截然不同，一台小型切割机和一台平板夯放在坑边，两名工人正在作业",
        "八九个锥桶围成一个小圆圈的局部修补点，圈内一块被挖除后重新摊铺的黑色新沥青呈不规则方块状，"
        "边缘一圈喷洒了深褐色粘层油，与周围发白的旧路面对比鲜明，一名工人正拿着耙子摊平沥青料",
    ],
    "Z2": [
        "十来个红白交通锥桶在车道上围出一块不规则的小范围作业区，区内路面纵横裂缝刚灌注了黑色密封胶，"
        "形成一道道醒目的黑色粗线条纹，与浅灰色旧路面对比明显，一辆白色养护皮卡停在锥桶旁，车斗里装着灌缝设备",
        "一组红白锥桶沿车道斜向摆放成三角形导流区，后方围出一小段作业区，区内一块路面被铣刨成粗糙的深黑色凹槽，"
        "铣刨纹路清晰，周围散落黑色铣刨料，一台小型铣刨机停在凹槽边",
        "锥桶围成的狭小作业点内，一块路面塌陷破损露出湿润的黄褐色泥土和碎石，边缘路面碎裂翘起，"
        "两名工人正用电镐破碎周边松动路面，旁边放着一台小型发电机",
        "七八个锥桶和两块施工警示牌围出一处局部作业区，牌面文字模糊不可辨，区内路面用红色油漆画出方形切割标记线，"
        "一侧已切开成深色切缝，地上淌着切割时流出的灰白色泥浆水痕迹",
        "一辆黄色道路养护工程车车顶警示灯亮起，车后排开一组锥桶围出小块作业区，区内三四处坑洞刚被挖开清理，"
        "坑内露出深色潮湿的基层，旁边堆着几袋待用的黑色冷补沥青料",
    ],
    "Z3": [
        "绿色装配式施工围挡围出一段长度约一辆公交车的长方形作业区，围挡内路面被挖开一条深沟槽，"
        "露出湿润的黄褐色泥土和一截黑色管道，挖出的泥土堆成小山堆在沟边，一台小型挖掘机正在挖掘",
        "蓝白相间的彩钢围挡围出一块短段矩形作业区，区内路面被破除后挖出深坑，坑壁是黄褐色土层，"
        "坑底积着浑浊泥水，几根灰色水泥管道横放在坑边，一台小型挖掘机伸着铲斗",
        "黄黑相间的硬质围挡围出一小段作业区，区内沿车道方向开挖出一条窄沟槽，露出黄褐色土层与周边路面色差明显，"
        "沟边堆着翻出的深褐色泥土与碎沥青块，两名工人站在沟内铺设橙色管道，一辆小型自卸车停在围挡开口处",
        "一圈白色铁皮围挡围出约两三辆小轿车长的作业区，区内沟槽已回填，回填区为一条明显的黄褐色泥土与碎石带，"
        "表面坑洼不平，与两侧完好的硬化路面界线分明，一台小型压路机停在旁边",
        "红白水马与绿色围网组合围出一块短段作业区，区内路面挖开露出黄褐色土层与纵横交错的电缆沟，与周边路面对比明显，"
        "沟内可见黑色电缆，沟边堆着黄沙和砖块，三名工人在沟边施工",
    ],
    "Z4": [
        "一圈红色塑料水马紧密围成一个狭长小矩形作业区，宽度不足一条车道，区内一处检查井井盖被掀开，"
        "井口周围路面被挖开一圈露出深色基层，两名工人正在井边作业，地上放着小型发电机和抽水泵",
        "几个红白锥桶围着一个打开的圆形检查井，井口四周新浇筑的浅灰色混凝土圈与周边深灰老旧路面色差显著，"
        "混凝土表面湿润，旁边一名工人正在抹平",
        "黄色水马围成的小方框里，一座雨水检查井周边路面被切割破除成方形坑，坑内露出井筒和黄褐色回填土，"
        "坑边放着一块新井盖与一堆破除的碎路面块",
        "红色水马围出约一个小轿车车位大小的作业区，区内两个相邻的井盖都被打开，一根粗黑色抽水软管从井口伸出沿路面延伸，"
        "路面淌着一大片深色泥水痕迹，一名工人蹲在井口旁",
    ],
    "Z5": [
        "红白交通锥桶沿车道边缘连续排成一长列，封闭出一段长条形作业带，带内刚摊铺的新沥青乌黑发亮，"
        "与两侧灰白色旧路面形成强烈对比，一台沥青摊铺机正在作业，后方一台双钢轮压路机紧跟碾压，几名穿橙色反光背心的工人随行",
        "上游锥桶呈斜向渐变段把车流引出施工车道，其后一段车道被连续锥桶封闭，带内路面已被铣刨成粗糙的深黑色凹面，"
        "布满平行铣刨纹路，一台铣刨机正把铣刨料通过传送带送进前方自卸卡车",
        "黄色水马沿车道连续摆放封闭出一段长条形作业带，带内铣刨后的路面正在洒布深褐色粘层油，"
        "路面呈现深褐与黑色交错的斑驳色块、与周边旧路面对比鲜明，一辆沥青洒布车缓慢前行",
        "锥桶与水马交替排列封闭出一段车道，带内一半路面已铺好黑亮的新沥青、另一半仍是铣刨后的粗糙凹面，"
        "新旧交界线笔直醒目，一台压路机停在交界处，几名工人正在清扫",
    ],
    "Z6": [
        "锥桶与黄黑警示带围出一块约四五米长的作业区，区内一整块破损路面被破碎挖除，露出平整的黄褐色碎石基层，"
        "碎裂的混凝土块堆在一旁，一台装着破碎锤的小型挖掘机正在作业",
        "几根钢管和红白警示带拉起简易围挡，区内一块路面刚浇筑新混凝土，表面湿润呈深灰色并盖着部分塑料薄膜，"
        "与周边干燥发白的旧路面差别显著，一名工人正用振动尺刮平",
        "水马围成的作业区内，一块路面板已被凿除，坑底露出黄褐色碎石基层、与周边路面色差明显，坑内整齐铺着交叉的钢筋网，"
        "坑边堆着碎混凝土块和砂石料，一辆小型混凝土搅拌车停在作业区旁正准备浇筑",
        "锥桶围出的作业区内，新浇筑的混凝土板块表面盖着湿润的土工布养护，颜色比两侧旧路面深得多，"
        "板块四周压着几块砖头，旁边堆着剩余的砂石料",
    ],
}

# ---------------------------------------------------------------- 作业区外的脏乱（真实工地肌理，避免"太干净"）
MESSES = [
    "作业区外围路面被车轮带出一道道黄褐色泥土轮胎印，散落着碎石和沥青料渣，路面蒙着一层灰白色浮尘",
    "围挡外侧路边堆着一小堆黄沙和碎石料，旁边放着几袋水泥和一卷黑色塑料布，地面泥水干后留下大片灰黄色污渍",
    "作业区周边散落着破碎的旧沥青块、混凝土碎渣和几根废弃木方，附近路面灰尘明显、颜色发灰发暗",
    "施工点旁路面有一片片干涸的泥浆水渍与水泥浆痕迹，铁锹、手推车和几个空水泥袋随意摆放在路边",
    "作业区外路面撒落着细碎的铣刨料和黑色沥青颗粒，路缘积着一层厚厚的尘土，显得杂乱",
    "围挡边上堆着挖出的黄褐色渣土堆，一部分泥土被车辆碾压成扁平的泥带向前延伸，周边路面整体蒙尘",
    "作业区附近停着一辆满身泥点的小型工程车，路边杂乱堆放着备用锥桶、钢筋头和沙袋，路面布满灰黄色车辙",
    "施工点周围路面有一大片深色洒水痕迹混着泥浆，路边可见扫成一小堆的碎石与施工垃圾",
]

# ---------------------------------------------------------------- 周边交通与环境
TRAFFICS = {
    "HW": [
        "相邻开放车道内小轿车与大货车沿各自车道正常行驶",
        "车流从施工段旁的开放车道顺序通过，一辆货车正减速驶过施工点",
        "开放车道内车辆稀疏，几辆小轿车保持车距行驶，路侧绿化与护栏连续",
        "开放车道内有客车和小轿车经过，作业区上游立着一块施工警示牌，牌面文字模糊不可辨",
    ],
    "CT": [
        "旁边车道上有公交车、出租车和电动自行车正常经过，人行道上有零星行人",
        "车辆在施工点前减速并入相邻车道，路口斑马线上有行人过街",
        "两侧行道树与沿街多层楼顶边缘入画，路边停着几辆家用轿车，车流平稳",
        "附近车道上小轿车排队缓慢通行，非机动车道上有骑行的外卖电动车",
    ],
    "CO": [
        "旁边有电动三轮车、摩托车和小轿车缓慢绕行，路边店铺前停着成排电动车",
        "沿街自建房屋顶与遮阳棚入画，零星行人和骑电动车的居民从旁经过",
        "路边停着几辆小货车和面包车，一辆公交小巴正从施工点旁驶过",
        "路侧电线杆与架空电线自然可见，几辆小轿车与电动车有序通过",
    ],
    "RU": [
        "一辆农用三轮车和一辆小货车从剩余路面缓慢通过",
        "路旁是农田、水渠和成排杨树，几户农家院落屋顶自然入画",
        "一名村民骑着电动车从施工点旁经过，路边停着一辆拖拉机",
        "路面上零星有小轿车经过，路侧草丛与田埂真实自然",
    ],
}

# ---------------------------------------------------------------- 光照天气（含夜间施工照明）
LIGHTS = [
    ("overcast", "阴天均匀柔和的漫射光，光照平缓无硬影，整体为真实道路巡检的冷灰低饱和色调", 13),
    ("overcast", "多云天气柔和自然昼光，云层漫反射均匀照亮路面与路侧景物，反差克制写实", 12),
    ("sunny", "晴天上午明亮的斜射阳光，锥桶、机械、车辆与行道树在路面投下清晰的斜影，影向统一", 12),
    ("sunny", "晴天正午明亮的自然强光，太阳高度角高，阴影短而清晰，色彩写实通透", 12),
    ("sunny", "晴朗午后清亮的自然阳光，路面受光明亮，施工区与周边路面层次分明", 11),
    ("wet", "雨后路面潮湿，局部残留浅积水与暗色水渍，标线与湿润路面带有克制的反光，天光阴沉", 10),
    ("wet", "小雨刚停的阴天，路面整体湿润发暗，车轮压过处留下水痕，施工区泥水痕迹更加明显", 10),
    ("dusk", "傍晚低角度暖色斜射光，路面偏暖，锥桶与机械拉出长而柔和的影子", 10),
    ("night", "夜间路灯暖黄色照明，施工区域亮着白色施工照明灯与闪烁的黄色警示灯，作业区被照亮，过往车辆的车灯在路面留下光斑", 5),
    ("night", "夜间施工，作业区旁架设的照明灯塔把施工区域照得明亮清晰，四周路面在灯光下可见，锥桶反光条明显", 5),
]

LIGHT_LABELS = {
    "overcast": "阴天/多云",
    "sunny": "晴天",
    "wet": "雨后潮湿",
    "dusk": "黄昏暖光",
    "night": "夜间施工照明",
}


# ---------------------------------------------------------------- 确定性配额与平滑交错

def _hash01(text):
    return int(sha256(text.encode("utf-8")).hexdigest()[:12], 16) / 16 ** 12


def _weighted_interleaved_slots(axis, weighted_items, count):
    """按权重铺满 count 个槽位，并按大类赤字平滑交错，保证任意前缀（含前 20 条试跑）覆盖全部大类。"""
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
        by_group.setdefault(item[0], []).extend([item] * q)
    for g, seq in by_group.items():
        perm = sorted(range(len(seq)), key=lambda i: _hash01(f"road_v1|{axis}|in|{g}|{i}"))
        by_group[g] = [seq[i] for i in perm]

    groups = list(by_group)
    targets = {g: len(by_group[g]) / count for g in groups}
    used = {g: 0 for g in groups}
    out = []
    for step in range(1, count + 1):
        best_g = None
        best_score = None
        for g in groups:
            if used[g] >= len(by_group[g]):
                continue
            score = (targets[g] * step - used[g], _hash01(f"road_v1|{axis}|pick|{step}|{g}"))
            if best_score is None or score > best_score:
                best_score = score
                best_g = g
        out.append(by_group[best_g][used[best_g]])
        used[best_g] += 1
    return out


def _uniform_slots(axis, values, count):
    """均权铺槽 + 位置哈希独立打乱（同一取值出现次数相差不超过 1）。"""
    quota, extra = divmod(count, len(values))
    seq = [v for v in values for _ in range(quota)] + list(values[:extra])
    perm = sorted(range(count), key=lambda i: _hash01(f"road_v1|{axis}|{i}"))
    return [seq[i] for i in perm]


def _interleave_buckets(buckets):
    """场景 × 施工形态联合赤字平滑交错：保证任意前 K 条（含 --small 前 20 条）覆盖全部场景与形态。"""
    total = sum(len(q) for q in buckets.values())
    scene_target = {s: sum(len(q) for (sk, _), q in buckets.items() if sk == s) / total
                    for s in SCENE_GROUPS}
    zone_target = {z: sum(len(q) for (_, zk), q in buckets.items() if zk == z) / total
                   for z in ZONE_TYPES}
    pair_target = {k: len(q) / total for k, q in buckets.items()}
    scene_used = {s: 0 for s in SCENE_GROUPS}
    zone_used = {z: 0 for z in ZONE_TYPES}
    pair_used = {k: 0 for k in buckets}

    ordered = []
    for step in range(1, total + 1):
        best_key = None
        best_score = None
        for key, items in buckets.items():
            if pair_used[key] >= len(items):
                continue
            s, z = key
            score = (
                (scene_target[s] * step - scene_used[s]) * 2.0
                + (zone_target[z] * step - zone_used[z]) * 2.0
                + (pair_target[key] * step - pair_used[key]),
                _hash01(f"road_v1_pick|{step}|{s}|{z}"),
            )
            if best_score is None or score > best_score:
                best_score = score
                best_key = key
        s, z = best_key
        ordered.append(buckets[best_key][pair_used[best_key]])
        scene_used[s] += 1
        zone_used[z] += 1
        pair_used[best_key] += 1
    return ordered


def _assemble_prompt(view_text, alt, skeleton, pos, zone, mess, traffic, light_text):
    pos_text, occupy_text = pos
    return (
        f"{view_text}，{alt}。"
        f"{skeleton}；{pos_text}正在进行道路施工，{zone}，{occupy_text}；{mess}；{traffic}。"
        f"{PROPORTION}。"
        f"{light_text}。"
        f"{PHOTO_TAIL}。"
    )


def _build_all_items():
    total = COUNTS["road_construction"]
    global_views = _weighted_interleaved_slots("view", VIEWS, total)
    global_lights = _weighted_interleaved_slots("light", LIGHTS, total)
    global_messes = _uniform_slots("mess", MESSES, total)

    raw_buckets = {}
    for s in SCENE_GROUPS:
        s_total = sum(QUOTA_MATRIX[s].values())
        s_skels = _uniform_slots(f"{s}_skel", SKELETONS[s], s_total)
        s_pos = _uniform_slots(f"{s}_pos", POSITIONS[s], s_total)
        s_alts = _uniform_slots(f"{s}_alt", ALTITUDES[s], s_total)
        s_traf = _uniform_slots(f"{s}_traf", TRAFFICS[s], s_total)
        cursor = 0
        for z, q in QUOTA_MATRIX[s].items():
            z_descs = _uniform_slots(f"{s}_{z}_zone", ZONES[z], q)
            bucket = []
            for i in range(q):
                bucket.append({
                    "scene_group": s,
                    "zone_type": z,
                    "skeleton": s_skels[cursor],
                    "pos": s_pos[cursor],
                    "alt": s_alts[cursor],
                    "traffic": s_traf[cursor],
                    "zone": z_descs[i],
                })
                cursor += 1
            raw_buckets[(s, z)] = bucket

    interleaved = _interleave_buckets(raw_buckets)
    items = []
    seen = set()
    for idx, e in enumerate(interleaved):
        view_type, view_text, _ = global_views[idx]
        light_type, light_text, _ = global_lights[idx]
        mess = global_messes[idx]
        alt, pos, traffic = e["alt"], e["pos"], e["traffic"]
        s = e["scene_group"]

        prompt = _assemble_prompt(view_text, alt, e["skeleton"], pos, e["zone"], mess, traffic, light_text)
        if prompt in seen:  # 极少数撞车：依次换高度 / 落位 / 交通直到唯一
            found = False
            for alt_try in ALTITUDES[s]:
                for pos_try in POSITIONS[s]:
                    for traf_try in TRAFFICS[s]:
                        cand = _assemble_prompt(view_text, alt_try, e["skeleton"], pos_try,
                                                e["zone"], mess, traf_try, light_text)
                        if cand not in seen:
                            alt, pos, traffic, prompt = alt_try, pos_try, traf_try, cand
                            found = True
                            break
                    if found:
                        break
                if found:
                    break
        seen.add(prompt)
        items.append({
            "task": "road_construction",
            "scene_group": s,
            "zone_type": e["zone_type"],
            "view_type": view_type,
            "light_type": light_type,
            "alt": alt,
            "prompt": prompt,
        })
    return items


ALL_ITEMS = _build_all_items()


def build_items(task="road_construction", count=None):
    """返回指定数量的结构化提示词条目（含维度标签，供 --dry-run 统计与出图使用）。"""
    if task not in COUNTS:
        raise KeyError(task)
    limit = COUNTS[task] if count is None else count
    if limit <= 0:
        raise ValueError("count 必须大于 0")
    if limit > len(ALL_ITEMS):
        raise ValueError(f"{task} 仅有 {len(ALL_ITEMS)} 条独立提示词，无法生成 {limit} 张")
    return [dict(item) for item in ALL_ITEMS[:limit]]


def build_prompts(task="road_construction", count=None):
    """返回指定数量的纯提示词字符串列表。"""
    return [item["prompt"] for item in build_items(task, count)]


# ---------------------------------------------------------------- 导入自检断言（改数据时第一时间报错）
_FORBIDDEN_WORDS = (
    # CFG=1 没有负向分支：否定句与排除项会把该物体招进画面
    "不要", "禁止", "排除", "没有", "无任何",
    # 陡斜俯拍下避免天空入画与广角畸变
    "天空", "地平线", "广角", "螺旋桨", "云台",
    # 结论词会把判据带偏（标语、警车）
    "违规", "违法", "事故", "处罚", "危险",
)
_TRACE_WORDS = ("色差", "对比", "反差", "截然不同", "界线分明", "醒目", "黄褐色", "深黑色", "乌黑", "灰白色",
                "深色", "差别显著", "深得多")

_expected_total = COUNTS["road_construction"]
if sum(sum(m.values()) for m in QUOTA_MATRIX.values()) != _expected_total:
    raise ValueError("QUOTA_MATRIX 合计不等于 1400")
if len(ALL_ITEMS) != _expected_total or len({x["prompt"] for x in ALL_ITEMS}) != _expected_total:
    raise ValueError(f"road_construction: 提示词数量或唯一性不满足 {_expected_total}")

_expected_scenes = {"HW": 350, "CT": 420, "CO": 350, "RU": 280}
for _k, _v in _expected_scenes.items():
    _n = sum(1 for x in ALL_ITEMS if x["scene_group"] == _k)
    if _n != _v:
        raise ValueError(f"场景 {_k} 配额异常：预期 {_v}，实际 {_n}")
if sum(1 for x in ALL_ITEMS if x["zone_type"] == "Z5") != 210:
    raise ValueError("长条形车道封闭 Z5 应恰为 210 张（15%）")

_small_slice = ALL_ITEMS[:SMALL_COUNT]
for _key, _all, _name in (("scene_group", SCENE_GROUPS, "场景群"), ("zone_type", ZONE_TYPES, "施工形态"),
                          ("light_type", LIGHT_LABELS, "光照"), ("view_type", VIEW_LABELS, "视角")):
    if len({x[_key] for x in _small_slice}) != len(_all):
        raise ValueError(f"--small 前 {SMALL_COUNT} 条未覆盖全部{_name}")

for _s, _skels in SKELETONS.items():
    for _sk in _skels:
        for _w in ("施工", "锥桶", "水马", "围挡"):
            if _w in _sk:
                raise ValueError(f"道路骨架混入施工词「{_w}」：{_sk}")
for _s, _plist in POSITIONS.items():
    for _p, _o in _plist:
        if "占用" not in _o and "侵入" not in _o:
            raise ValueError(f"落位缺少占道判据（占用/侵入）：{_o}")
for _z, _descs in ZONES.items():
    for _d in _descs:
        if not any(w in _d for w in _TRACE_WORDS):
            raise ValueError(f"施工描述缺少强色差痕迹锚点：{_d}")

for _idx, _item in enumerate(ALL_ITEMS, 1):
    _p = _item["prompt"]
    if not any(k in _p for k in ("填满", "铺满")):
        raise ValueError(f"第 {_idx} 条缺少满幅地面视场锁定")
    for _bad in _FORBIDDEN_WORDS:
        if _bad in _p:
            raise ValueError(f"第 {_idx} 条混入禁用词「{_bad}」")
