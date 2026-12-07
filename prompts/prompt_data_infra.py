# -*- coding: utf-8 -*-
"""Diverse aerial text-to-image prompts for three road/community tasks."""
from math import prod

TASKS = ("people_banner", "banner_text", "guardrail_damage")
TASK_NAMES = {
    "people_banner": "人员拉横幅检测",
    "banner_text": "横幅及横幅文字识别",
    "guardrail_damage": "道路护栏破损检测",
}
PER_CLASS = 700

CAMERAS = ["near-vertical overhead drone view", "steep top-down oblique drone view", "high oblique aerial view looking down", "overhead drone photograph with a slight forward angle"]
PEOPLE_CAMERAS = ["high-altitude near-vertical nadir view showing the group and event layout", "steep 80-degree overhead view from above the front of the group", "70-degree oblique drone view from the group's front-left", "70-degree oblique drone view from the group's front-right", "wide aerial view from directly above, with the group small in its surroundings", "diagonal top-down view showing the banner, people and event space", "drone view from above a courtyard corner, looking diagonally across the gathering", "high oblique view from above the lawn, showing people against the event setting", "straight-down drone photograph with clear spacing between people", "moderately high drone view looking down across the plaza and group", "broad overhead view with the group positioned off-center", "oblique overhead view from above and behind the group, with the banner visible"]
PEOPLE_ALTITUDES = ["about 35 meters above ground", "about 50 meters above ground", "about 65 meters above ground", "about 80 meters above ground", "about 100 meters above ground"]
LIGHTS = ["soft morning daylight", "bright overcast daylight", "clear afternoon sunlight with soft shadows", "late-afternoon warm daylight", "even diffuse daylight"]
WEATHER = ["clear dry weather", "lightly overcast weather", "bright spring weather", "calm autumn weather"]

PEOPLE_SCENES = [
    "a primary-school playground during a school sports day", "a university campus courtyard during graduation week",
    "a school entrance during a parent open day", "a community square during a neighborhood festival",
    "a park lawn at a weekend family picnic", "a scenic park gathering before a group outing",
    "a hilltop rest area where a hiking club has gathered", "a riverside picnic lawn during a club outing",
    "an outdoor company team-building event on a grass field", "an assembly in the courtyard of a factory campus",
    "a town cultural-center plaza during a public celebration", "a village basketball court during a local sports event",
    "a public garden during a volunteer activity", "a campus entrance during a student welcome event",
    "a broad pedestrian plaza before an outdoor meeting", "an outdoor charity event beside a community hall",
    "a park amphitheater before a group performance", "a village harvest celebration in an open square",
    "a school field during a science fair", "a botanical garden gathering for an organized tour",
    "a neighborhood courtyard during a property-owner meeting", "a scenic overlook where a tour group has assembled",
    "an outdoor book fair in a pedestrian plaza", "a sports-club gathering beside a playing field",
]
GROUPS = ["three adults", "four adults", "five adults", "six adults", "seven people", "eight people", "a mixed-age group of five", "four young adults", "six event participants", "five volunteers"]
PEOPLE_BANNERS = ["red cloth", "white fabric with a red border", "yellow fabric", "blue fabric with light trim", "white cloth with dark trim", "green fabric", "red cloth with a narrow white edge"]
PEOPLE_POSITIONS = [
    "on the paved edge of the event courtyard", "on a broad plaza beside the gathering area",
    "on the grass at the edge of the group activity", "beside, but not across, a pedestrian path",
    "in the open area in front of the assembled group", "on a lawn beside the outdoor event",
    "at the edge of the picnic or recreation area", "in a clear pedestrian area away from vehicle traffic",
]
PEOPLE_LAYOUTS = [
    "The group forms a loose straight line, with people spaced naturally and each person gripping the banner with both hands or holding one end.",
    "Two people hold the ends while the others support the lower edge; hands visibly connect to the cloth.",
    "People stand behind the banner at chest height, facing the drone enough for their arrangement and the banner to be understood.",
    "The banner is stretched horizontally between the group, held around chest height and not touching the ground.",
]

