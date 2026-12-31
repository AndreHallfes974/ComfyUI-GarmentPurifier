"""
ComfyUI-GarmentPurifier (v2.0)
Dedicated bilingual (English + Chinese) semantic purifier for Florence-2 / VLM garment captions
in virtual try-on workflows.

Upgrades in v2.0:
- Full English + Chinese (中英双语) garment, lingerie, swimwear, shibari/bondage & accessory conflict detection
  so Chinese hints (e.g. 项圈, 丝袜, 吊带, 露肩, 绳缚, 蝴蝶结, 长袖, 裙摆) never collide with dynamic negatives.
- Automatic phrase deduplication & VLM quality-filler scrubbing (strips empty boilerplate like "high resolution").
- Configurable `curvy_figure_emphasis` optional toggle (default True for 100% backward compatibility with existing
  workflows, switchable to neutral exact-body-proportion preservation for general open-source users).
- 100% backward-compatible with all v1 workflows.
"""

import re
from typing import List, Tuple

# Full-spectrum garment, minimalist lingerie/swimwear, shibari/bondage, and pasties vocabulary (EN + ZH)
_GARMENT_TERMS_EN = (
    r"wearing|wears|dressed\s+in|clad\s+in|outfit|clothing|clothes|garment|attire|costume|uniform|"
    r"dress|gown|sundress|minidress|skirt|miniskirt|shorts|hotpants|pants|trousers|jeans|leggings|tights|"
    r"stockings|socks|thigh-high|knee-high|pantyhose|fishnet|fishnets|"
    r"top|shirt|blouse|t-shirt|tee|tank|camisole|crop\s+top|tube\s+top|halter|corset|bustier|bodysuit|leotard|jumpsuit|romper|"
    r"jacket|coat|blazer|cardigan|sweater|hoodie|vest|parka|trench|"
    r"kimono|yukata|cheongsam|qipao|hanfu|maid|sailor|apron|robe|cape|cloak|armor|"
    r"scarf|tie|bowtie|necktie|belt|belts|suspenders|gloves|mittens|"
    r"boots|shoes|heels|sandals|sneakers|loafers|slippers|footwear|"
    r"sleeves?|strapless|off-the-shoulder|sleeveless|neckline|plaid|striped|floral|ruffled|pleated|corseted|buttoned|zippered|"
    r"denim|leather|silk|satin|velvet|chiffon|lace|sheer|mesh|translucent|transparent|see-through|cutout|backless|low-cut|high-cut|"
    r"bikini|micro\s*-?\s*bikini|microbikini|slingkini|slingshot|sling|monokini|swimsuit|swimwear|bathing\s+suit|"
    r"lingerie|underwear|undergarments?|bra|bralette|open-cup|shelf\s+bra|panties|panty|briefs|"
    r"thong|g-string|c-string|micro\s+thong|string\s+bottom|tie-side|triangle\s+top|"
    r"garter|garters|garter\s+belt|teddy|babydoll|chemise|negligee|crotchless|open-crotch|keyhole|bunny\s+suit|"
    r"rope|ropes|cord|cords|twine|hemp|shibari|kinbaku|bondage|bound|tied\s+(?:around|across|over|tightly|up)|wrapped\s+(?:around|across|in|with)|knotted|knots|"
    r"harness|straps?|strapped|pasties|pasty|nipple\s+(?:covers?|stickers?|tape|tassels?|rings?|piercings?)|"
    r"adhesive\s+tape|electrical\s+tape|black\s+tape|white\s+tape|cross\s+tape|x-tape|tape\s+(?:across|over|covering|on)|"
    r"band-?aid|bandages?|gauze|wrappings?|"
    r"chains?|body\s+chain|waist\s+chain|choker|collar|leash|cuffs?|handcuffs|shackles|o-ring|metal\s+rings?|buckles?|studs|spikes|"
    r"latex|pvc|vinyl|tassels?|blindfold|gag|bunny\s+ears|cat\s+ears"
)

