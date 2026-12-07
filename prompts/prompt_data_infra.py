# -*- coding: utf-8 -*-
"""Three aerial road-inspection text-to-image prompt sets (700 each)."""
from math import prod

TASKS = ("people_banner", "banner_text", "guardrail_damage")
TASK_NAMES = {
    "people_banner": "人员拉横幅检测",
    "banner_text": "横幅及横幅文字识别",
    "guardrail_damage": "道路护栏破损检测",
}
PER_CLASS = 700

CAMERAS = ["near-vertical nadir", "steep 78-degree downward", "high-altitude straight-down", "oblique 82-degree top-down"]
ALTITUDES = ["45 m", "60 m", "80 m", "100 m", "120 m", "150 m", "180 m"]
LIGHTS = ["soft overcast daylight", "clear morning sun", "late-afternoon long shadows", "bright diffuse midday", "thin cloud with gentle shadows"]
WEATHERS = ["dry pavement", "damp pavement after a light shower", "slightly hazy air", "crisp clear air"]
ROAD_TYPES = ["urban arterial", "suburban two-lane road", "rural county road", "expressway frontage road", "campus access road", "industrial park street", "mountain pass road"]
SURFACES = ["dark asphalt", "pale worn asphalt", "concrete pavement", "patched grey asphalt", "red-tinted urban pavement"]
SETTINGS = ["tree-lined blocks", "low-rise commercial district", "dense residential neighborhood", "open countryside", "industrial warehouses", "school campus edge", "riverside road", "mountain foothills", "construction detour", "small town market street"]
VEHICLES = ["sparse cars", "a few parked cars", "light mixed traffic", "bicycles and a few cars", "one bus and several cars", "almost no traffic"]

