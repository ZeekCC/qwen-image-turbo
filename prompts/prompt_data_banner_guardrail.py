# -*- coding: utf-8 -*-
"""横幅与道路护栏三类任务的提示词库。

结构参考《横幅及道路护栏提示词.md》：每类一个"视角与画质骨架 + 变量槽位"的模板，
变量池覆盖场景、光照、横幅尺寸与颜色、固定方式、破损形态等维度。

提示词按序号确定性轮转生成（sha256 派生偏移与步长），不依赖 random，
因此同一份数据文件永远得到同一批互不重复的提示词，服务器与本地结果一致。

三类任务：
    people_banner     人员拉横幅检测（离地约 50~70 米高空俯视、有人拉横幅、横幅与文字在画面中较小）
    banner_text       横幅及横幅文字识别（离地约 60~80 米高空俯视、机位与横幅固定位置相互独立、
                      文字可读，700 条文案互不相同）
    guardrail_damage  道路护栏破损检测（斜向穿插 / 正对交叉视角，单处与多处破损各占一半）
"""

from hashlib import sha256
from math import gcd

PER_CLASS = 700

TASK_NAMES = {
    "people_banner": "人员拉横幅检测",
    "banner_text": "横幅及横幅文字识别",
    "guardrail_damage": "道路护栏破损检测",
}
TASKS = list(TASK_NAMES)

# ---------------------------------------------------------------- 公共变量池

LIGHTS = [
    "晴朗白天自然日光",
    "清晨柔和阳光",
    "午后明亮光线",
    "阴天均匀漫反射光",
    "傍晚偏暖自然光",
    "树影斑驳的白天光线",
]

BANNER_COLORS = ["红色", "深红色", "蓝色", "宝蓝色", "黄色", "橙色"]
BANNER_LENGTHS = ["约3.5米", "约4米", "约5米", "约6米"]
BANNER_HEIGHTS = ["约0.7米", "约0.8米", "约0.9米"]

# ---------------------------------------------------------------- 第一类

PEOPLE_SCENES = [
    "城市主干道旁的人行道",
    "十字路口斑马线附近",
    "高架桥下辅路边",
    "公交站台旁空地",
    "城市中心广场",
    "公园步道旁",
    "高校操场边",
    "物流园区空地",
    "乡村水泥路旁",
    "商业街外侧",
    "社区小广场",
    "河堤绿道",
    "市政施工围挡外侧",
    "工业园主干道边",
]
PEOPLE_GROUPS = ["两名身穿日常便装的行人", "两名工作人员", "三名人员"]
PEOPLE_CAMERAS = [
    "无人机位于横幅侧前上方的高空斜俯视航拍",
    "无人机位于人员正前上方的高空斜俯拍",
    "无人机位于场地上空的高空斜向下俯拍",
]
PEOPLE_ALTITUDES = ["离地约50米", "离地约60米", "离地约70米"]
PEOPLE_PITCHES = ["俯角约45度", "俯角约50度", "俯角约55度", "俯角约60度"]

# ---------------------------------------------------------------- 第二类

TEXT_TREE_RAIL = [
    "两棵行道树树干之间",
    "公园矮护栏上",
    "小区铁艺围栏上",
    "绿化带金属护栏上",
    "路边景观围栏上",
]
TEXT_WALL_BRIDGE = [
    "沿街商铺外墙上",
    "学校教学楼墙面上",
    "市政施工围挡上",
    "人行天桥护栏上",
    "社区服务中心外墙上",
    "厂房外立面墙体上",
]
TEXT_HOLD_STAND = [
    "广场边缘空地",
    "社区宣传点旁",
    "道路绿化带旁",
    "公园入口广场",
    "集市外围空地",
]
TEXT_HOLDERS = ["两名人员手持拉平", "固定在金属支架上"]
TEXT_MODES = ["tree_rail", "wall_bridge", "hold_stand"]
TEXT_LENGTHS = ["约3.5米", "约4米", "约4.5米", "约5米"]
TEXT_HEIGHTS = ["约0.75米", "约0.8米", "约0.9米"]
TEXT_CAMERAS = [
    "无人机位于横幅斜前上方的高空俯拍",
    "无人机位于横幅正前上方的高空斜俯拍",
    "无人机位于横幅侧上方的高空向下俯拍",
]
TEXT_ALTITUDES = ["离地约60米", "离地约70米", "离地约80米"]
TEXT_PITCHES = ["俯角约50度", "俯角约55度", "俯角约60度", "俯角约65度", "俯角约70度"]
# 第二类文案相对第一类错开 17 条，避免两类横幅文字一一对应
TEXT_OFFSET = 17