_GARMENT_TERMS_ZH = (
    r"连衣裙|长裙|短裙|百褶裙|半身裙|裙摆|礼服|婚纱|汉服|旗袍|和服|浴衣|女仆装|水手服|制服|校服|兔女郎|"
    r"上衣|衬衫|衬衣|T恤|背心|吊带|抹胸|露肩|露脐|紧身衣|连体衣|泳衣|比基尼|死库水|内衣|文胸|胸罩|内裤|丁字裤|情趣内衣|"
    r"丝袜|黑丝|白丝|渔网袜|过膝袜|吊带袜|裤袜|长裤|短裤|热裤|牛仔裤|外套|夹克|风衣|大衣|毛衣|卫衣|马甲|披风|斗篷|"
    r"蕾丝|薄纱|透视|网纱|镂空|皮衣|乳胶|项圈|颈环|挂脖|束缚带|背带|肩带|绳缚|龟甲缚|麻绳|绷带|胶带|胸贴|创可贴|蝴蝶结|丝带|袖子|长袖|短袖|手套|锁链|手铐|高跟鞋|长靴|短靴"
)

_GARMENT_RE = re.compile(rf"(?:\b(?:{_GARMENT_TERMS_EN})\b|(?:{_GARMENT_TERMS_ZH}))", re.IGNORECASE)

_NOISE_SUBJECT_RE = re.compile(
    r"^(?:"
    r"(?:her|his|their|the\s+(?:woman|girl|man|person|character|model)'?s)\s+"
    r"(?:hair|eyes|eyebrows|eyelashes|face|cheeks|lips|mouth|nose|expression|gaze|pose|posture|skin|complexion)\b"
    r"|(?:the\s+)?background\b"
    r"|in\s+the\s+background\b"
    r"|(?:the\s+)?lighting\b"
    r"|(?:the\s+)?camera\b"
    r"|(?:the\s+)?(?:overall\s+)?(?:mood|atmosphere|color\s+palette|style|art\s+style)\b"
    r")",
    re.IGNORECASE,
)

_LEADING_INTRO_RE = re.compile(
    r"^(?:(?:the\s+image|this\s+image|the\s+photo|the\s+picture|this\s+is)\s+(?:shows|features|depicts|is|a)\s+)?"
    r"(?:a\s+|an\s+|the\s+)?"
    r"[^.!?]*?\b(?:"
    r"is\s+wearing|are\s+wearing|wearing|wears|"
    r"is\s+dressed\s+in|are\s+dressed\s+in|dressed\s+in|clad\s+in|"
    r"is\s+bound\s+(?:in|with)|bound\s+(?:in|with)|"
    r"is\s+tied\s+(?:in|with|up\s+in|up\s+with)|"
    r"is\s+wrapped\s+(?:in|with)|"
    r"is\s+covered\s+(?:only\s+)?(?:in|with|by)|"
    r"has\s+on|has"
    r")\s+",
    re.IGNORECASE,
)

_IN_OUTFIT_INTRO_RE = re.compile(
    r"^(?:(?:the\s+image|this\s+image|the\s+photo|the\s+picture)\s+(?:shows|features|depicts|is)\s+)?"
    r"(?:a\s+|an\s+|the\s+)?(?:digital\s+illustration|anime\s+illustration|3d\s+render|photograph|photo|drawing|painting|portrait|picture)\s+of\s+"
    r"[^.!?]*?\bin\s+(?=(?:a|an|the)\s+[^.!?]*\b(?:" + _GARMENT_TERMS_EN + r")\b)",
    re.IGNORECASE,
)

_TRAILING_NOISE_RE = re.compile(
    r"(?:"
    r",\s*(?:while\s+|as\s+(?:she|he)\s+|with\s+(?:her|his|one|both)\s+(?:hands?|arms?|hair|head|face|eyes|mouth|chin)\b|"
    r"standing\b|sitting\b|kneeling\b|lying\b|leaning\b|posing\b|looking\b|smiling\b|staring\b|facing\b)[^.!?]*"
    r"|\s+(?:displayed|laid\s+flat|hanging|placed)\s+on\s+[^.!?]*"
    r"|\s+displayed\b"
    r"|\s+worn\s+by\s+[^.!?]*"
    r"|\s+(?:standing|sitting|kneeling|lying|posing)\s+(?:on|in|at|by|near|against)\s+[^.!?]*"
    r"|\s+on\s+(?:her|his)\s+feet\b"
    r"|\s+on\s+a\s+(?:white|gray|grey|black|wooden|plain|solid|neutral|studio|blank)\s+[^.!?]*"
    r"|\s+against\s+a\s+[^.!?]*"
    r"|\s+in\s+a\s+(?:studio|bedroom|room|white|plain|outdoor|indoor|brightly\s+lit|dimly\s+lit)[^.!?]*"
    r")",
    re.IGNORECASE,
)

