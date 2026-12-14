"""ASI:One Interactive Card payload builders (pure dicts, unit-testable).

Envelope and payload shapes follow the official docs:
- https://innovationlab.fetch.ai/resources/docs/interactive-cards/asi-interactive-cards
- https://docs.agentverse.ai/documentation/advanced-usages/agent-driven-interactive-cards
Validate payloads in the Card Playground before the demo:
https://asi1.ai/developer/card-playground
Selections come back as JSON (direct @mention) or planner prose; the
conversation layer parses both, and every card message also carries a
full plain-text version so numbered replies always work as a fallback.
"""
from __future__ import annotations

import json

from .catalog import INTERESTS
from .recommend import Pick

RECIPIENTS = ["女朋友", "男朋友", "爸妈", "朋友", "同事", "孩子"]
BUDGETS = [("100", "¥100 以内"), ("300", "¥100–300"), ("500", "¥300–500"),
           ("1000", "¥500–1000"), ("2000", "¥1000 以上")]


def card_metadata(card_kind: str, payload: dict) -> dict:
    return {
        "card_protocol_version": "1",
        "requires_card_interaction": "true",
        "card_kind": card_kind,
        "card_payload": json.dumps(payload, ensure_ascii=False),
        "preferred_drawer_width_px": "540",
    }


def intake_form() -> dict:
    return {
        "title": "送什么 · 先告诉我三件事",
        "fields": [
            {"name": "recipient", "kind": "select", "label": "送给谁", "required": True,
             "options": [{"value": r, "label": r} for r in RECIPIENTS]},
            {"name": "budget", "kind": "select", "label": "预算（最高 ¥）", "required": True,
             "options": [{"value": v, "label": label} for v, label in BUDGETS]},
            {"name": "interest", "kind": "select", "label": "TA 最喜欢什么", "required": True,
             "options": [{"value": i, "label": i} for i in INTERESTS]},
            {"name": "note", "kind": "text", "label": "再补一句（可选，如：喜欢做饭、养猫）", "required": False},
        ],
        "submit_cta": {"label": "开始挑礼物", "selection": {"action": "submit_intake"}},
    }


def gifts_carousel(picks: list[Pick]) -> dict:
    return {
        "title": "为你挑的 3 件礼物",
        "subtitle": "点一件生成圣诞贺卡，或回复「换一批」",
        "items": [
            {
                "id": p.gift.id,
                "title": f"{p.label} · {p.gift.name}",
                "subtitle": p.reason,
                "badges": [{"label": p.label, "variant": "info"}],
                "secondary_text": f"¥{p.gift.price_low}–{p.gift.price_high}（参考价）",
                "primary_cta": {
                    "label": "选这件",
                    "selection": {"action": "pick_gift", "gift_id": p.gift.id},
                },
            }
            for p in picks
        ],
    }


def card_review(to_name: str, sender: str, gift_name: str, card_text: str) -> dict:
    return {
        "title": "你的圣诞贺卡",
        "summary_rows": [
            {"label": "收礼人", "value": to_name or "（未填）"},
            {"label": "落款", "value": sender or "（未填）"},
            {"label": "礼物", "value": gift_name},
            {"label": "贺卡文案", "value": card_text},
        ],
        "approve_cta": {"label": "就这张", "primary": True, "selection": {"action": "confirm_card"}},
        "reject_cta": {"label": "换一句文案", "selection": {"action": "new_card_text"}},
    }
