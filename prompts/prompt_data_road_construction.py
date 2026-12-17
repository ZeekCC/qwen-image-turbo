# -*- coding: utf-8 -*-
"""道路施工检测（1400 张纯正样本）无人机文生图提示词库 v2（去居中沙盘 + 1:1 比例 + 低饱和自然实拍版）。

设计依据：《道路施工提示词设计.md》（v2），针对 v1 20 张试跑暴露的 8 项问题逐条重构：
  1. **消除“巨型井盖 / 巨型水马泳池”**：删除独立放大句中的「轮廓完整 / 一眼可辨」等触发词，
     整条提示词只在正文点名一次施工区，并用紧邻小轿车/单车道宽度做 1:1 上限锚定；
     Z4 重构为「市政管井路边小抢修点」（水马/锥桶 + 旁边工程皮卡 + 井边局部破修，绝不特写孤立大井口）。
  2. **打破“马路正中对称沙盘”**：删除「路面正中央」「首尾相连围成矩形」等强对称词，
     改为偏心贴边落位（靠路缘/非机动车道边/绿化带旁/路口一角，分散在画面中左/中右/中下/中上），
     围挡采用半包围、斜摆或零散锥桶，破修边缘呈自然参差切口。
  3. **路面材质严格匹配**：骨架标注 asphalt / cement，水泥路绝不混入碎沥青/黑色沥青词；
     Z6 路面板块破除重浇严格绑定水泥路，Z5 长条形车道封闭严格绑定高速与城市沥青路。
  4. **修正工人站位**：一律明确工人站在坑边/围挡内侧干燥路面上作业，杜绝人蹲在湿水泥池正中央。
  5. **克制边缘脏乱 + 画面减负**：去掉「大片」「厚厚」「围绕一圈」和额外工程车道具，
     改为顺着出车/绕行一侧的局部泥灰、零星碎屑与淡车辙，消除黑泥跑道环、半街土山与边缘变形怪车。
  6. **强化真实车流绕行互动**：每条写明紧邻车道上有小轿车/电动车正减速紧贴施工区绕行，兼作真实比例尺。
  7. **视角与光照实拍化**：陡斜俯拍（50°~70°）提至 80%、近垂直俯拍（82°~86°）降至 20%；
     阴天/多云漫射光提至 40%，晴天改为温和自然日光（去「通透/强光/清晰硬影」），黄昏压至 5% 且不写拉长影子；
     尾段强调低饱和轻微偏灰的日常监控巡检色调与略带旧化的水马锥桶。

配额不变：高速 1/4（350 张），城市/县城乡镇/乡村 3/4（1050 张）；长条形封闭施工 Z5 占 15%（210 张）。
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

# ---------------------------------------------------------------- 固定尾段（不重复点名施工区，低饱和柔和实拍色调）
PHOTO_TAIL = (
    "真实无人机日常道路巡检航拍照片，低饱和轻微偏灰的自然监控成像色调，"
    "镜头光学质感柔和自然、非CG渲染、非卫星拼接图，路侧水马与锥桶略带使用旧化灰尘感，无水印"
)

# ---------------------------------------------------------------- 视角（80% 陡斜 50°~70° + 20% 近垂直 82°~86°）
VIEWS = [
    (
        "steep_oblique",
        "无人机巡检斜俯拍，俯角约52度，中焦航拍镜头透视自然平直，道路纵向延伸，"
        "画幅顶边仍是远处的路面与街景，整幅画面完全被道路、路侧设施与地面景物填满",
        20,
    ),
    (
        "steep_oblique",
        "无人机巡检陡斜俯拍，俯角约58度，标准航拍镜头斜向俯瞰路段与两侧环境，"
        "可见车辆、围挡与行道树的自然侧面层次，整幅画面上下左右全部被地面景物填满",
        20,
    ),
    (
        "steep_oblique",
        "无人机巡检大倾角斜俯拍，俯角约65度，中焦航拍镜头平直俯瞰道路与路缘环境，"
        "画面四周全部被路面、建筑屋顶边缘或路侧地面铺满",
        20,
    ),
    (
        "steep_oblique",
        "无人机巡检强斜俯拍，俯角约70度，标准航拍镜头俯瞰道路横断面与周边环境，"
        "整幅画幅完全被地面与路侧景物铺满",
        20,
    ),
    (
        "near_vertical",
        "无人机高空近垂直俯拍，俯角约82度，标准航拍镜头向下俯瞰道路横断面，车道线近乎平行，"
        "整幅画面四周全部被路面与路侧地面铺满",
        10,
    ),
    (
        "near_vertical",
        "无人机高空近垂直俯拍，俯角约86度，中焦航拍镜头向下俯瞰路面与路侧环境，"
        "车道线基本平行，整幅画面完全被地面铺满",
        10,
    ),
]

VIEW_LABELS = {
    "steep_oblique": "陡斜俯拍(52°~70°)",
    "near_vertical": "近垂直俯拍(82°~86°)",
}

# ---------------------------------------------------------------- 场景群与高度（高速 1/4，城/县/乡 3/4）
SCENE_GROUPS = ("HW", "CT", "CO", "RU")
SCENE_LABELS = {
    "HW": "HW·高速公路",
    "CT": "CT·城市道路",
    "CO": "CO·县城/乡镇街道",
    "RU": "RU·乡村道路",
}

ALTITUDES = {
    "HW": ["飞行高度离地约60米", "飞行高度离地约70米", "飞行高度离地约80米",
           "飞行高度离地约90米", "飞行高度离地约100米"],
    "CT": ["飞行高度离地约35米", "飞行高度离地约45米", "飞行高度离地约55米",
           "飞行高度离地约65米", "飞行高度离地约75米"],
    "CO": ["飞行高度离地约30米", "飞行高度离地约40米", "飞行高度离地约50米",
           "飞行高度离地约60米", "飞行高度离地约65米"],
    "RU": ["飞行高度离地约30米", "飞行高度离地约40米", "飞行高度离地约50米",
           "飞行高度离地约60米"],
}

# Z4 管井局部小抢修目标偏小，高度锁在 30~45m 保证真实物理比例下自然可见
Z4_ALTITUDES = ["飞行高度离地约30米", "飞行高度离地约35米", "飞行高度离地约40米", "飞行高度离地约45米"]

# ---------------------------------------------------------------- 施工形态（长条形仅 15%，其余 85% 为小范围作业）
ZONE_TYPES = ("Z1", "Z2", "Z3", "Z4", "Z5", "Z6")
ZONE_LABELS = {
    "Z1": "Z1·小块坑槽修补(贴边小范围)",
    "Z2": "Z2·锥桶局部维修(灌缝/铣刨/破损)",
    "Z3": "Z3·管线开挖短段(靠边围挡+沟槽)",
    "Z4": "Z4·管井路边小抢修(皮卡+小围蔽)",
    "Z5": "Z5·长条形车道封闭(摊铺/铣刨)",
    "Z6": "Z6·水泥路面板块破除重浇",
}

# 场景 × 施工形态配额（合计 1400）：
#   场景：HW 350(25%) / CT 420(30%) / CO 350(25%) / RU 280(20%)
#   形态：Z1 368(26.3%) / Z2 315(22.5%) / Z3 217(15.5%) / Z4 136(9.7%) / Z5 210(15.0%) / Z6 154(11.0%)
QUOTA_MATRIX = {
    "HW": {"Z1": 105, "Z2": 105, "Z5": 140},
    "CT": {"Z1": 91, "Z2": 70, "Z3": 105, "Z4": 84, "Z5": 70},
    "CO": {"Z1": 88, "Z2": 70, "Z3": 70, "Z4": 52, "Z6": 70},
    "RU": {"Z1": 84, "Z2": 70, "Z3": 42, "Z6": 84},
}

# ---------------------------------------------------------------- 道路骨架（带材质标签 asphalt / cement，绝不混拼）
SKELETONS = {
    "HW": [
        ("asphalt", "中国双向分离式高速公路长直路段，中央绿化隔离带连续，单向三条灰黑色沥青机动车道，"
                    "车道间为白色虚线分隔线，最外侧为一条连续白色实线边缘线，实线外侧为应急车道与波形梁护栏"),
        ("asphalt", "中国高速公路缓弯路段，两侧为丘陵与农田，单向两条略带行车磨损的沥青机动车道，"
                    "车道间为白色虚线分隔线，最外侧为一条连续白色实线边缘线，外侧为硬路肩与波形梁护栏"),
        ("asphalt", "中国高速公路高架桥段，桥面外侧为混凝土护栏，单向三条灰色沥青机动车道，"
                    "车道间为白色虚线分隔线，最外侧为一条连续白色实线边缘线，桥下可见地面道路与厂房屋顶"),
        ("asphalt", "中国高速公路互通附近主线路段，单向四条沥青机动车道，车道间为白色虚线分隔线，"
                    "最外侧为一条连续白色实线边缘线，路侧有出口匝道分流与草皮护坡"),
        ("asphalt", "中国山区高速公路路段，单向两条深灰色沥青机动车道，车道间为白色虚线分隔线，"
                    "最外侧为一条连续白色实线边缘线，护栏外侧为山体边坡与灌木"),
    ],
    "CT": [
        ("asphalt", "中国城市主干道，双向六车道略带磨损的灰黑色沥青路面，中央设绿化隔离带，车道间为白色虚线，"
                    "外侧为非机动车道、行道树与浅灰地砖人行道"),
        ("asphalt", "中国城市十字交叉路口附近路段，双向四车道旧化灰黑沥青路面漆有斑马线、导向箭头与停止线，"
                    "路口四角为人行道、行道树与多层沿街楼顶边缘"),
        ("asphalt", "中国城市次干道，双向四车道略显老旧的灰色沥青路面，中间为黄色双实线，"
                    "两侧路边停着家用轿车，外侧为人行道与行道树"),
        ("asphalt", "中国城市新区大道，双向六车道灰黑色沥青路面，机非隔离绿化带连续，两侧为小区围墙与建筑屋顶边缘"),
        ("asphalt", "中国老城区城市街道，双向两车道灰黑沥青路面带有零星旧修补印，两侧紧贴多层旧住宅楼屋顶与架空电线"),
    ],
    "CO": [
        ("asphalt", "中国县城主街，双向两车道灰黑沥青路面带有零星旧补丁，两侧为多层商住楼屋顶与遮阳棚，"
                    "路边停着一排电动车和家用轿车"),
        ("asphalt", "中国县城环城路，双向四车道灰色沥青路面，路侧有绿化带与居民楼屋顶边缘"),
        ("asphalt", "中国乡镇过境省道穿镇路段，双向两车道略带车辙磨损的沥青路面，路肩为碎石，两侧是临街自建房平屋顶"),
        ("cement", "中国乡镇集镇街道，整体为浅灰色水泥混凝土路面并带有规则横向板块接缝与细裂缝，"
                   "两侧是两三层自建房平屋顶与路边小摊"),
        ("cement", "中国县城老城区支路，整条道路为浅灰色旧水泥混凝土路面，两侧是老式居民楼屋顶、电线杆与路边停放的电动车"),
    ],
    "RU": [
        ("cement", "中国乡村水泥路，宽约五米的浅灰色混凝土路面带有横向伸缩缝，两侧为农田、水渠与成排杨树"),
        ("cement", "中国村庄内部道路，整条路为浅灰色水泥混凝土路面，两侧是红砖围墙、农家平房屋顶与院落"),
        ("cement", "中国丘陵地区乡道，浅灰色水泥混凝土路面沿山脚延伸，一侧为梯田，一侧为灌木草坡"),
        ("asphalt", "中国乡村双车道县道，略显褪色的灰色沥青路面中间有磨损白色虚线，两侧为农田与零散农家院落屋顶"),
    ],
}

# ---------------------------------------------------------------- 偏心贴边落位 + 占道判据（彻底消除居中孤岛）
POSITIONS = {
    "HW": [
        ("画面中下部偏右的最右侧行车道内", "施工区域侵入最外侧白色实线以内的行车道，相邻车道保持畅通"),
        ("画面中上部偏右的最右侧行车道内", "施工区域侵入最外侧白色实线以内的行车道，左侧车道正常通行"),
        ("画面中部偏左的靠中央隔离带最内侧行车道内", "施工区域占用最内侧行车道，外侧车道车辆正常通过"),
        ("画面中下部偏右的最右侧两条行车道边沿", "施工区域侵入最外侧白色实线以内并占道作业，开放车道车辆有序通行"),
    ],
    "CT": [
        ("画面中下部偏右、紧贴人行道与路缘石的最外侧机动车道内", "施工区域占用最外侧机动车道，内侧车道车辆顺畅通过"),
        ("画面中部偏左、靠路缘石一侧的外侧机动车道内", "施工区域占用外侧机动车道，相邻车道车辆减速绕行"),
        ("画面中上部偏右、靠近路口停止线前方的右侧车道内", "施工区域占用进口机动车道一侧，车辆提前并入相邻车道"),
        ("画面中下部偏左、紧贴中央绿化隔离带的内侧车道内", "施工区域占用内侧机动车道，外侧车道车辆正常通行"),
        ("画面中部偏右、靠近路口转角一侧的机动车道边沿", "施工区域占用路口一侧机动车道，车辆从另一侧绕行通过"),
    ],
    "CO": [
        ("画面中下部偏右、紧靠路边商铺一侧的车道上", "施工区域占用靠边半幅机动车道，车辆从另一侧减速避让通过"),
        ("画面中部偏左、贴近路缘石一侧的车道内", "施工区域占用外侧半幅路面，对向与同向车辆从另半幅交替通过"),
        ("画面中上部偏右、靠近街口一侧的车道边沿", "施工区域占用街口一侧车道，车辆减速绕行"),
        ("画面中下部偏左、靠近路边树池与电线杆一侧的机动车道上", "施工区域占用靠边车道，剩余路面供车辆缓慢通行"),
    ],
    "RU": [
        ("画面中下部偏右、紧靠道路一侧边缘的半幅路面上", "施工区域占用半幅路面，另一侧半幅路面留给车辆减速通过"),
        ("画面中部偏左、贴近路边草丛与路肩的半幅路面上", "施工区域占用靠边半幅路面，车辆从另一侧缓慢绕行"),
        ("画面中上部偏右、靠近村口岔路边缘的路面上", "施工区域占用主路靠边一侧，车辆从岔路外侧避让通过"),
        ("画面中下部偏左、缓弯靠内侧边缘的半幅路面上", "施工区域占用弯道内侧半幅路面，车辆从外侧减速通过"),
    ],
}

# ---------------------------------------------------------------- 施工形态（按材质区分，1:1 小轿车尺度锚定，不规则围蔽，工人站干地）
ZONES = {
    ("Z1", "asphalt"): [
        "四五个褪色红白水马和两三个锥桶半围出一块紧贴车道边沿的小范围破修点，占地面积只约一辆小轿车大小，"
        "坑槽切口略显参差、露出黄褐色碎石基层，与周边深灰旧沥青色差明显，两名穿橙色反光背心的工人站在坑槽外沿干燥路面上用铁锹填料",
        "五六个红白交通锥桶斜着围出一小片约半个到一个车位大小的不规则沥青修补区，"
        "刚摊铺压实的新沥青补丁呈乌黑色，与周围发灰褪色的旧沥青对比鲜明，一名工人站在干路面上推着小型手扶振动压路机压边",
        "几块沾灰的黄色塑料水马三面挡在路侧车道上，围出宽度不超过单条车道的小块修补点，"
        "旧沥青已被凿开成参差破损坑面、露出潮湿深褐色碎石底，坑边放着一台小型平板夯，两名工人站在坑边清理碎料",
        "六七个锥桶围着一小块略呈不规则多边形的新补黑色沥青补丁，大小与旁边经过的小轿车相当，"
        "补丁边缘喷涂着一圈暗褐色粘层油、与浅灰旧沥青分界清晰，一名工人站在补丁外侧用铁耙修整边角",
    ],
    ("Z1", "cement"): [
        "五六个红白锥桶和两段拉绳半围出靠路边的一小块破修点，面积只约半个到一个小轿车车位，"
        "破除后的水泥坑槽露出黄褐色泥土与碎石基层，与周边浅灰水泥路面色差强烈，两名工人站在未破除的水泥路面上用铁锹平整坑底",
        "四五个沾灰的红白水马靠路边围出一小块不规则修补区，宽度只占半条车道，"
        "坑槽内刚填补了一块乌黑色冷补沥青补丁，与周边发白的旧水泥路面反差显著，一名工人站在干水泥路上操作手扶小压路机",
        "几个略旧的黄色水马三面围住路边一小块约一辆小轿车长的破损水泥坑，"
        "坑内刚浇筑的新水泥呈湿润深灰色，与周边干燥浅白旧水泥色差明显，一名工人站在坑槽外沿干地上用长柄木抹子刮平",
        "六七个锥桶零散围着一块靠边凿开的水泥破损坑面，大小约一个小轿车车位，"
        "坑内露出黄褐色泥土与碎水泥块、与周边浅灰水泥路面色差明显，一名工人站在干路面上用电镐修整坑壁",
    ],
    ("Z2", "asphalt"): [
        "七八个红白交通锥桶沿车道靠边斜向摆成简短导流，围出一小段宽不足单条车道的局部养护点，"
        "区内沥青纵横裂缝刚灌注黑色密封胶、形成醒目黑色粗条纹，一辆白色小型养护皮卡停在锥桶上游，一名工人站在干路面上持灌缝杆作业",
        "一组红白锥桶在靠边车道围出一小块局部铣刨点，大小约一辆小轿车长，"
        "路面表层被铣刨成粗糙深黑色凹面、与周边泛灰旧沥青对比明显，一台小型铣刨机停在凹槽一端",
        "五六个锥桶围着车道边缘一处局部塌陷破损，沥青碎裂翘起露出下方深褐色泥土与碎石，"
        "两名工人站在完好路面上拿着工具检查并清理碎块，旁边放着几袋黑色冷补料",
        "六个锥桶和一块牌面文字模糊不可辨的小型三角警示牌摆在车道一侧，围出约一个车位大小的切割修补点，"
        "沥青路面切出深色缝槽、缝边淌着浅灰白色切割泥浆痕迹，一台小型手推路面切割机停在干路面上",
    ],
    ("Z2", "cement"): [
        "六七个红白锥桶沿水泥路靠边摆开一小段，围出宽度不到半幅路的局部养护点，"
        "水泥板接缝与裂缝刚灌入黑色沥青密封胶、在浅灰水泥面上形成醒目的黑色折线条纹，一辆白色养护皮卡停在一端，工人站在路边作业",
        "五六个锥桶围着水泥路靠边一处破碎塌陷点，面积不到一个车位，破损处露出黄褐色土层与碎石，"
        "一名工人站在完好水泥路面上使用电镐破碎松动边角，旁侧放着一台小型发电机",
        "六个锥桶和一块文字模糊不可辨的警示牌摆在路边，围出约半个车位大小的局部切割点，"
        "浅灰水泥面上切出深色切缝，切缝一侧流淌着灰白色湿润泥浆印，一台手推切割机停在切缝旁",
    ],
    ("Z3", "asphalt"): [
        "几块绿色装配式围挡紧贴路边搭出一段窄短作业区，宽约半条到一条车道、长约两辆小轿车，"
        "围挡内沥青路面被挖开一条窄沟槽，露出湿润的黄褐色泥土与一截黑色管道，一台小型履带挖掘机停在沟边作业",
        "蓝白相间的彩钢围挡靠路缘围出一小段管线抢修区，宽度不超单条车道、长约两三辆小轿车，"
        "区内挖出深褐色土沟、沟底可见灰色水泥管与少量积泥水，一名工人站在沟边干地上配合一台小型挖掘机施工",
        "几块略旧的红白水马与护栏靠路边围出一小段回填作业区，长约两辆小轿车，"
        "沥青路面被切开后回填成一条明显的黄褐色泥土与碎石窄带，与旁边深灰沥青界线分明，一台手扶压路机停在回填带一端",
        "黄黑相间的装配式围挡靠路边围出短段矩形作业区，宽约一条车道，"
        "区内挖开窄电缆沟露出黄褐色土层与黑色电缆，沟边堆着一小堆黄沙，两名工人站在沟边干地上施工",
    ],
    ("Z3", "cement"): [
        "几块蓝白彩钢围挡靠路边围出一小段管线开挖点，只占半幅水泥路、长约两辆小轿车，"
        "水泥路面被破开挖出窄沟槽，露出湿润的黄褐色土层和橙色管线，一台小型挖掘机停在沟槽一端",
        "红白水马与铁皮护栏靠路缘围出一小段回填作业区，宽约半幅路、长约两辆小轿车，"
        "水泥路切开处回填着一条明显的黄褐色土石窄带，与两侧浅灰水泥面色差强烈，两名工人站在干水泥路上用铁锹整平",
        "几块绿色围挡紧贴路边围出短段维修区，只占半幅水泥路面，"
        "区内挖开一条浅沟露出黄褐色泥土与水管，沟边放着几块破除的碎水泥块，一名工人站在沟边施工",
    ],
    ("Z4", "asphalt"): [
        "四五个沾灰的红白塑料水马紧靠车道边缘围出一个仅约半个车位大小的小型管井抢修点，"
        "一辆白色市政抢修皮卡紧停在水马一端，围蔽内井盖旁一小块沥青路面被破除露出黄褐色回填土与深色湿痕，"
        "两名穿反光背心的工人站在干路面上在井边检修",
        "五六个红白锥桶紧贴路边围住一小块面积小于一辆小轿车的市政管井维修点，"
        "旁边停着一辆市政工程面包车，围蔽内井口周边刚补浇了一小块湿润的浅灰色方形水泥，与周边深灰沥青对比清晰，一名工人站在干沥青路面上收拾工具",
        "四五个黄色水马靠车道边沿三面围出一处约半个车位大小的局部井周修补点，"
        "一辆黄色小型工程皮卡闪着警示灯停在旁侧，水马内井周破损处刚填补了乌黑发亮的新沥青小块，地面带有一小滩暗色抽水湿痕，两名工人站在车旁干地上作业",
    ],
    ("Z4", "cement"): [
        "四五个红白水马紧靠路边围出一处仅约半个车位大小的小型管井维修点，"
        "一辆白色市政工程皮卡停在紧邻水马一侧，水马内井周破除出一小块不规则浅坑露出黄褐色泥土与碎石，"
        "与浅灰水泥路面对比明显，两名工人站在坑边干水泥地上作业",
        "五六个红白锥桶贴着路边围出一小片不及一辆小轿车大的管井抢修点，"
        "旁边停着一辆小型市政面包车，锥桶内井口旁刚重浇了一小块深灰湿润新水泥，旁边放着一台小型抽水泵与软管，路面带有一小片暗色泥水痕",
        "几个沾灰的黄色水马靠边围住一处面积很小、不到一个车位的局部井边修补点，"
        "一辆小型工程皮卡停在旁侧，井周破除处露着深褐色潮湿基层与少量碎水泥块、与周边浅灰水泥色差明显，一名工人站在干水泥路上施工",
    ],
    ("Z5", "asphalt"): [
        "红白交通锥桶沿车道边缘排成一长列并设上游斜向导流段，封闭出一段长条形作业带，"
        "带内刚摊铺的新沥青乌黑发亮、与两侧发灰旧沥青对比强烈，一台沥青摊铺机与后方一台双钢轮压路机正在作业，两名工人站在边缘配合",
        "上游锥桶斜向导流、后方连续水马封闭出一段单车道长条作业带，"
        "带内路面已铣刨成粗糙深黑色凹面、布满平行铣刨纹，一台道路铣刨机正向配合的自卸卡车输送铣刨料",
        "一列略旧的黄色水马沿车道封闭出一段长条形养护带，"
        "带内铣刨后的粗糙路面正洒布深褐色粘层油、与周边泛白旧沥青色差鲜明，一辆沥青洒布车缓慢前行",
        "锥桶与水马交替沿车道封闭出一段长条形施工带，带内半段铺着乌黑新沥青、半段仍是粗糙深黑铣刨面，"
        "新旧交界清晰，一台双钢轮压路机停在交界附近，两名工人站在干路面上清扫边沿",
    ],
    ("Z6", "cement"): [
        "六七个红白锥桶与警戒带靠道路一侧围出一块只占半幅路、长约一辆小轿车的板块破除区，"
        "单块破损水泥板已被凿除、露出黄褐色碎石基层，一角堆着少量破除的碎水泥块，一台小型挖掘机停在完好半幅路边缘协助装料",
        "几块沾灰的红白水马靠边围出一块约一辆小轿车大小的半幅路面板重浇区，"
        "区内刚浇筑的新混凝土呈湿润深灰色并局部盖着透明薄膜，与周边干燥发白的旧水泥路面色差显著，一名工人站在未破除一侧干路面上整平边沿",
        "五六个锥桶与两块水马半围出靠路边的一小块半幅水泥板维修区，长约四五米，"
        "破除后的浅坑露出黄褐色碎石垫层并铺着一层交叉钢筋网，与浅灰旧水泥路面对比明显，两名工人站在坑外干水泥路上绑扎钢筋",
        "几个锥桶沿道路一侧围出一块约一个车位半大小的新浇筑水泥板块，"
        "板块表面覆盖着湿润的深灰色土工布养护、四周压着几块砖头，颜色比周边干燥浅灰水泥路面深得多，边角堆着少量砂石",
    ],
}

# ---------------------------------------------------------------- 克制不对称的局部边缘脏乱（不加额外车辆、不画黑泥环）
MESSES = [
    "施工点出车一侧的路面沾着几道浅淡的车轮泥印和零星碎石屑，边缘略显灰蒙",
    "围挡靠路边一角堆着一小堆砂石和少量碎路面块，旁侧路面蒙着薄薄一层灰尘",
    "作业点紧挨边缘一侧的路面上散落着少量碎渣与干涸的浅灰水渍，显得自然杂乱",
    "施工切口旁侧路面残留着些许切割灰浆印与零星碎料，靠路缘一带略微沾灰",
    "作业区靠路边一角放着两把铁锹和两三个备用锥桶，周边路面带出少量浅淡泥灰印",
    "破修区域下风一侧的地面沾着零星黄土屑与暗色水痕，顺着绕行车道带出几道淡淡轮胎印",
]

# ---------------------------------------------------------------- 真实车流绕行交互（紧邻施工区过车，兼作 1:1 比例尺）
TRAFFICS = {
    "HW": [
        "紧邻施工区外侧的开放车道上正有两辆小轿车和一辆货车减速有序驶过，车流自然连续",
        "开放车道上有几辆小轿车保持车距紧贴锥桶一侧通过，施工段上游立着一块文字模糊不可辨的提示牌",
        "相邻车道上一辆大货车和两辆白色小轿车正驶过施工点旁，路侧护栏与绿化带连续自然",
        "车流在施工段前顺畅并入开放车道，数辆家用轿车与厢式货车正从作业区旁通过",
    ],
    "CT": [
        "紧邻施工点的相邻车道上有两三辆小轿车和一辆公交车正减速紧贴围蔽外侧绕行通过，人行道上有零星行人",
        "车辆在施工点前减速并线绕行，旁边车道上小轿车与骑行电动车紧挨作业区边缘驶过，路边停着几辆家用轿车",
        "旁边车道上有出租车和两辆家用轿车正从施工点旁缓慢通过，非机动车道上有外卖电动车经过，两侧楼顶边缘入画",
        "几辆小轿车排队减速从施工区另一侧避让通过，路口斑马线附近有零星步行市民与电动车",
    ],
    "CO": [
        "旁边半幅路面上有一辆小轿车和两辆电动车正减速紧贴施工区外侧绕行通过，路边商铺前停着几辆电动车",
        "一辆家用轿车与一辆电动三轮车正缓慢避让施工点驶过，两侧自建房屋顶、电线杆与零星行人自然入画",
        "紧挨施工点另一侧有一辆面包车和骑车居民缓慢通过，路边停着两三辆家用轿车",
        "两辆小轿车先后减速从剩余半幅路面绕过施工区，沿街商铺与行道树真实自然",
    ],
    "RU": [
        "一辆家用小轿车正减速从剩余半幅路面紧贴施工边缘缓慢绕行通过，路旁是农田、水渠与成排树木",
        "一辆农用三轮车与一名骑电动车的村民正从施工点另一侧缓慢避让通过，两侧农家院落屋顶入画",
        "一辆白色小货车缓慢驶过施工区旁的半幅路面，路侧草丛、田埂与院墙真实自然",
        "两辆小轿车一前一后减速从剩余半幅路面绕行通过，周边乡村田野与平房屋顶自然入画",
    ],
}

# ---------------------------------------------------------------- 光照天气（阴天/多云 40%、温和晴天 25%、雨后 20%、柔光下午 5%、夜间 10%）
LIGHTS = [
    ("overcast", "阴天均匀柔和的漫射自然光，光照平缓无硬影，车辆与水马底部呈自然接触暗影", 20),
    ("overcast", "多云天气平实柔和的自然昼光，云层漫反射均匀照亮路面与路侧景物，反差克制写实", 20),
    ("sunny", "晴天上午温和的自然日光，物体在路面投下适度斜影，影向统一自然，色彩克制不艳丽", 13),
    ("sunny", "晴天白天自然日光，阳光柔和不刺眼，阴影适中自然，整体保持真实巡检的平实色调", 12),
    ("wet", "雨后阴天路面微湿，局部残留浅积水与暗色湿痕，标线与微湿路面带有克制反光", 10),
    ("wet", "小雨刚停的阴天漫射光，路面整体微潮发暗，车轮经过处留有淡湿痕，施工泥土更显湿润", 10),
    ("dusk", "晴转多云下午偏暖柔和自然光，光线略微偏暖，阴影柔和适度，色调克制写实", 5),
    ("night", "夜间路灯暖黄色照明，施工区域点亮白色施工照明灯与黄色警示灯，过往车辆车灯在路面留下自然光斑", 5),
    ("night", "夜间道路施工，作业区旁架设的便携照明灯照亮局部施工区域，锥桶反光条在车灯下清晰可见", 5),
]

LIGHT_LABELS = {
    "overcast": "阴天/多云(40%)",
    "sunny": "温和晴天(25%)",
    "wet": "雨后微湿(20%)",
    "dusk": "下午柔暖光(5%)",
    "night": "夜间施工照明(10%)",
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
        perm = sorted(range(len(seq)), key=lambda i: _hash01(f"road_v2|{axis}|in|{g}|{i}"))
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
            score = (targets[g] * step - used[g], _hash01(f"road_v2|{axis}|pick|{step}|{g}"))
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
    perm = sorted(range(count), key=lambda i: _hash01(f"road_v2|{axis}|{i}"))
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
                _hash01(f"road_v2_pick|{step}|{s}|{z}"),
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


def _assemble_prompt(view_text, alt, skeleton_text, pos, zone, mess, traffic, light_text):
    pos_text, occupy_text = pos
    return (
        f"{view_text}，{alt}。"
        f"{skeleton_text}；在{pos_text}正在进行局部道路施工，{zone}，{occupy_text}；{mess}；{traffic}。"
        f"{light_text}。"
        f"{PHOTO_TAIL}。"
    )


def _eligible_skeletons(scene_group, zone_type):
    """按施工形态筛选材质兼容的道路骨架：Z6 仅配水泥路，Z5 仅配沥青路，其余全配。"""
    skels = SKELETONS[scene_group]
    if zone_type == "Z6":
        return [sk for sk in skels if sk[0] == "cement"]
    if zone_type == "Z5":
        return [sk for sk in skels if sk[0] == "asphalt"]
    return skels


def _build_all_items():
    total = COUNTS["road_construction"]
    global_views = _weighted_interleaved_slots("view", VIEWS, total)
    global_lights = _weighted_interleaved_slots("light", LIGHTS, total)
    global_messes = _uniform_slots("mess", MESSES, total)

    raw_buckets = {}
    for s in SCENE_GROUPS:
        s_total = sum(QUOTA_MATRIX[s].values())
        s_pos = _uniform_slots(f"{s}_pos", POSITIONS[s], s_total)
        s_traf = _uniform_slots(f"{s}_traf", TRAFFICS[s], s_total)
        cursor = 0
        for z, q in QUOTA_MATRIX[s].items():
            elig_skels = _eligible_skeletons(s, z)
            z_skels = _uniform_slots(f"{s}_{z}_skel", elig_skels, q)
            alt_pool = Z4_ALTITUDES if z == "Z4" else ALTITUDES[s]
            z_alts = _uniform_slots(f"{s}_{z}_alt", alt_pool, q)

            # 按每条骨架的实际材质分别从对应材质池抽施工描述，保证 100% 材质一致
            surf_indices = {}
            for i, (surf, _) in enumerate(z_skels):
                surf_indices.setdefault(surf, []).append(i)
            z_descs = [None] * q
            for surf, idxs in surf_indices.items():
                descs = _uniform_slots(f"{s}_{z}_{surf}_zone", ZONES[(z, surf)], len(idxs))
                for pos_i, desc in zip(idxs, descs):
                    z_descs[pos_i] = desc

            bucket = []
            for i in range(q):
                surf, skel_text = z_skels[i]
                bucket.append({
                    "scene_group": s,
                    "zone_type": z,
                    "surface": surf,
                    "skeleton": skel_text,
                    "pos": s_pos[cursor],
                    "alt": z_alts[i],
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
        s, z = e["scene_group"], e["zone_type"]
        alt_pool = Z4_ALTITUDES if z == "Z4" else ALTITUDES[s]

        prompt = _assemble_prompt(view_text, alt, e["skeleton"], pos, e["zone"], mess, traffic, light_text)
        if prompt in seen:  # 极少数撞车：依次换高度 / 落位 / 交通直到唯一
            found = False
            for alt_try in alt_pool:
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
            "zone_type": z,
            "surface": e["surface"],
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
    # v1 试跑踩坑词（诱发居中沙盘、巨型放大、过锐强反差与穿帮长影）
    "路面正中央", "一眼可辨", "轮廓完整", "首尾相连",
    "色彩写实通透", "阴影短而清晰", "拉出长而柔和的影子",
)
_TRACE_WORDS = ("色差", "对比", "反差", "界线分明", "醒目", "黄褐色", "深黑色", "乌黑",
                "深褐色", "灰白色", "深灰", "暗色", "深得多", "分界清晰", "清晰")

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

_expected_views = {"steep_oblique": 1120, "near_vertical": 280}
for _vk, _vv in _expected_views.items():
    _n = sum(1 for x in ALL_ITEMS if x["view_type"] == _vk)
    if _n != _vv:
        raise ValueError(f"视角 {_vk} 配额异常：预期 {_vv}，实际 {_n}")

_small_slice = ALL_ITEMS[:SMALL_COUNT]
for _key, _all, _name in (("scene_group", SCENE_GROUPS, "场景群"), ("zone_type", ZONE_TYPES, "施工形态"),
                          ("light_type", LIGHT_LABELS, "光照"), ("view_type", VIEW_LABELS, "视角")):
    if len({x[_key] for x in _small_slice}) != len(_all):
        raise ValueError(f"--small 前 {SMALL_COUNT} 条未覆盖全部{_name}")

for _s, _skels in SKELETONS.items():
    for _surf, _sk in _skels:
        if _surf not in ("asphalt", "cement"):
            raise ValueError(f"非法材质标签：{_surf}")
        for _w in ("施工", "锥桶", "水马", "围挡"):
            if _w in _sk:
                raise ValueError(f"道路骨架混入施工词「{_w}」：{_sk}")
for _s, _plist in POSITIONS.items():
    for _p, _o in _plist:
        if "占用" not in _o and "侵入" not in _o:
            raise ValueError(f"落位缺少占道判据（占用/侵入）：{_o}")
for (_z, _surf), _descs in ZONES.items():
    for _d in _descs:
        if not any(w in _d for w in _TRACE_WORDS):
            raise ValueError(f"施工描述缺少强色差痕迹锚点：{_d}")

for _idx, _item in enumerate(ALL_ITEMS, 1):
    _p = _item["prompt"]
    if not any(k in _p for k in ("填满", "铺满")):
        raise ValueError(f"第 {_idx} 条缺少满幅地面视场锁定")
    if _item["surface"] == "cement":
        for _bad_m in ("碎沥青", "黑色沥青路面", "旧沥青"):
            if _bad_m in _p:
                raise ValueError(f"第 {_idx} 条水泥路混入沥青词「{_bad_m}」")
    if _item["zone_type"] == "Z6" and _item["surface"] != "cement":
        raise ValueError(f"第 {_idx} 条 Z6 必须绑定水泥路")
    for _bad in _FORBIDDEN_WORDS:
        if _bad in _p:
            raise ValueError(f"第 {_idx} 条混入禁用词「{_bad}」")
