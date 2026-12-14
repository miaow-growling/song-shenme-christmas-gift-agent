"""Christmas card text generation.

Template-based by default (works offline, no key needed).
Optional OpenAI integration point: set OPENAI_API_KEY *and* OPENAI_MODEL
in the environment (and USE_OPENAI_CARD=1) after claiming hackathon
credits. The key is read from the environment only, never hardcoded,
and any failure falls back to the template.
"""
from __future__ import annotations

import os

TEMPLATES = (
    "亲爱的{to}，圣诞快乐！今年的礼物是{gift}，希望它能陪你度过一个暖暖的冬天。愿新的一年，喜欢的事都如愿。—— {sender}",
    "Merry Christmas, {to}! 为你挑了{gift}，愿这个圣诞有雪、有光、也有我惦记你的心意。—— {sender}",
    "{to}，圣诞快乐！{gift}送到，快乐也一起送到。愿你新的一年被喜欢的人和事包围。—— {sender}",
)


def template_card(to_name: str, sender: str, gift_name: str, variant: int = 0) -> str:
    tpl = TEMPLATES[variant % len(TEMPLATES)]
    return tpl.format(to=to_name or "你", sender=sender or "我", gift=gift_name)


def generate_card(to_name: str, sender: str, gift_name: str, variant: int = 0) -> str:
    if os.getenv("USE_OPENAI_CARD") == "1" and os.getenv("OPENAI_API_KEY") and os.getenv("OPENAI_MODEL"):
        try:
            return _openai_card(to_name, sender, gift_name)
        except Exception:
            pass  # never let the card step break the flow
    return template_card(to_name, sender, gift_name, variant)


def _openai_card(to_name: str, sender: str, gift_name: str) -> str:
    # Lazy import: openai is an optional dependency.
    from openai import OpenAI

    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    resp = client.chat.completions.create(
        model=os.environ["OPENAI_MODEL"],  # TODO: confirm a model your account can use
        messages=[
            {"role": "system", "content": "Write a short, warm Christmas card message in Chinese, 2-3 sentences."},
            {"role": "user", "content": f"收礼人：{to_name}；落款：{sender}；礼物：{gift_name}"},
        ],
        max_tokens=200,
    )
    text = (resp.choices[0].message.content or "").strip()
    if not text:
        raise ValueError("empty card text")
    return text