# ---------------------------------------------------------------- 第三类

GUARDRAIL_ROADS = [
    "双向四车道城市柏油马路",
    "双向六车道城市主干道",
    "双向八车道城市大道",
    "老城区街道",
    "临近十字路口的城市道路",
    "设有绿化带的城市快速路辅道",
    "商业区周边城市道路",
    "住宅区门前城市主路",
]
GUARDRAIL_TYPES = [
    "白色金属栅栏式中心护栏",
    "银灰色钢制中心分隔护栏",
    "城市道路中央金属隔离护栏",
]
# 视角必须与护栏斜向交叉或正对，禁止与护栏平行延伸
GUARDRAIL_CAMERAS = [
    "无人机斜向穿插俯拍视角，航线与道路中央护栏呈斜角交叉，清晰展现护栏破损处",
    "无人机正对交叉方向斜向下俯拍，镜头朝向与中央分隔护栏呈较大夹角而非平行延伸",
    "无人机迎面斜切俯拍视角，从斜前方正对着中央护栏与破损位置拍摄，空间纵深感强",
    "无人机高空斜角交叉航拍，画面对角线穿过道路中央分隔带，突出护栏破损细节",
]
# {guardrail} 由 GUARDRAIL_TYPES 填充，保证每条提示词的护栏类型都参与去重
DAMAGE_SINGLE = [
    "一段{guardrail}出现明显破损，局部栏杆断裂歪斜并缺失一截缺口，露出缺口处的路面或隔离墩",
    "{guardrail}发生局部撞击变形与断裂，护栏向一侧凹陷错位",
    "道路中心的{guardrail}出现一处明显断裂缺口，边缘立柱倾斜，露出缺口处路面",
    "中央分隔带上的{guardrail}局部受损，数根竖杆折断缺失，横梁弯曲变形",
]
DAMAGE_MULTI = [
    "沿着道路中央分隔带的不同位置，可以看到{guardrail}存在多处破损，"
    "包括一处向一侧倾斜变形、另一处竖杆断裂缺失以及远处一段受损扭曲",
    "{guardrail}存在两处破损点，一处护栏断裂形成缺口，另一处护栏被撞歪斜、局部部件脱落",
    "道路中央的{guardrail}沿线多处损坏，既有局部栏杆断裂缺失，也有另一段护栏明显弯曲变形",
]

# ---------------------------------------------------------------- 横幅文案（700 条互不相同）

# 10 个主题类别 × 7 个主题 × 10 个配套倡议 = 700 条两段式横幅文案。
# 倡议按类别配对，避免"关爱老年人 警钟长鸣"这类语义不搭的组合。
SLOGAN_GROUPS = [
    (
        ["安全生产", "建筑施工安全", "高处作业安全", "有限空间作业", "动火作业安全",
         "特种设备安全", "职业健康防护"],
        ["人人有责", "警钟长鸣", "预防为主", "常抓不懈", "落到实处",
         "从我做起", "时刻记心间", "重于泰山", "杜绝违章", "平安回家"],
    ),
    (
        ["消防安全", "森林防火", "电动车充电安全", "燃气安全", "用电安全",
         "畅通生命通道", "火灾隐患排查"],
        ["人人有责", "警钟长鸣", "预防为主", "常抓不懈", "从我做起",
         "时刻记心间", "严禁占用", "防患未然", "共筑防线", "守护万家平安"],
    ),
    (
        ["文明出行", "交通安全", "严禁酒驾醉驾", "严禁违规停车", "礼让斑马线",
         "一盔一带", "文明乘车"],
        ["平安回家", "人人有责", "从我做起", "遵守规则", "文明伴我行",
         "减速慢行", "拒绝违法", "生命至上", "安全第一", "警钟长鸣"],
    ),
    (
        ["垃圾分类", "低碳生活", "绿色发展", "保护水资源", "严禁乱扔垃圾",
         "河道保护", "守护蓝天碧水"],
        ["从我做起", "人人参与", "共建共享", "携手同行", "共同守护",
         "始于足下", "功在当代", "利在千秋", "久久为功", "绿色同行"],
    ),
    (
        ["文明城市", "社区治理", "文明养宠", "文明祭扫", "文明餐桌",
         "志愿服务", "邻里和睦"],
        ["共建共享", "人人参与", "从我做起", "携手同行", "树立新风",
         "传递温暖", "弘扬新风", "争做文明人", "共建美好家园", "久久为功"],
    ),
    (
        ["防汛备汛", "防灾减灾", "应急演练", "防溺水", "预防电信诈骗",
         "远离毒品", "防范邪教"],
        ["人人有责", "警钟长鸣", "预防为主", "时刻记心间", "珍爱生命",
         "远离危险", "提高警惕", "共筑防线", "从我做起", "守护平安"],
    ),
    (
        ["全民健身", "合理膳食", "控烟限酒", "心理健康", "近视防控",
         "预防疾病", "关爱老年人"],
        ["人人参与", "从我做起", "共享健康", "养成习惯", "持之以恒",
         "关爱自己", "守护家人", "科学生活", "远离不良习惯", "乐享生活"],
    ),
    (
        ["优化营商环境", "诚信经营", "质量提升", "创新驱动", "招商引资",
         "就业创业", "乡村振兴"],
        ["助力发展", "共建共享", "落到实处", "久久为功", "携手同行",
         "争创一流", "赋能未来", "共同参与", "优化服务", "激发活力"],
    ),
    (
        ["尊法学法守法用法", "民法典宣传", "维护国家安全", "国防教育", "保密工作",
         "扫黑除恶", "廉洁家风"],
        ["人人有责", "深入人心", "落到实处", "从我做起", "警钟长鸣",
         "共同维护", "弘扬正气", "筑牢防线", "依法办事", "守护家园"],
    ),
    (
        ["春节", "元宵节", "清明节", "劳动节", "端午节", "中秋节", "国庆节"],
        ["欢度佳节", "祝福万家", "文明过节", "平安过节", "阖家幸福",
         "弘扬传统", "传承文化", "喜庆祥和", "共享团圆", "致敬劳动者"],
    ),
]

