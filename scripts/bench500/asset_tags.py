"""Tag vocabularies shared by the asset index and the plan compiler (stdlib only).

Words from asset names (``PavingStones037``, ``overcast_industrial_courtyard_2k``) and words from
family-card hints ("polished granite with red plastic handle", "cool arena floodlight") are
mapped through the SAME tables, so a card hint and an asset meet on a shared tag set rather than
on string overlap. Material tags carry a family parent (marble -> stone) so a generic hint still
reaches a specific set. Kept free of cv2/numpy so compile_plans.py runs in any Python.
"""

from __future__ import annotations

import re

# Life-size tile width in world units (WORLD_SIDE = 10 spans the abstract frame), per material
# tag. Carried over from SURFACE_FOR_VARIANT in render_real_variants_blender.py, where each
# value was set after a render came out at the wrong grain (a warehouse floor as boulders).
TILE_WORLD_BY_TAG: dict[str, float] = {
    "gravel": 0.55,
    "tile": 0.6,
    "ground": 0.8,
    "paving": 0.85,
    "carpet": 0.9,
    "grass": 1.1,
    "asphalt": 1.1,
    "leather": 1.1,
    "fabric": 1.2,
    "bricks": 1.2,
    "metal": 1.4,
    "paper": 1.4,
    "snow": 1.6,
    "rubber": 1.6,
    "wood": 1.8,
    "terrazzo": 2.0,
    "concrete": 2.2,
    "plastic": 2.4,
    "marble": 2.6,
    "stone": 2.0,
    "ice": 3.0,
    "tatami": 1.8,
    "woven": 1.2,
    "cork": 1.2,
    "plaster": 2.2,
}
DEFAULT_TILE_WORLD = 1.5