_INLINE_MODEL_TRAITS_RE = re.compile(
    r"\bwith\s+(?:long|short|curly|wavy|straight|blonde|brunette|black|brown|red|pink|pastel|silver|white|green|blue|purple|colorful)\s+[^,;.]*?\bhair\b\s*(?:and\s+)?",
    re.IGNORECASE,
)

_QUALITY_BOILERPLATE_RE = re.compile(
    r",?\s*\b(?:masterpiece|best\s+quality|high\s+resolution|ultra\s*-?\s*detailed|8k|4k|photorealistic|highly\s+detailed)\b",
    re.IGNORECASE,
)

_FALLBACK_HAIR_POSE_RE = re.compile(
    r"(?:^|(?<=[.!?]\s))(?:[^.!?]*\b(?:hair|eyes|expression|looking\s+at\s+the\s+(?:viewer|camera)|background\s+is|hand\s+on\s+her\s+hip)\b[^.!?]*[.!?]?\s*)",
    re.IGNORECASE,
)

# Bilingual (EN + ZH) dynamic anti-conflict feature detectors
_HAS_NECK_CHEST_STRAPS_RE = re.compile(
    r"(?:\b(?:choker|collar|halter|harness|rope|ropes|shibari|kinbaku|bondage|chain|necklace|scarf|tie|bowtie|necktie|sling|slingshot|criss-?cross)\b"
    r"|项圈|颈环|挂脖|束缚带|绳缚|龟甲缚|麻绳|锁链|领带|领结|围巾|项链)",
    re.IGNORECASE,
)
_HAS_SHOULDER_STRAPS_RE = re.compile(
    r"(?:\b(?:straps?|spaghetti|camisole|tank|halter|overalls|suspenders|bra|bralette|bikini|harness|rope|shibari|bondage|sleeves?|jacket|coat|shirt|blouse|sweater|hoodie|cardigan|robe|hanfu|kimono|uniform|dress|gown)\b"
    r"|肩带|吊带|背带|挂脖|文胸|胸罩|比基尼|泳衣|绳缚|麻绳|袖|外套|衬衫|连衣裙|汉服|和服|制服|背心)",
    re.IGNORECASE,
)
_HAS_SLEEVES_OR_ARM_WEAR_RE = re.compile(
    r"(?:\b(?:sleeves?|long-sleeved|short-sleeved|jacket|coat|blazer|cardigan|sweater|hoodie|blouse|shirt|robe|hanfu|kimono|gloves|armband|armlet|cuffs?|shackles|rope|ropes|shibari|bondage)\b"
    r"|袖子|长袖|短袖|外套|夹克|风衣|大衣|毛衣|卫衣|衬衫|汉服|和服|手套|臂环|袖套|手铐|绳缚|麻绳)",
    re.IGNORECASE,
)
_HAS_SKIRT_OR_DRESS_RE = re.compile(
    r"(?:\b(?:dress|gown|sundress|minidress|skirt|miniskirt|robe|kimono|yukata|hanfu|cheongsam|qipao|babydoll|chemise|negligee|cape|cloak|apron)\b"
    r"|裙|礼服|婚纱|汉服|旗袍|和服|浴衣|女仆|围裙|斗篷|披风|睡裙)",
    re.IGNORECASE,
)
_HAS_SHEER_OR_RIBBON_RE = re.compile(
    r"(?:\b(?:sheer|tulle|chiffon|transparent|translucent|see-through|veil|ribbon|ribbons|bow|bows)\b"
    r"|薄纱|网纱|透视|头纱|丝带|缎带|蝴蝶结|飘带)",
    re.IGNORECASE,
)
_HAS_TAPE_OR_PASTIES_RE = re.compile(
    r"(?:\b(?:tape|pasties|pasty|band-?aid|bandage|gauze|stickers?)\b"
    r"|胶带|胸贴|创可贴|绷带|纱布|贴纸)",
    re.IGNORECASE,
)
_BARE_NECK_SHOULDERS_RE = re.compile(
    r"(?:\b(?:strapless|tube\s+top|bandeau|pasties|pasty|c-string|micro\s+thong|off-the-shoulder)\b"
    r"|抹胸|无肩带|一字肩|露肩|胸贴|丁字裤)",
    re.IGNORECASE,
)


