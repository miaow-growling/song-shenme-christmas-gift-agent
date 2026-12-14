"""Gift recommendation tool.

This is the substantive tool execution behind the agent: it filters a
33-gift catalog by hard red-flag exclusions, scores the rest against
budget / recipient / interests / style / delivery, guarantees a pet gift
in the top 3 when 宠物 is an interest, and returns 3 labelled picks
(首选 / 稳妥 / 惊喜) with reasons and JD/Taobao search links.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .catalog import CATALOG, Gift

LABELS = ("首选", "稳妥", "惊喜")

# Free-text red flag -> tags that must be excluded (hard filter).
RED_FLAG_TAG_RULES: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    (("香薰", "香味", "有味道", "scented", "aroma"), ("aromatherapy", "scented")),
    (("咖啡因", "caffeine"), ("caffeine",)),
    (("咖啡", "coffee"), ("coffee", "caffeine")),
    (("吃的", "食物", "零食", "food"), ("food",)),
    (("贵重", "太贵", "别太贵", "pricey"), ("pricey",)),
    (("占地方", "太大", "bulky"), ("bulky",)),
    (("宠物", "pet"), ("pet",)),
)

# Selected red-flag options from Q3 -> tags.
RED_FLAG_OPTION_TAGS = {
    "别送吃的": ("food",),
    "别太贵重": ("pricey",),
    "别太占地方": ("bulky",),
    "没有雷区": (),
}


@dataclass
class GiftRequest:
    budget: int  # max CNY the user wants to spend
    recipient: str = "朋友"
    interests: tuple[str, ...] = ()
    style: str = ""  # 仪式 / 实用 / 惊喜
    delivery: str = ""  # 寄到家 / 当面送 / 都可以
    red_flag_options: tuple[str, ...] = ()
    red_flag_text: str = ""


@dataclass
class Pick:
    label: str
    gift: Gift
    score: float
    reason: str
    over_budget: bool = False

    def to_dict(self) -> dict:
        g = self.gift
        return {
            "label": self.label,
            "id": g.id,
            "name": g.name,
            "price_range_cny": [g.price_low, g.price_high],
            "reason": self.reason,
            "over_budget": self.over_budget,
            "jd_search_url": g.jd_url,
            "taobao_search_url": g.taobao_url,
        }


def _excluded_tags(req: GiftRequest) -> set[str]:
    tags: set[str] = set()
    for opt in req.red_flag_options:
        tags.update(RED_FLAG_OPTION_TAGS.get(opt, ()))
    text = (req.red_flag_text or "").lower()
    for needles, mapped in RED_FLAG_TAG_RULES:
        if any(n.lower() in text for n in needles):
            tags.update(mapped)
    return tags


def _free_text_terms(req: GiftRequest) -> list[str]:
    """Generic terms from free-text red flags, e.g. 不要香薰 -> 香薰."""
    text = req.red_flag_text or ""
    terms = []
    for chunk in re.split(r"[，,、/；;。\s]+", text):
        term = re.sub(r"^(不要|别送|别|不送|拒绝|no\s+)", "", chunk.strip(), flags=re.I)
        if len(term) >= 2:
            terms.append(term.lower())
    return terms


def is_hard_excluded(gift: Gift, req: GiftRequest) -> bool:
    """Hard filter: excluded gifts never reappear, even after reshuffles."""
    if _excluded_tags(req) & set(gift.tags):
        return True
    haystack = f"{gift.name} {gift.keyword} {' '.join(gift.tags)}".lower()
    return any(term in haystack for term in _free_text_terms(req))


def _score(gift: Gift, req: GiftRequest) -> float:
    score = 0.0
    matched = [i for i in req.interests if i in gift.interests]
    score += 40 * len(matched)
    if req.recipient in gift.recipients:
        score += 15
    if req.style and req.style in gift.styles:
        score += 12
    # Budget: reward a comfortable fit, penalise stretching past it.
    if gift.price_high <= req.budget:
        score += 20
    elif gift.price_low <= req.budget:
        score += 8
    else:
        score -= 35 + (gift.price_low - req.budget) / 20
    # Very high budget: don't lead with a ¥100 trinket if pricier fits exist.
    if req.budget >= 1000:
        score += min(gift.price_mid / 100, 12)
    if req.delivery == "寄到家" and "bulky" in gift.tags:
        score -= 4  # shipping friction only; never overrides pet guarantee
    if req.delivery == "当面送" and req.style == "仪式":
        score += 3
    return score


def _reason(gift: Gift, req: GiftRequest, over_budget: bool) -> str:
    bits = []
    matched = [i for i in req.interests if i in gift.interests]
    if matched:
        bits.append(f"正中 TA 喜欢的{'、'.join(matched)}")
    if req.style and req.style in gift.styles:
        bits.append(f"走{req.style}路线")
    if over_budget:
        bits.append(f"参考价 ¥{gift.price_low}–{gift.price_high}，略超 ¥{req.budget} 预算，是库里最接近的选择")
    else:
        bits.append(f"参考价 ¥{gift.price_low}–{gift.price_high}，在 ¥{req.budget} 预算内")
    return "；".join(bits) + f"。{gift.blurb}"


def ranked_pool(req: GiftRequest) -> list[tuple[Gift, float]]:
    pool = [g for g in CATALOG if not is_hard_excluded(g, req)]
    return sorted(((g, _score(g, req)) for g in pool), key=lambda x: (-x[1], x[0].price_mid, x[0].id))


def recommend_gifts(req: GiftRequest, offset: int = 0, count: int = 3) -> list[Pick]:
    """Return `count` picks. `offset` implements 换一批 within the filtered pool."""
    ranked = ranked_pool(req)
    if not ranked:
        return []
    # Reshuffle: rotate through the *filtered* ranked pool only.
    start = offset % len(ranked)
    rotated = ranked[start:] + ranked[:start]
    chosen = rotated[:count]

    # Pet guarantee: 宠物 interest -> at least one pet gift in top 3,
    # whenever a pet gift survives the hard filter (incl. 仪式+寄到家).
    if "宠物" in req.interests and not any("pet" in g.tags for g, _ in chosen):
        pet_candidates = [(g, s) for g, s in ranked if "pet" in g.tags]
        if pet_candidates:
            # Prefer a pet gift that fits the budget; otherwise the best pet gift.
            in_budget = [c for c in pet_candidates if c[0].price_low <= req.budget]
            best_pet = (in_budget or pet_candidates)[0]
            chosen = chosen[: count - 1] + [best_pet]

    picks = []
    for i, (gift, score) in enumerate(chosen):
        over = gift.price_low > req.budget
        picks.append(Pick(LABELS[i] if i < len(LABELS) else f"备选{i+1}", gift, round(score, 1),
                          _reason(gift, req, over), over))
    return picks