# Word -> material tag. A word maps to every tag listed; parents below add the family tag.
MATERIAL_SYNONYMS: dict[str, tuple[str, ...]] = {
    "wood": ("wood",),
    "wooden": ("wood",),
    "timber": ("wood",),
    "oak": ("wood",),
    "pine": ("wood",),
    "walnut": ("wood",),
    "maple": ("wood",),
    "birch": ("wood",),
    "teak": ("wood",),
    "mahogany": ("wood",),
    "plywood": ("wood",),
    "ply": ("wood",),
    "parquet": ("wood", "planks"),
    "bamboo": ("wood",),
    "bark": ("wood",),
    "log": ("wood",),
    "logs": ("wood",),
    "crate": ("wood",),
    "plank": ("planks",),
    "planks": ("planks",),
    "floorboard": ("planks",),
    "floorboards": ("planks",),
    "decking": ("planks",),
    "boardwalk": ("planks",),
    "stone": ("stone",),
    "stones": ("stone",),
    "granite": ("stone",),
    "slate": ("stone",),
    "rock": ("stone",),
    "rocks": ("stone",),
    "pebble": ("stone", "gravel"),
    "pebbles": ("stone", "gravel"),
    "cobble": ("stone", "paving"),
    "cobbles": ("stone", "paving"),
    "cobblestone": ("stone", "paving"),
    "cobblestones": ("stone", "paving"),
    "flagstone": ("stone", "paving"),
    "flagstones": ("stone", "paving"),
    "basalt": ("stone",),
    "sandstone": ("stone",),
    "limestone": ("stone",),
    "boulder": ("stone",),
    "masonry": ("stone", "bricks"),
    "marble": ("marble",),
    "travertine": ("marble",),
    "onyx": ("marble",),
    "terrazzo": ("terrazzo",),
    "metal": ("metal",),
    "metallic": ("metal",),
    "steel": ("metal",),
    "iron": ("metal",),
    "aluminium": ("metal",),
    "aluminum": ("metal",),
    "chrome": ("metal",),
    "chromium": ("metal",),
    "nickel": ("metal",),
    "pewter": ("metal",),
    "foil": ("metal",),
    "brass": ("metal",),
    "copper": ("metal",),
    "tin": ("metal",),
    "zinc": ("metal",),
    "stainless": ("metal",),
    "galvanised": ("metal",),
    "galvanized": ("metal",),
    "corrugated": ("metal", "corrugated"),
    "fabric": ("fabric",),
    "cloth": ("fabric",),
    "felt": ("fabric",),
    "baize": ("fabric",),
    "linen": ("fabric",),
    "cotton": ("fabric",),
    "canvas": ("fabric",),
    "textile": ("fabric",),
    "wool": ("fabric",),
    "woollen": ("fabric",),
    "velvet": ("fabric",),
    "denim": ("fabric",),
    "silk": ("fabric",),
    "tablecloth": ("fabric",),
    "rope": ("fabric",),
    "cord": ("fabric",),
    "twine": ("fabric",),
    "string": ("fabric",),
    "yarn": ("fabric",),
    "nylon": ("fabric",),
    "polyester": ("fabric",),
    "burlap": ("fabric",),
    "hessian": ("fabric",),
    "carpet": ("carpet",),
    "carpeted": ("carpet",),
    "rug": ("carpet",),
    "leather": ("leather",),
    "suede": ("leather",),
    "ice": ("ice",),
    "icy": ("ice",),
    "frozen": ("ice",),
    "rink": ("ice",),
    "snow": ("snow",),
    "snowy": ("snow",),
    "salt": ("snow",),
    "grass": ("grass",),
    "grassy": ("grass",),
    "lawn": ("grass",),
    "turf": ("grass",),
    "meadow": ("grass",),
    "soil": ("ground",),
    "dirt": ("ground",),
    "earth": ("ground",),
    "mud": ("ground",),
    "muddy": ("ground",),
    "sand": ("ground",),
    "sandy": ("ground",),
    "clay": ("ground",),
    "ground": ("ground",),
    "dust": ("ground",),
    "gravel": ("gravel",),
    "shingle": ("gravel",),
    "grit": ("gravel",),
    "concrete": ("concrete",),
    "cement": ("concrete",),
    "screed": ("concrete",),
    "asphalt": ("asphalt",),
    "tarmac": ("asphalt",),
    "tarmacadam": ("asphalt",),
    "macadam": ("asphalt",),
    "blacktop": ("asphalt",),
    # Woven plant fibre. Bare "straw" is left out on purpose: the cards use it as a colour
    # ("pale straw-coloured dry close-mown turf") as often as a material, and a word map cannot
    # see the hyphenated suffix, so it would put a tatami scan under a lawn.
    "tatami": ("tatami",),
    "wicker": ("woven",),
    "rattan": ("woven",),
    "sisal": ("woven",),
    "jute": ("woven",),
    "seagrass": ("woven",),
    "raffia": ("woven",),
    "thatch": ("woven",),
    "thatched": ("woven",),
    "cork": ("cork",),
    "corkboard": ("cork",),
    "plaster": ("plaster",),
    "plastered": ("plaster",),
    "plasterwork": ("plaster",),
    "stucco": ("plaster",),
    "tile": ("tile",),
    "tiles": ("tile",),
    "tiled": ("tile",),
    "ceramic": ("tile",),
    "porcelain": ("tile",),
    "mosaic": ("tile",),
    "paving": ("paving",),
    "pavers": ("paving",),
    "pavement": ("paving",),
    "sidewalk": ("paving",),
    "brick": ("bricks",),
    "bricks": ("bricks",),
    "brickwork": ("bricks",),
    "paper": ("paper",),
    "cardboard": ("paper",),
    "card": ("paper",),
    "cardstock": ("paper",),
    "parchment": ("paper",),
    "newsprint": ("paper",),
    "plastic": ("plastic",),
    "acrylic": ("plastic",),
    "vinyl": ("plastic",),
    "linoleum": ("plastic",),
    "lino": ("plastic",),
    "abs": ("plastic",),
    "lego": ("plastic",),
    "resin": ("plastic",),
    "melamine": ("plastic",),
    "laminate": ("plastic",),
    "formica": ("plastic",),
    "polymer": ("plastic",),
    "thermoplastic": ("plastic",),
    "polymeric": ("plastic",),
    "epoxy": ("plastic",),
    "enamel": ("plastic",),
    "lacquer": ("plastic",),
    "paint": ("plastic",),
    "painted": ("plastic",),
    "pvc": ("plastic",),
    "polypropylene": ("plastic",),
    "polyethylene": ("plastic",),
    "polystyrene": ("plastic",),
    "polycarbonate": ("plastic",),
    "wax": ("plastic",),
    "waxed": ("plastic",),
    "rubber": ("rubber",),
    "neoprene": ("rubber",),
    "silicone": ("rubber",),
    "nitrile": ("rubber",),
    "latex": ("rubber",),
    "eva": ("rubber",),
    "foam": ("rubber",),
}

# Specific tag -> family tag, so "stone" in a hint still reaches Marble012.
MATERIAL_PARENTS: dict[str, str] = {
    "marble": "stone",
    "terrazzo": "stone",
    "paving": "stone",
    "gravel": "stone",
    "bricks": "stone",
    "planks": "wood",
    "carpet": "fabric",
    "corrugated": "metal",
    "asphalt": "concrete",
    "tatami": "woven",
}