TEXT_PREFIXES = [
    "校园运动会", "校园开放日", "欢迎新同学", "毕业季留念", "青春正当时", "社区邻里节", "志愿服务队", "文明实践日", "亲子运动会", "快乐读书节",
    "春日郊游行", "秋日登山行", "徒步俱乐部", "户外拓展营", "团队建设日", "职工运动会", "年度工作会", "项目启动会", "开业庆典日", "文艺汇演场",
    "公益宣传周", "环保行动日", "消防宣传月", "安全生产月", "乡村振兴路", "金秋丰收节", "欢迎各地友人", "校友返校日", "携手做公益", "健康生活节",
    "社区文化节", "邻里联欢会", "少年足球赛", "校园艺术节", "亲近大自然", "快乐出发吧", "携手向未来", "团结一家亲", "运动快乐多", "相聚在此刻",
]
TEXT_SUFFIXES = [
    "加油助威", "欢迎参与", "快乐同行", "共创佳绩", "携手同行", "梦想起航", "共筑美好", "一路欢笑", "共享欢乐", "再创辉煌",
    "温暖同行", "绿色生活", "放飞梦想", "友谊长存", "乐享生活", "安全第一", "文明有礼", "幸福安康", "共创未来", "不负韶华",
    "亲子同乐", "活力满满", "喜迎宾客", "共庆佳节", "奋勇争先", "健康快乐", "守护家园", "一路向阳", "精彩无限", "平安顺遂",
]
TEXT_SCENES = [
    "a school sports field", "a university courtyard", "a community-center plaza", "a public park lawn",
    "a scenic picnic site", "a hiking-club gathering point", "a pedestrian square during a festival",
    "an outdoor meeting area", "a village cultural square", "a company campus courtyard",
    "a school entrance plaza", "a riverside recreation lawn", "a botanical-garden event area",
    "an outdoor charity gathering", "a neighborhood playground", "a town pedestrian street during a celebration",
]
TEXT_GROUPS = ["three to five event participants", "four adults", "five young people", "six volunteers", "a group of five family members", "a group of six visitors", "seven community members", "four event participants"]
TEXT_POSITIONS = [
    "at the edge of the event area, with the group behind it", "on a paved pedestrian area immediately in front of the group", "beside the gathering area, away from vehicle lanes",
    "at the front of the assembled participants", "near the event entrance, clearly within the pedestrian space", "along the edge of the gathering plaza with people holding both ends",
    "in an open courtyard or plaza, clear of vehicle lanes", "at the gathering point with the group standing directly behind it",
]
TEXT_COLORS = ["red fabric with large white characters", "white fabric with bold red characters", "yellow fabric with large black characters", "blue fabric with bright white characters", "green fabric with white characters", "white fabric with dark blue characters"]
TEXT_CAMERA = ["a low-altitude drone at about 25 meters", "a drone about 35 meters above the event", "a drone about 45 meters above the gathering", "a slightly oblique drone view from about 55 meters"]