def _dedup_phrases(phrases: List[str]) -> List[str]:
    seen = set()
    result = []
    for p in phrases:
        key = re.sub(r"\s+", " ", p.lower()).strip(" ,.;:")
        if key and key not in seen:
            seen.add(key)
            result.append(p)
    return result


def extract_pure_garment(raw_caption: str) -> str:
    """Extract only garment/lingerie/swimwear/shibari/pasties descriptions from a VLM caption (EN + ZH)."""
    text = re.sub(r"\s+", " ", (raw_caption or "").strip())
    if not text:
        return ""

    sentences = [s.strip() for s in re.split(r"(?<=[.!?。！？])\s+", text) if s.strip()]
    kept = []

    for sent in sentences:
        if _NOISE_SUBJECT_RE.match(sent):
            continue
        if not _GARMENT_RE.search(sent):
            continue

        cleaned = sent
        if _LEADING_INTRO_RE.search(cleaned):
            cleaned = _LEADING_INTRO_RE.sub("", cleaned, count=1)
        elif _IN_OUTFIT_INTRO_RE.search(cleaned):
            cleaned = _IN_OUTFIT_INTRO_RE.sub("", cleaned, count=1)

        cleaned = _TRAILING_NOISE_RE.sub("", cleaned)
        cleaned = _INLINE_MODEL_TRAITS_RE.sub("", cleaned)
        cleaned = _QUALITY_BOILERPLATE_RE.sub("", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip(" ,.;:，。；：")

        if cleaned and _GARMENT_RE.search(cleaned):
            kept.append(cleaned)

    kept = _dedup_phrases(kept)
    if kept:
        return "; ".join(kept)

    fallback = _FALLBACK_HAIR_POSE_RE.sub("", text)
    fallback = _TRAILING_NOISE_RE.sub("", fallback)
    fallback = _QUALITY_BOILERPLATE_RE.sub("", fallback)
    fallback = re.sub(r"\s+", " ", fallback).strip(" ,.;:，。；：")
    return fallback if fallback else text


def build_dynamic_negative(pure_garment: str, strict_remove_old_outfit: bool, curvy_figure_emphasis: bool = True) -> str:
    """Build a dynamic bilingual anti-conflict negative prompt that suppresses old remnants without fighting target garment."""
    neg_terms = [
        "worst quality", "low quality", "blurry", "deformed", "bad anatomy", "bad hands",
        "watermark", "text", "different person", "altered face", "changed hair",
        "changed pose", "changed background", "keeping original old outfit", "unchanged clothes",
        "style mismatch", "mismatched lighting", "pasted sticker look",
    ]
    if curvy_figure_emphasis:
        neg_terms.extend(["shrunken hips", "narrowed hips", "flattened buttocks", "cut-off hips"])

    if strict_remove_old_outfit:
        neg_terms.extend([
            "remnants of original outfit",
            "recolored original clothing",
            "extra unrequested fabric",
        ])

        if not _HAS_SKIRT_OR_DRESS_RE.search(pure_garment):
            neg_terms.extend(["leftover old dress", "leftover skirt train", "trailing skirt"])

        if not _HAS_SHEER_OR_RIBBON_RE.search(pure_garment):
            neg_terms.extend([
                "leftover sheer tulle", "floating ribbons", "trailing ribbons",
                "waist bow", "back bow", "neck bow", "leftover ribbons", "leftover bows",
            ])

        if not _HAS_NECK_CHEST_STRAPS_RE.search(pure_garment):
            neg_terms.extend([
                "choker", "neck strap", "halter strap", "chest harness",
                "chest straps", "bondage harness", "unrequested neck band",
            ])

        if not _HAS_SHOULDER_STRAPS_RE.search(pure_garment):
            neg_terms.extend(["shoulder straps", "neck straps"])

        if not _HAS_SLEEVES_OR_ARM_WEAR_RE.search(pure_garment):
            neg_terms.extend(["leftover sleeves", "armband", "arm strap", "arm buckle"])

        if not _HAS_TAPE_OR_PASTIES_RE.search(pure_garment):
            neg_terms.extend(["unrequested tape", "band-aid"])

    return ", ".join(_dedup_phrases(neg_terms))


class GarmentCaptionPurifier:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "raw_caption": ("STRING", {"forceInput": True}),
                "strict_remove_old_outfit": (
                    "BOOLEAN",
                    {
                        "default": True,
                        "tooltip": "Force complete removal of original outfit remnants and activate dynamic anti-conflict negative prompt.",
                    },
                ),
                "preserve_art_style": (
                    "BOOLEAN",
                    {
                        "default": True,
                        "tooltip": "Align the new outfit's brushwork, lineart, shading, and lighting to Image 1's art style.",
                    },
                ),
            },
            "optional": {
                "extra_garment_hint": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "tooltip": "Optional extra outfit/shibari/pasties/C-string detail (supports English & Chinese; leave blank for automatic swapping).",
                    },
                ),
                "curvy_figure_emphasis": (
                    "BOOLEAN",
                    {
                        "default": True,
                        "tooltip": "Explicitly guard against hip/silhouette slimming during try-on (turn off for neutral general body preservation).",
                    },
                ),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "STRING")
    RETURN_NAMES = ("pure_garment_caption", "moss_edit_prompt", "moss_negative_prompt")
    FUNCTION = "purify"
    CATEGORY = "utils/prompt"

    def purify(
        self,
        raw_caption: str,
        strict_remove_old_outfit: bool = True,
        preserve_art_style: bool = True,
        extra_garment_hint: str = "",
        curvy_figure_emphasis: bool = True,
    ) -> Tuple[str, str, str]:
        pure = extract_pure_garment(raw_caption)
        hint = (extra_garment_hint or "").strip(" ,.;:，。；：")
        if hint:
            pure = f"{pure}; {hint}" if pure else hint

        parts = [f"Completely replace the character's entire original outfit in Image 1 with ONLY: {pure}."]

        if strict_remove_old_outfit:
            parts.append(
                "Erase every trace of the previous attire cleanly so all uncovered areas show only smooth natural skin "
                "and the original background seamlessly."
            )
            if (
                _BARE_NECK_SHOULDERS_RE.search(pure)
                and not _HAS_NECK_CHEST_STRAPS_RE.search(pure)
                and not _HAS_SLEEVES_OR_ARM_WEAR_RE.search(pure)
            ):
                parts.append(
                    "The character's neck, collarbone, upper chest, shoulders, and upper arms are completely bare smooth natural skin."
                )

        if curvy_figure_emphasis:
            parts.append(
                "Strictly preserve the character's exact full curvy figure, full rounded hips, generous glute curve, "
                "and full thighs from Image 1 without ever shrinking, slimming, or narrowing her silhouette."
            )
        else:
            parts.append(
                "Strictly preserve the character's exact original body proportions and natural silhouette from Image 1."
            )

        parts.append(
            "Keep the exact same character identity, face, eyes, hair color, hairstyle, skin tone, "
            "exact body pose, limb and hand positions, expression, camera angle, lighting, "
            "and background of Image 1 completely unchanged."
        )

        if preserve_art_style:
            parts.append(
                "Seamlessly render the new outfit in the exact art style, brushwork, lineart, shading, "
                "and lighting of Image 1 so it naturally belongs to Image 1."
            )

        moss_prompt = " ".join(parts)
        moss_neg = build_dynamic_negative(pure, strict_remove_old_outfit, curvy_figure_emphasis)
        return (pure, moss_prompt, moss_neg)


NODE_CLASS_MAPPINGS = {
    "GarmentCaptionPurifier": GarmentCaptionPurifier,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "GarmentCaptionPurifier": "纯服装语义提纯引擎 v2 (中英双语/全品类/极简内衣/绳缚/动态防冲突)",
}