# Materials that no photographed scan represents: they need a procedural surface (a dark glossy
# dielectric, a transmissive sheet, a water plane) rather than a PBR set. Kept apart from
# MATERIAL_SYNONYMS so these words never compete with scanned material words in
# ``weighted_material_tags``; ``procedural_material_classes`` lets the compiler see them.
PROCEDURAL_MATERIAL_WORDS: dict[str, str] = {
    "glass": "glass",
    "glassy": "glass",
    "perspex": "glass",
    "plexiglass": "glass",
    "plexiglas": "glass",
    "mirror": "glass",
    "water": "water",
    "watery": "water",
    "pool": "water",
    "pond": "water",
    "puddle": "water",
    "meltwater": "water",
    "liquid": "water",
}

# Word -> lighting tag, used for HDRI names and for card lighting text alike.
LIGHTING_SYNONYMS: dict[str, tuple[str, ...]] = {
    "indoor": ("indoor",),
    "indoors": ("indoor",),
    "interior": ("indoor",),
    "inside": ("indoor",),
    "room": ("indoor",),
    "hall": ("indoor",),
    "lounge": ("indoor", "domestic"),
    "living": ("indoor", "domestic"),
    "kitchen": ("indoor", "domestic"),
    "bedroom": ("indoor", "domestic"),
    "home": ("indoor", "domestic"),
    "domestic": ("indoor", "domestic"),
    "residential": ("indoor", "domestic"),
    "apartment": ("indoor", "domestic"),
    "office": ("indoor", "commercial"),
    "urban": ("outdoor",),
    "city": ("outdoor",),
    "cozy": ("domestic", "warm"),
    "cosy": ("domestic", "warm"),
    "studio": ("indoor", "studio"),
    "softbox": ("studio",),
    "tabletop": ("studio",),
    "warehouse": ("indoor", "industrial"),
    "garage": ("indoor", "industrial"),
    "parking": ("industrial",),
    "factory": ("indoor", "industrial"),
    "workshop": ("indoor", "industrial"),
    "storeroom": ("indoor", "industrial"),
    "industrial": ("industrial",),
    "construction": ("outdoor", "industrial"),
    "docklands": ("outdoor", "industrial"),
    "dock": ("outdoor", "industrial"),
    "docks": ("outdoor", "industrial"),
    "harbour": ("outdoor", "industrial"),
    "harbor": ("outdoor", "industrial"),
    "container": ("industrial",),
    "courtyard": ("outdoor",),
    "yard": ("outdoor",),
    "outdoor": ("outdoor",),
    "outdoors": ("outdoor",),
    "outside": ("outdoor",),
    "exterior": ("outdoor",),
    "field": ("outdoor", "nature"),
    "fields": ("outdoor", "nature"),
    "meadow": ("outdoor", "nature"),
    "orchard": ("outdoor", "nature"),
    "farmland": ("outdoor", "nature"),
    "farm": ("outdoor", "nature"),
    "garden": ("outdoor", "nature"),
    "park": ("outdoor", "nature"),
    "forest": ("outdoor", "nature"),
    "woods": ("outdoor", "nature"),
    "labyrinth": ("outdoor", "nature"),
    "hedge": ("outdoor", "nature"),
    "alps": ("outdoor", "nature"),
    "alpine": ("outdoor", "nature"),
    "mountain": ("outdoor", "nature"),
    "beach": ("outdoor", "nature"),
    "street": ("outdoor",),
    "road": ("outdoor",),
    "nature": ("nature",),
    "snow": ("outdoor", "snow"),
    "snowy": ("snow",),
    "winter": ("snow",),
    "night": ("night",),
    "nighttime": ("night",),
    "moonlit": ("night",),
    "moonlight": ("night",),
    "dusk": ("dusk", "warm"),
    "sunset": ("dusk", "warm"),
    "sunrise": ("dusk", "warm"),
    "dawn": ("dusk",),
    "golden": ("dusk", "warm"),
    "evening": ("dusk",),
    "overcast": ("overcast",),
    "cloudy": ("overcast",),
    "foggy": ("overcast",),
    "misty": ("overcast",),
    "rainy": ("overcast",),
    "diffuse": ("overcast",),
    "sunny": ("sunny",),
    "sun": ("sunny",),
    "sunlit": ("sunny",),
    "sunlight": ("sunny",),
    "midday": ("sunny", "day"),
    "noon": ("sunny", "day"),
    "day": ("day",),
    "daytime": ("day",),
    "daylight": ("day",),
    "morning": ("day",),
    "afternoon": ("day",),
    "arena": ("indoor", "sports"),
    "court": ("indoor", "sports"),
    "gym": ("indoor", "sports"),
    "stadium": ("sports",),
    "billiard": ("indoor", "sports"),
    "billiards": ("indoor", "sports"),
    "squash": ("sports",),
    "games": ("sports",),
    "bowling": ("indoor", "sports"),
    "circus": ("indoor", "sports"),
    "sports": ("sports",),
    "store": ("indoor", "commercial"),
    "shop": ("indoor", "commercial"),
    "market": ("indoor", "commercial"),
    "retail": ("commercial",),
    "school": ("indoor", "institutional"),
    "classroom": ("indoor", "institutional"),
    "hospital": ("indoor", "institutional"),
    "clinic": ("indoor", "institutional"),
    "lab": ("indoor", "institutional"),
    "laboratory": ("indoor", "institutional"),
    "museum": ("indoor", "institutional"),
    "library": ("indoor", "institutional"),
    "theater": ("indoor", "theatre"),
    "theatre": ("indoor", "theatre"),
    "stage": ("theatre",),
    "spotlight": ("theatre",),
    "glasshouse": ("indoor", "greenhouse", "nature"),
    "greenhouse": ("indoor", "greenhouse", "nature"),
    "conservatory": ("indoor", "greenhouse"),
    "warm": ("warm",),
    "tungsten": ("warm",),
    "candle": ("warm",),
    "candlelight": ("warm",),
    "amber": ("warm",),
    "incandescent": ("warm",),
    "cool": ("cool",),
    "cold": ("cool",),
    "fluorescent": ("cool", "indoor"),
    "clinical": ("cool",),
    "floodlight": ("hard_light",),
    "floodlit": ("hard_light",),
    "harsh": ("hard_light",),
    "soft": ("soft_light",),
    "dim": ("dim",),
    "dark": ("dim",),
    "bright": ("bright",),
}