TEXTS = [f"{topic} {action}" for topics, actions in SLOGAN_GROUPS for topic in topics for action in actions]

# ---------------------------------------------------------------- 确定性选择

def _index(seq, task, axis, size):
    """逐轴确定性轮转：偏移与步长由 sha256 派生，步长与 size 互质保证遍历全部取值。"""
    raw = sha256(f"{task}|{axis}".encode("utf-8")).digest()
    offset = int.from_bytes(raw[:4], "big") % size
    step = int.from_bytes(raw[4:8], "big") % size or 1
    while gcd(step, size) != 1:
        step = (step + 1) % size or 1
    return (seq * step + offset) % size


def _pick(seq, task, axis, values):
    return values[_index(seq, task, axis, len(values))]


def _hash01(text):
    return int(sha256(text.encode("utf-8")).hexdigest()[:12], 16) / 16 ** 12


# ---------------------------------------------------------------- 三类模板

def _make_people(seq):
    """人员拉横幅：高空俯视、有人双手拉横幅、横幅与文字在画面中较小。"""
    text = TEXTS[seq % len(TEXTS)]
    return (
        f"{_pick(seq, 'people_banner', 'camera', PEOPLE_CAMERAS)}，"
        f"{_pick(seq, 'people_banner', 'altitude', PEOPLE_ALTITUDES)}，"
        f"{_pick(seq, 'people_banner', 'pitch', PEOPLE_PITCHES)}，画面视野开阔。"
        f"在{_pick(seq, 'people_banner', 'scene', PEOPLE_SCENES)}上，"
        f"{_pick(seq, 'people_banner', 'group', PEOPLE_GROUPS)}正双手拉着一条"
        f"长{_pick(seq, 'people_banner', 'length', BANNER_LENGTHS)}、"
        f"宽{_pick(seq, 'people_banner', 'height', BANNER_HEIGHTS)}的"
        f"{_pick(seq, 'people_banner', 'color', BANNER_COLORS)}布质横幅，"
        f"横幅上有印刷文字“{text}”，布面带有自然风吹褶皱。"
        "横幅整体在画面中较小，长度约占画面宽度的25%至35%，不横贯整幅画面；"
        "文字随之较小，单个汉字高度约占画面高度的1.5%至2.5%，能看出有字即可；"
        "横幅和人员四周保留充足的地面与周围环境，包含车辆、树木、路面、建筑或行人，"
        f"{_pick(seq, 'people_banner', 'light', LIGHTS)}，真实无人机航拍画质，干净无水印。"
        "排除：地面平视拍摄、近距离特写、横幅横贯或铺满画面、水印。"
    )


