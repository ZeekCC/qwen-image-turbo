# -*- coding: utf-8 -*-
"""独立的第二批场景提示词库。原始提示词原文保持不动。"""

from itertools import product
import hashlib

PER_CLASS = 1400

# 键名用于输出子目录；标签名保留中文，场景变量取自对应的“提示词原文.txt”。
# 注：原 facade_damage 已迁至 prompts/prompt_data_facade_damage.py；
# 原 slope_collapse / slope_rockfall 已迁至独立高多样性链路 prompts/prompt_data_slope_hazard.py。
TASK_NAMES = {
    "pine_wilt": "松材线虫病",
    "forest_fire_trace": "森林着火痕迹",
    "straw_burn_trace": "秸秆焚烧痕迹",
}
TASKS = list(TASK_NAMES)

CAMERAS = [
    "vertical drone survey photograph from about 70 meters, looking straight down",
    "vertical drone survey photograph from about 90 meters, looking straight down",
    "vertical drone survey photograph from about 120 meters, looking straight down",
    "high oblique drone survey photograph from about 90 meters, broad landscape context visible",
]
LIGHTS = [
    "soft overcast daylight with natural muted shadows",
    "clear late-morning daylight with soft directional shadows",
    "late-afternoon daylight with warm natural light",
]

# Each field is a meaningful visual axis present in the source prompts. The
# Cartesian products are hash-ranked to choose a stable, varied set of 1400.
DESIGNS = {
    "pine_wilt": {
        "template": (
            "Single realistic drone forest-survey photograph, {camera}. A southern China "
            "summer pine woodland, {context}. Healthy green evergreen pine crowns form most "
            "of the scene. {pattern} {symptoms} Natural irregular crown sizes and spacing, "
            "understory visible in canopy gaps, realistic tree scale. {light}. "
            "No autumn broadleaf forest, wildfire, smoke, logging, insects, labels or collage."
        ),
        "context": [
            "a dense pine stand", "a mixed-age pine plantation", "an open pine canopy",
            "the uneven edge of a pine forest", "a hillside pine plantation",
            "a pine stand beside a narrow forest track", "a patchwork of mature and young pines",
        ],
        "pattern": [
            "A few individual crowns are affected, separated by healthy trees.",
            "Small groups of affected crowns appear at irregular intervals.",
            "One compact cluster of affected crowns sits among healthy pines.",
            "Several separated clusters form a sparse, uneven pattern.",
            "Affected crowns are scattered from the forest edge toward the interior.",
            "A small number of affected trees interrupt an otherwise continuous green canopy.",
        ],
        "symptoms": [
            "Their needles show subtle yellow-ochre discoloration.",
            "Their crowns range from yellow-ochre to rust-brown, with neighboring green crowns.",
            "A few crowns have rust-brown dying foliage while others are turning yellow.",
            "The affected crowns show uneven yellowing and sparse brown foliage resembling pine-wilt symptoms.",
            "Several crowns are dull yellow with localized rust-brown sections.",
        ],
    },
    "forest_fire_trace": {
        "template": (
            "Single realistic drone forest-survey photograph, {camera}, over {context} after an "
            "extinguished wildfire. {burn} The burn area contains blackened forest floor, grey "
            "ash, charred standing trunks and scorched sparse crowns. {survival} Uneven natural "
            "terrain, realistic tree scale and clear boundary between burned and unburned ground. "
            "{light}. No active flames, smoke, farmland, crop stubble, buildings, colored overlays, "
            "text or collage."
        ),
        "context": [
            "dense mixed broadleaf woodland", "open hillside woodland", "a forest edge",
            "mixed-age woodland", "a wooded valley", "a patch of woodland among low hills",
        ],
        "burn": [
            "Irregular connected burn patches cross the forest floor.",
            "Several broad, uneven burn patches are separated by narrow unburned strips.",
            "A winding burn scar follows the slope through the trees.",
            "A compact central burn scar has ragged edges and scattered smaller patches.",
            "Two uneven burn areas merge across a group of trees.",
            "A broad patch of charred ground breaks into smaller patches near its edges.",
            "Burned and unburned areas form a natural irregular mosaic.",
        ],
        "survival": [
            "Islands of surviving green trees remain inside the burned area.",
            "A strip of intact green woodland borders one side of the burn scar.",
            "Scattered surviving trees stand among charred trunks.",
            "Healthy forest surrounds the burn area and appears through canopy gaps.",
            "Small green islands and intact forest edges provide natural contrast.",
        ],
    },
    "straw_burn_trace": {
        "template": (
            "Realistic high-altitude agricultural drone photograph, {camera}, looking down over "
            "harvested farmland. Inside {field}, straw burning has left {pattern} Charcoal-black "
            "scorched straw shows natural uneven intensity and follows visible crop rows. {coverage} "
            "Unburned golden stubble and neighboring green or pale-brown plots remain visible. "
            "{smoke} {light}. No graphic symbols, labels or collage."
        ),
        "camera": [
            "at about 70 meters", "at about 90 meters", "at about 120 meters",
            "from a high oblique angle with several adjacent plots in view",
        ],
        "field": [
            "one tan stubble field", "a broad rectangular harvested plot",
            "an irregular field bordered by green farmland", "several neighboring harvested plots",
            "a gently sloping field with crop rows", "a field divided by narrow farm tracks",
        ],
        "pattern": [
            "several broad irregular black patches with ragged margins and small gaps.",
            "a loose chain of charcoal-black patches connected by narrow scorched strips.",
            "uneven burn patches of different sizes with unburned islands between them.",
            "a broad, broken burn area whose soft edges meander across crop rows.",
            "multiple separated dark patches that merge in a few places.",
            "irregular scorched areas with scattered small unburned gaps.",
            "a natural patchwork of blackened straw and intact golden stubble.",
        ],
        "coverage": [
            "The burn affects a small section of the field, leaving most stubble intact.",
            "The scorched patches cover roughly one third of the field interior.",
            "The burn covers about half of the field interior without tracing its boundary.",
            "The burned area is broad but leaves visible unburned margins and islands.",
            "The burn is concentrated near the center, away from the rectangular field edges.",
        ],
        "smoke": [
            "No flames are visible and the air is clear.",
            "A faint translucent grey-blue smoke wisp drifts from one burn edge.",
            "A few thin smoke wisps drift together above the field.",
            "Very light residual haze is visible over part of the scorched area.",
        ],
    },
}


def _make_pool(task):
    design = DESIGNS[task]
    keys = [key for key in design if key not in ("template", "camera", "light")]
    cameras = design.get("camera", CAMERAS)
    lights = design.get("light", LIGHTS)
    pools = []
    axes = [design[key] for key in keys] + [cameras, lights]
    for values in product(*axes):
        fields = dict(zip(keys, values))
        fields["camera"] = values[-2]
        fields["light"] = values[-1]
        prompt = design["template"].format(**fields)
        digest = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        pools.append((digest, prompt))
    unique = {prompt for _, prompt in pools}
    if len(unique) < PER_CLASS:
        raise ValueError(f"{task}: unique prompt pool {len(unique)} < {PER_CLASS}")
    return [prompt for _, prompt in sorted(pools)[:PER_CLASS]]


PROMPTS = {task: _make_pool(task) for task in TASKS}

for _task, _prompts in PROMPTS.items():
    if len(_prompts) != PER_CLASS or len(set(_prompts)) != PER_CLASS:
        raise ValueError(f"{_task}: expected {PER_CLASS} unique prompts")