def name_tokens(stem: str) -> list[str]:
    """Split an asset name into lowercase word tokens (snake, camel and digits)."""
    spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", stem)
    tokens = re.split(r"[^A-Za-z]+", spaced)
    return [t.lower() for t in tokens if len(t) > 1]


def material_tags_for_words(words: list[str]) -> list[str]:
    """Map words to material tags, adding family parents, in first-appearance order."""
    tags: list[str] = []
    for word in words:
        for tag in MATERIAL_SYNONYMS.get(word, ()):
            for item in (tag, MATERIAL_PARENTS.get(tag)):
                if item and item not in tags:
                    tags.append(item)
    return tags


def procedural_material_classes(words: list[str]) -> list[str]:
    """Procedural material classes (``glass``, ``water``) named by words, in order.

    Args:
        words: Hint words in order ("glossy near-black glass counter top" -> ["glass"]).

    Returns:
        Distinct classes in first-appearance order.
    """
    classes: list[str] = []
    for word in words:
        cls = PROCEDURAL_MATERIAL_WORDS.get(word)
        if cls and cls not in classes:
            classes.append(cls)
    return classes


def lighting_tags_for_words(words: list[str]) -> list[str]:
    """Map words to lighting tags in first-appearance order."""
    tags: list[str] = []
    for word in words:
        for tag in LIGHTING_SYNONYMS.get(word, ()):
            if tag not in tags:
                tags.append(tag)
    return tags


def text_words(text: str) -> list[str]:
    """Lowercase word tokens of free card text ("cool arena floodlight" -> cool, arena, ...)."""
    return [t for t in re.split(r"[^a-z]+", text.lower()) if len(t) > 1]


def weighted_material_tags(words: list[str], parent_weight: float = 0.8) -> dict[str, float]:
    """Material tags of a hint weighted by where they first appear.

    The first material word is what the object IS ("granite" in "polished granite with red
    plastic handle"); later ones are trim. The n-th distinct material word gets weight
    1 / (1 + n); a family parent reached through it gets ``parent_weight`` times that.

    Args:
        words: Hint words in order.
        parent_weight: Discount for a tag reached only through MATERIAL_PARENTS.

    Returns:
        Tag -> weight.
    """
    weights: dict[str, float] = {}
    rank = 0
    for word in words:
        tags = MATERIAL_SYNONYMS.get(word, ())
        if not tags:
            continue
        weight = 1.0 / (1 + rank)
        new = False
        for tag in tags:
            if tag not in weights or weights[tag] < weight:
                weights[tag] = weight
                new = True
            parent = MATERIAL_PARENTS.get(tag)
            if parent and weights.get(parent, 0.0) < parent_weight * weight:
                weights[parent] = parent_weight * weight
        rank += 1 if new else 0
    return weights