GUARDRAIL_STREETS = [
    "a compact city neighborhood street lined with small shops", "a residential street beside apartment blocks",
    "a town-center street with storefronts and sidewalks", "a village main street beside homes and small businesses",
    "a suburban local street near a school zone", "a narrow town street with curbside parking",
    "a city street beside a public park", "a neighborhood road at a signalized intersection",
    "a village street near a market square", "a local street beside a bus stop and shops",
    "a residential road with mature street trees", "a small-town street near a clinic and community buildings",
    "an urban street undergoing routine maintenance", "a neighborhood street beside a canal-side walkway",
    "a town street near a pedestrian crossing", "a city block with mixed residential and commercial buildings",
    "a village school frontage road", "a local road through a dense low-rise neighborhood",
]
GUARDRAIL_TYPES = [
    "a waist-high metal pedestrian railing along the sidewalk", "a short steel barrier separating the sidewalk from traffic",
    "a painted metal railing beside a neighborhood road", "a low metal divider at the edge of a town street",
    "a pedestrian guardrail beside a school entrance", "a steel railing protecting a roadside drainage channel",
    "a short bridge-side railing on a local street", "a metal divider along a compact urban median",
    "a roadside railing beside a village footpath", "a low safety railing beside a bus stop",
]
GUARDRAIL_DAMAGE = [
    "one section is bent outward and two posts lean", "a short rail segment is missing, leaving a clear gap",
    "one joint is separated and the adjacent rail is twisted", "several bars are bent and unevenly spaced",
    "two nearby sections are dented and misaligned", "one post is broken near its base and the rail sags",
    "a short section is pushed down toward the curb", "three bars are visibly bent while the rest remains intact",
    "a rail end is detached and angled away from the sidewalk", "multiple small deformations appear along one short stretch",
    "one panel is cracked and displaced", "a damaged section has a bent top rail and tilted supports",
]
GUARDRAIL_COUNTS = ["one obvious damaged location", "two separate damaged locations a few meters apart", "three small damaged locations along the same street railing"]
GUARDRAIL_CONTEXT = [
    "intact railing continues before and after each damaged section", "the curb and sidewalk make the railing location easy to judge",
    "nearby shopfronts and parked bicycles provide ordinary street context", "the surrounding street remains usable and undamaged",
    "a pedestrian crossing is visible nearby", "the railing is clearly separate from any vehicle crash scene",
    "show the rail posts, top bar, curb line and pavement texture clearly", "the damage is visually distinct from ordinary shadows and paint marks",
]
GUARDRAIL_CAMERA = ["a low-altitude drone view from about 25 meters", "a drone about 35 meters above the street", "a slightly oblique aerial view from about 45 meters", "a close overhead drone inspection view from about 55 meters"]

def _text_pool():
    # 40 × 30 = 1,200 short, distinct Chinese banner slogans.
    return [f"{head} {tail}" for head in TEXT_PREFIXES for tail in TEXT_SUFFIXES]