def _make(task):
    prompts = []
    if task == "people_banner":
        people = ["two adults", "three adults", "four adults", "five adults", "six adults", "a small group of seven people", "a mixed-age group of four", "three volunteers in reflective vests", "four people in everyday clothes", "five community volunteers"]
        banner = ["a long bright-red horizontal fabric banner", "a white banner with a red border", "a yellow cloth banner", "a blue horizontal banner", "a white cloth banner with large red characters", "a red banner with a narrow white edge", "a pale-yellow banner with dark lettering"]
        pose = ["holding it taut at chest height", "stretching it between both ends", "standing in a straight line while holding it", "holding it across the sidewalk", "pulling it horizontally beside the curb", "standing on both sides of the banner with visible hands gripping its ends"]
        placements = ["on a broad sidewalk", "beside a road shoulder", "at a pedestrian plaza beside the road", "along a campus road", "on a market street sidewalk", "beside a rural road"]
        details = ["The people are individually visible and clearly holding the same banner.", "Keep the group small in the wide aerial scene but distinguishable from pedestrians.", "The banner is the main target and forms a clear continuous horizontal strip.", "Show realistic body scale, separated silhouettes and natural cast shadows."]
        template = ("Photorealistic high-altitude drone surveillance photograph, {camera} view from {altitude}, {light}. The scene shows a {road_type} through {setting}, {surface}, {weather}, {vehicles}. At the roadside, exactly {people} are holding {banner} {pose}, {placement}. {detail} Include sidewalks, curb lines, lane markings and surrounding context in a coherent broad scene. Natural perspective, realistic scale, crisp documentary image. No close-up camera, no ground-level view, no text overlay, no watermark, no UI, no bounding boxes, no collage.")
        axes = [CAMERAS, ALTITUDES, LIGHTS, ROAD_TYPES, SETTINGS, SURFACES, WEATHERS, VEHICLES, placements, people, banner, pose, details]
        keys = ["camera", "altitude", "light", "road_type", "setting", "surface", "weather", "vehicles", "placement", "people", "banner", "pose", "detail"]
    elif task == "banner_text":
        # Keep generated Chinese wording short, literal, high-contrast, and explicitly exact.
        texts = ["前方施工 注意安全", "文明出行 平安回家", "减速慢行 礼让行人", "道路施工 请绕行", "社区活动 欢迎参与", "消防安全 人人有责", "交通安全 警钟长鸣", "欢迎回家 平安相伴", "乡村振兴 共建家园", "保护环境 从我做起", "安全生产 责任重于泰山", "学校周边 减速慢行", "道路封闭 请按指示通行", "庆祝丰收 欢迎光临", "志愿服务 温暖同行", "平安社区 你我共建", "修路施工 请注意避让", "珍爱生命 远离事故", "欢迎游客 文明游览", "团结互助 共创美好生活", "临时停车 请勿占道", "抗洪救灾 众志成城", "全民健身 快乐同行", "守护家园 共筑平安", "垃圾分类 人人参与", "安全第一 预防为主", "欢迎新同学 一路向阳", "谨慎驾驶 安全到家", "保护河流 人人有责", "文明城市 你我共建"]
        colors = ["red cloth with large white Chinese characters", "white cloth with bold red Chinese characters", "yellow cloth with large black Chinese characters", "blue cloth with bold white Chinese characters", "green cloth with white Chinese characters", "white cloth with dark-blue Chinese characters"]
        layouts = ["one centered line", "two balanced lines", "two short lines with generous spacing", "one line with a clear central gap between phrases"]
        fonts = ["bold sans-serif Chinese print", "thick hand-painted Chinese lettering", "clear block-style Chinese characters", "high-contrast brush-style Chinese characters"]
        placements = ["above a sidewalk", "along a roadside fence", "across a campus entrance", "beside a rural road", "at a neighborhood street corner", "along a market street"]
        template = ("Photorealistic high-altitude drone photograph, {camera} downward view from {altitude}, {light}. The scene shows a {road_type} in {setting}, {surface}, {weather}, {vehicles}. A single long horizontal cloth banner is clearly visible {placement}; banner color and lettering: {color}. The banner must display exactly this Chinese wording, with every character correct and in this order: “{text}”. Render the quoted wording as large, clean, legible Chinese characters in {font}, arranged in {layout}; do not translate, paraphrase, add, omit, repeat, or garble characters. Keep the banner broad, taut, front-facing enough to read from the aerial view, with strong text-to-fabric contrast. Realistic cloth folds are subtle and must not distort any character. Wide contextual scene, accurate overhead scale, documentary aerial image. No other readable text, no captions, watermark, UI, boxes or collage.")
        axes = [CAMERAS, ALTITUDES, LIGHTS, ROAD_TYPES, SETTINGS, SURFACES, WEATHERS, VEHICLES, placements, colors, texts, fonts, layouts]
        keys = ["camera", "altitude", "light", "road_type", "setting", "surface", "weather", "vehicles", "placement", "color", "text", "font", "layout"]
    else:
        barriers = ["metal W-beam guardrail", "galvanized steel roadside barrier", "white-painted steel guardrail", "concrete roadside safety barrier", "double-wave steel crash barrier"]
        damage = ["one short section is visibly bent outward", "a localized impact has crumpled two rail segments", "one rail is detached at a joint and hangs slightly", "a short section is buckled with a clear gap", "one post is tilted and the rail above it is deformed", "a small section is twisted downward", "two adjacent posts lean with the rail misaligned", "one end section is fractured and displaced"]
        positions = ["on the outer shoulder", "along the road edge", "at the outside of a curve", "beside a bridge approach", "on a divided highway shoulder", "along a rural roadside", "next to a steep embankment", "beside an urban arterial"]
        surroundings = ["with intact rail continuing on both sides", "with lane markings and shoulder clearly visible", "with a few vehicles far away", "beside a drainage ditch", "with trees beyond the road", "beside a rocky slope", "near a concrete bridge parapet", "with a narrow grassy verge"]
        scale = ["small and localized relative to the long intact barrier", "clearly visible from above without enlarging the scene", "limited to a few meters of rail", "a single damaged spot with no widespread destruction"]
        template = ("Photorealistic high-altitude drone road-inspection image, {camera} downward view from {altitude}, {light}. The scene shows a {road_type} through {setting}, with {surface}, {weather}, {vehicles}. A {barrier} runs {position}; exactly one localized damaged section is visible: {damage}. The damage is {scale}. Nearby features include {surrounding}. Show the barrier alignment, road edge, lane markings and nearby terrain so the defect can be located. Intact barrier segments remain straight and connected beyond the defect. Realistic material, construction details, aerial perspective and natural shadows. No crash scene, no flames, no debris field, no text, watermark, UI, bounding boxes or collage.")
        axes = [CAMERAS, ALTITUDES, LIGHTS, ROAD_TYPES, SETTINGS, SURFACES, WEATHERS, VEHICLES, positions, barriers, damage, scale, surroundings]
        keys = ["camera", "altitude", "light", "road_type", "setting", "surface", "weather", "vehicles", "position", "barrier", "damage", "scale", "surrounding"]
    total = prod(len(axis) for axis in axes)
    # Evenly spread 700 unique combinations across the complete Cartesian space;
    # taking the first product() rows would leave many scene axes unchanged.
    for seq in range(PER_CLASS):
        index = ((2 * seq + 1) * total) // (2 * PER_CLASS)
        values = [None] * len(axes)
        for pos in range(len(axes) - 1, -1, -1):
            values[pos] = axes[pos][index % len(axes[pos])]
            index //= len(axes[pos])
        prompt = template.format(**dict(zip(keys, values)))
        prompts.append(prompt)
    return prompts

PROMPTS = {task: _make(task) for task in TASKS}