def _mount_desc(seq, mode):
    if mode == "tree_rail":
        target = _pick(seq, "banner_text", "tree_rail", TEXT_TREE_RAIL)
        return f"固定绑在{target}上，两端用绳索或扎带系紧，局部有少量树叶或细枝轻微遮挡"
    if mode == "wall_bridge":
        target = _pick(seq, "banner_text", "wall_bridge", TEXT_WALL_BRIDGE)
        return f"悬挂固定在{target}上，横幅平整并带有自然布料褶皱"
    target = _pick(seq, "banner_text", "hold_stand", TEXT_HOLD_STAND)
    holder = _pick(seq, "banner_text", "holder", TEXT_HOLDERS)
    return f"位于{target}，{holder}，横幅尺寸比例符合现实"


def _make_text(seq):
    """横幅及文字识别：高空俯视、机位与横幅固定位置相互独立、文字清晰可读。"""
    text = TEXTS[(seq + TEXT_OFFSET) % len(TEXTS)]
    mode = _pick(seq, "banner_text", "mode", TEXT_MODES)
    return (
        f"{_pick(seq, 'banner_text', 'camera', TEXT_CAMERAS)}，"
        f"{_pick(seq, 'banner_text', 'altitude', TEXT_ALTITUDES)}，"
        f"{_pick(seq, 'banner_text', 'pitch', TEXT_PITCHES)}，镜头从高空向下俯拍横幅。"
        "无人机机位与横幅固定位置相互独立：无论横幅绑在树干、护栏、墙面还是由人手持，"
        "无人机都始终位于横幅上方的高空向下俯拍，不下降到地面平视或长焦特写。"
        f"一条长{_pick(seq, 'banner_text', 'length', TEXT_LENGTHS)}、"
        f"高{_pick(seq, 'banner_text', 'height', TEXT_HEIGHTS)}的"
        f"{_pick(seq, 'banner_text', 'color', BANNER_COLORS)}横幅{_mount_desc(seq, mode)}，"
        f"横幅上印有清晰工整的文字“{text}”，字体端正、对比度自然，可见布料纹理与轻微折痕。"
        "横幅长度约占画面宽度的30%至40%，四边完整入镜、不铺满画面；"
        "单个汉字高度约占画面高度的2.5%至3.5%，文字仍清晰可读。"
        f"背景包含周围建筑、绿植、道路或设施，"
        f"{_pick(seq, 'banner_text', 'light', LIGHTS)}，高清真实航拍照片，干净无水印。"
        "排除：地面平视拍摄、站在地面的长焦特写、横幅铺满画面、水印。"
    )


def _guardrail_prompt(camera, road, guardrail, damage, light):
    return (
        f"{camera}。在{road}中间的分隔带上，{damage.format(guardrail=guardrail)}，破损处细节自然真实。"
        f"道路两侧有建筑、行道树、路灯、人行道和行驶的车辆，{light}，真实城市航拍照片，干净无水印。"
    )


def _guardrail_pool(damages):
    return [
        _guardrail_prompt(camera, road, guardrail, damage, light)
        for camera in GUARDRAIL_CAMERAS
        for road in GUARDRAIL_ROADS
        for guardrail in GUARDRAIL_TYPES
        for damage in damages
        for light in LIGHTS
    ]


def _make_guardrails(count):
    """单处破损与多处破损各占一半；按提示词哈希排序取前 N 条，保证互不重复。"""
    single = (count + 1) // 2
    multi = count - single
    ranked_single = sorted(_guardrail_pool(DAMAGE_SINGLE), key=_hash01)[:single]
    ranked_multi = sorted(_guardrail_pool(DAMAGE_MULTI), key=_hash01)[:multi]
    # 单处与多处交替排列，--limit 截断时两类比例依然均衡
    merged = []
    for pair in zip(ranked_single, ranked_multi):
        merged.extend(pair)
    merged.extend(ranked_single[multi:])
    return merged[:count]


# ---------------------------------------------------------------- 对外接口

def build_prompts(task, count=PER_CLASS):
    """返回某类的前 count 条提示词（count 不超过 PER_CLASS）。"""
    if count > PER_CLASS:
        raise ValueError(f"{task} 只有 {PER_CLASS} 条独立提示词，无法生成 {count} 张")
    if task == "people_banner":
        return [_make_people(i) for i in range(count)]
    if task == "banner_text":
        return [_make_text(i) for i in range(count)]
    if task == "guardrail_damage":
        return _make_guardrails(count)
    raise KeyError(task)


PROMPTS = {task: build_prompts(task) for task in TASKS}

if len(TEXTS) != PER_CLASS or len(set(TEXTS)) != PER_CLASS:
    raise ValueError("横幅文案必须是 700 条互不相同的短句")
for _task, _prompts in PROMPTS.items():
    if len(_prompts) != PER_CLASS or len(set(_prompts)) != PER_CLASS:
        raise ValueError(f"{_task}: 提示词数不足或存在重复")