def _make(task):
    if task == "people_banner":
        texts = _text_pool()
        template = (
            "Photorealistic documentary photograph from {camera}, with the drone {altitude}, {light}, {weather}. "
            "The setting is {scene}. Show exactly {group} gathered naturally {position}. "
            "They are visibly holding one long, broad cloth banner horizontally at chest height; "
            "the banner is stretched between their hands, with two clearly held ends, realistic fabric and no unsupported floating cloth. "
            "The banner is {color}, with large, visible Chinese wording printed on the cloth: “{text}”. "
            "The wording must appear on the physical fabric, not as an overlay; keep the people, their visible grip on the banner, their arrangement, and the varied aerial viewpoint as the primary focus. {layout} "
            "Keep every person on a plausible pedestrian surface such as a courtyard, lawn edge, plaza, field boundary or path; "
            "do not place the group across an active vehicle lane. Show enough surrounding context to identify the event, with realistic body scale, "
            "clear separation between people and natural shadows. Vary camera bearing, height, tilt and group placement across images. "
            "No highway scene, no roadblock, no banner laid over a road, no close-up ground-level camera, no watermark, no captions, no detection boxes, no collage."
        )
        axes = [PEOPLE_CAMERAS, PEOPLE_ALTITUDES, LIGHTS, WEATHER, PEOPLE_SCENES, GROUPS, PEOPLE_POSITIONS, PEOPLE_BANNERS, PEOPLE_LAYOUTS, texts]
        keys = ["camera", "altitude", "light", "weather", "scene", "group", "position", "color", "layout", "text"]
    elif task == "banner_text":
        texts = _text_pool()
        template = (
            "Photorealistic aerial event photograph from {camera}, {light}, {weather}. The scene is {scene}. "
            "A group of {group} stands together on a safe pedestrian area and holds one large, long rectangular fabric banner by its two ends, "
            "at chest height in front of the group. The banner is the dominant visual target, about 6 to 10 meters long and occupying 40 to 60 percent of the image width, "
            "fully inside the event area, not stretched across, covering, blocking or lying on any road. People and their hand-to-banner contact are visible. "
            "Use {color}, with a flat, taut central writing area and very large, evenly spaced Chinese print. "
            "The ONLY wording on this banner is exactly: “{text}”. Reproduce every Chinese character accurately and in the same order, "
            "with no missing, extra, repeated, invented or scrambled characters. The wording is different for each generated image. "
            "Keep the banner face oriented toward the drone enough that the full phrase can be read; minimize folds, perspective distortion, "
            "overlap, glare and shadows on the letters. The group is standing {position}; make the banner's position within the event area obvious from the surrounding context. Show a varied real event setting, "
            "natural human proportions and a plausible drone perspective. No road-spanning banner, no giant fabric covering streets or buildings, "
            "no empty banner, no tiny illegible lettering, no other readable signs, no watermark, no UI, no detection boxes, no collage."
        )
        axes = [TEXT_CAMERA, LIGHTS, WEATHER, TEXT_SCENES, TEXT_GROUPS, TEXT_POSITIONS, TEXT_COLORS, texts]
        keys = ["camera", "light", "weather", "scene", "group", "position", "color", "text"]
    else:
        template = (
            "Photorealistic close aerial infrastructure-inspection photograph, {camera}, {light}, {weather}. "
            "The location is {street}. Focus on {rail}, which runs beside a visible curb and sidewalk and occupies roughly one third of the image; "
            "the railing must be large enough to inspect, not a tiny distant line. Show {count}: {damage}. "
            "Make the bent, broken, detached or misaligned metal parts and their supporting posts clearly visible from above. Nearby context: {context}. "
            "Keep the remaining rail mostly intact so the defect locations have clear contrast. The scene is an ordinary urban or small-town local street, "
            "with realistic storefronts, homes, trees, parked bicycles or cars as appropriate. The camera is a low-flying drone looking down at a slight angle, "
            "close enough to show rail details while retaining street context. Natural scale, sharp documentary image, no people interacting with the damage. "
            "No expressway, no freeway, no highway, no mountain pass, no rural highway, no crash, no vehicle impact, no dramatic debris, no text, "
            "no watermark, no detection boxes, no collage."
        )
        axes = [GUARDRAIL_CAMERA, LIGHTS, WEATHER, GUARDRAIL_STREETS, GUARDRAIL_TYPES, GUARDRAIL_COUNTS, GUARDRAIL_DAMAGE, GUARDRAIL_CONTEXT]
        keys = ["camera", "light", "weather", "street", "rail", "count", "damage", "context"]
    total = prod(len(axis) for axis in axes)
    prompts = []
    for seq in range(PER_CLASS):
        if task in ("people_banner", "banner_text"):
            # Guarantee a different exact Chinese phrase in every banner image.
            combo_total = prod(len(axis) for axis in axes[:-1])
            index = ((2 * seq + 1) * combo_total) // (2 * PER_CLASS)
            values = [None] * (len(axes) - 1)
            for pos in range(len(axes) - 2, -1, -1):
                values[pos] = axes[pos][index % len(axes[pos])]
                index //= len(axes[pos])
            values.append(texts[seq])
        else:
            index = ((2 * seq + 1) * total) // (2 * PER_CLASS)
            values = [None] * len(axes)
            for pos in range(len(axes) - 1, -1, -1):
                values[pos] = axes[pos][index % len(axes[pos])]
                index //= len(axes[pos])
        prompts.append(template.format(**dict(zip(keys, values))))
    if len(set(prompts)) != PER_CLASS:
        raise ValueError(f"{task}: prompt combination contains duplicates")
    return prompts

PROMPTS = {task: _make(task) for task in TASKS}
