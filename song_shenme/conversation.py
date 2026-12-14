"""Multi-turn conversation state machine (pure Python, no uAgents import).

Primary workflow, completable entirely inside an ASI:One conversation:
intake (budget / recipient / interests) -> 3 follow-up questions
(style, delivery, red flags) -> 3 gift picks -> pick one -> Christmas card.
Accepts numbered replies, free text, and Interactive Card selection JSON.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

from . import cards
from .card import generate_card
from .catalog import CATALOG
from .recommend import GiftRequest, recommend_gifts

RECIPIENT_SYNONYMS = {
    "女朋友": "女朋友", "女友": "女朋友", "男朋友": "男朋友", "男友": "男朋友",
    "爸妈": "爸妈", "妈妈": "爸妈", "爸爸": "爸妈", "父母": "爸妈",
    "同事": "同事", "孩子": "孩子", "儿子": "孩子", "女儿": "孩子", "朋友": "朋友",
}
INTEREST_SYNONYMS = {
    "咖啡": "咖啡", "阅读": "阅读", "看书": "阅读",
    "游戏": "游戏", "运动": "运动", "健身": "运动", "跑步": "运动",
    "美妆": "美妆", "护肤": "美妆", "数码": "数码", "耳机": "数码",
    "家居": "家居", "音乐": "音乐", "美食": "美食", "旅行": "旅行", "旅游": "旅行",
    "宠物": "宠物", "毛孩子": "宠物", "养猫": "宠物", "养狗": "宠物",
}
STYLE_OPTIONS = {"1": "仪式", "2": "实用", "3": "惊喜"}
DELIVERY_OPTIONS = {"1": "寄到家", "2": "当面送", "3": "都可以"}
RED_FLAG_OPTIONS = {"1": "别送吃的", "2": "别太贵重", "3": "别太占地方", "4": "没有雷区"}


@dataclass
class Reply:
    text: str
    card_kind: str | None = None
    card_payload: dict | None = None
    end_session: bool = False


def new_state() -> dict:
    return {"stage": "intake", "recipient": "", "budget": 0, "interests": [],
            "style": "", "delivery": "", "red_flag_options": [], "red_flag_text": "",
            "offset": 0, "pick_ids": [], "chosen_gift_id": "",
            "card_to": "", "card_sender": "", "card_variant": 0}


# ASI:One routes messages to this agent via an @mention and pre-fills
# that mention on follow-ups, so incoming text routinely looks like
# "@agent1q... 送女朋友，预算 300..." or "@song-shenme-christma 1".
# Mentions are routing, not content: strip them before any parsing,
# otherwise digits inside an @agent1q... address (e.g. the "42" in
# ...wufx42wmudf...) get mistaken for the budget and numeric replies
# no longer start with the digit. The lookbehind keeps email-like
# text (foo@example.com) intact.
_MENTION_RE = re.compile(r"(?<![A-Za-z0-9_.\-])@[A-Za-z0-9][A-Za-z0-9_.\-]*")


def _strip_mentions(text: str) -> str:
    return re.sub(r"\s+", " ", _MENTION_RE.sub(" ", text or "")).strip()


# A budget number must stand on its own: digits embedded inside an
# alphanumeric token (agent addresses, handles, IDs) never match.
_BUDGET_NUM = r"(?<![A-Za-z0-9_])(\d{2,5})(?![A-Za-z0-9_])"


def _parse_budget(text: str) -> int:
    """Budget in CNY, or 0. Prefer 预算/¥/￥ amount, then 元/块/以内
    suffix, then a standalone number token."""
    text = _strip_mentions(text)
    band = re.search(_BUDGET_NUM + r"\s*[-–~到]\s*" + _BUDGET_NUM, text)
    if band:
        return int(band.group(2))
    for pattern in (
        r"(?:预算|¥|￥)\s*" + _BUDGET_NUM,
        _BUDGET_NUM + r"\s*(?:元|块|以内|以下)",
        r"(?:^|[\s，,、；;：:])(\d{2,5})(?=$|[\s，,、；;：:。])",
    ):
        amount = re.search(pattern, text)
        if amount:
            return int(amount.group(1))
    return 0


def _parse_intake(state: dict, text: str) -> None:
    text = _strip_mentions(text)
    for word, recipient in RECIPIENT_SYNONYMS.items():
        if word in text:
            state["recipient"] = recipient
            break
    found = []
    for word, interest in INTEREST_SYNONYMS.items():
        if word in text and interest not in found:
            found.append(interest)
    if "做饭" in text or "烹饪" in text:
        for extra in ("美食", "家居"):
            if extra not in found:
                found.append(extra)
    if found:
        state["interests"] = found
    budget = _parse_budget(text)
    if budget:
        state["budget"] = budget


def _intake_prompt(state: dict) -> Reply:
    missing = []
    if not state["recipient"]:
        missing.append("送给谁（女朋友/男朋友/爸妈/朋友/同事/孩子）")
    if not state["budget"]:
        missing.append("预算最高多少（比如 300）")
    if not state["interests"]:
        missing.append("TA 喜欢什么（咖啡/阅读/游戏/运动/美妆/数码/家居/音乐/美食/旅行/宠物，可多选）")
    text = ("🎄 我是「送什么」，帮你挑圣诞礼物。先告诉我：" + "；".join(missing)
            + "。\n比如直接回：送女朋友，预算 300，喜欢咖啡和阅读。")
    return Reply(text, "form", cards.intake_form())


def _request(state: dict) -> GiftRequest:
    return GiftRequest(
        budget=int(state["budget"] or 300), recipient=state["recipient"] or "朋友",
        interests=tuple(state["interests"]), style=state["style"], delivery=state["delivery"],
        red_flag_options=tuple(state["red_flag_options"]), red_flag_text=state["red_flag_text"],
    )


def _results_reply(state: dict) -> Reply:
    picks = recommend_gifts(_request(state), offset=state["offset"])
    state["pick_ids"] = [p.gift.id for p in picks]
    if not picks:
        state["stage"] = "q3_redflags"
        return Reply("雷区把礼物都排除光了 😅 换个雷区再试？回复 1 别送吃的 / 2 别太贵重 / 3 别太占地方 / 4 没有雷区，或直接写自由雷区。")
    lines = ["🎁 为你挑了这 3 件（参考价以平台为准）："]
    for i, p in enumerate(picks, 1):
        lines.append(f"\n{i}. [{p.label}] {p.gift.name} ¥{p.gift.price_low}–{p.gift.price_high}")
        lines.append(f"   {p.reason}")
        lines.append(f"   京东搜：{p.gift.jd_url}")
        lines.append(f"   淘宝搜：{p.gift.taobao_url}")
    lines.append("\n回复 1/2/3 选一件生成圣诞贺卡，或回复「换一批」。")
    return Reply("\n".join(lines), "carousel", cards.gifts_carousel(picks))


def _card_reply(state: dict) -> Reply:
    gift = next(g for g in CATALOG if g.id == state["chosen_gift_id"])
    text = generate_card(state["card_to"], state["card_sender"], gift.name, state["card_variant"])
    state["card_text"] = text
    return Reply(f"🎄 你的圣诞贺卡：\n\n{text}\n\n回复「就这张」完成，或「换一句」换个文案，或「重新开始」再挑一次。",
                 "review", cards.card_review(state["card_to"], state["card_sender"], gift.name, text))


def advance(state: dict | None, user_text: str) -> tuple[dict, Reply]:
    state = {**new_state(), **(state or {})}
    # Strip ASI:One @mention routing tokens first, so every stage
    # (intake, 1/2/3 replies, 不要香薰, 换一批, pick, card names,
    # 重新开始, card-selection JSON) parses the actual content.
    text = _strip_mentions((user_text or "").strip())

    selection = {}
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict) and "action" in parsed:
            selection = parsed
    except (ValueError, TypeError):
        pass
    if selection.get("action") == "submit_intake":
        state["recipient"] = selection.get("recipient", state["recipient"])
        state["budget"] = int(selection.get("budget") or state["budget"] or 0)
        if selection.get("interest"):
            state["interests"] = [selection["interest"]]
        _parse_intake(state, str(selection.get("note", "")))
        text = ""
    elif selection.get("action") == "pick_gift":
        text = str(selection.get("gift_id", ""))
    elif selection.get("action") == "confirm_card":
        text = "就这张"
    elif selection.get("action") == "new_card_text":
        text = "换一句"

    if text in ("重新开始", "再来", "restart", "start over"):
        state = new_state()
        return state, _intake_prompt(state)

    stage = state["stage"]
    if stage == "intake":
        if text:
            _parse_intake(state, text)
        if state["recipient"] and state["budget"] and state["interests"]:
            state["stage"] = "q1_style"
            return state, Reply(
                f"好，送{state['recipient']}、预算 ¥{state['budget']}、喜欢{'、'.join(state['interests'])}。\n"
                "问题 1/3：想要什么风格？回复数字：1 仪式感  2 实用  3 惊喜有趣")
        return state, _intake_prompt(state)

    if stage == "q1_style":
        state["style"] = STYLE_OPTIONS.get(text[:1], "")
        for word in ("仪式", "实用", "惊喜"):
            if word in text:
                state["style"] = word
        if not state["style"]:
            return state, Reply("问题 1/3：想要什么风格？回复数字：1 仪式感  2 实用  3 惊喜有趣")
        state["stage"] = "q2_delivery"
        return state, Reply("问题 2/3：怎么送？回复数字：1 寄到家  2 当面送  3 都可以")

    if stage == "q2_delivery":
        state["delivery"] = DELIVERY_OPTIONS.get(text[:1], "")
        for word in ("寄到家", "当面送", "都可以"):
            if word in text:
                state["delivery"] = word
        if not state["delivery"]:
            return state, Reply("问题 2/3：怎么送？回复数字：1 寄到家  2 当面送  3 都可以")
        state["stage"] = "q3_redflags"
        return state, Reply(
            "问题 3/3：有什么雷区要避开？回复数字：1 别送吃的  2 别太贵重  3 别太占地方  4 没有雷区\n"
            "也可以直接写自由雷区，比如「不要香薰」或「不要咖啡因」，我会硬排除、换一批也不会再出现。")

    if stage == "q3_redflags":
        options = []
        for digit, label in RED_FLAG_OPTIONS.items():
            if re.search(rf"(^|[，,、\s]){digit}($|[，,、\s])", text) or label in text:
                options.append(label)
        if "不要" in text:
            free = text
        elif options:
            free = re.sub(r"[1-4，,、\s]", "", text)
            free = free if len(free) >= 3 else ""
        else:
            free = text
        state["red_flag_options"] = [o for o in options if o != "没有雷区"]
        state["red_flag_text"] = "" if "没有雷区" in text else free
        state["stage"] = "results"
        state["offset"] = 0
        return state, _results_reply(state)

    if stage == "results":
        if "换一批" in text or "换一换" in text:
            state["offset"] += 3
            return state, _results_reply(state)
        chosen = ""
        if text in state["pick_ids"]:
            chosen = text
        elif text[:1] in "123" and len(state["pick_ids"]) >= int(text[:1]):
            chosen = state["pick_ids"][int(text[:1]) - 1]
        else:
            for gift in CATALOG:
                if gift.id in state["pick_ids"] and gift.name in text:
                    chosen = gift.id
        if not chosen:
            return state, Reply("回复 1/2/3 选一件生成圣诞贺卡，或回复「换一批」。")
        state["chosen_gift_id"] = chosen
        state["stage"] = "card_names"
        gift = next(g for g in CATALOG if g.id == chosen)
        return state, Reply(f"选了「{gift.name}」🎁 贺卡写给谁、落款写谁？比如回：小明 / Qiamiao。也可以回「跳过」。")

    if stage == "card_names":
        if text and text != "跳过":
            m = re.search(r"(?:写给|给)\s*([^，,/、]+)[，,/、\s]*(?:落款)?\s*(.*)", text)
            if m and "/" not in text:
                state["card_to"], state["card_sender"] = m.group(1).strip(), m.group(2).strip()
            elif "/" in text:
                parts = [p.strip() for p in text.split("/", 1)]
                state["card_to"], state["card_sender"] = parts[0], parts[1] if len(parts) > 1 else ""
            else:
                state["card_to"] = text
        state["stage"] = "done"
        return state, _card_reply(state)

    if "换一句" in text:
        state["card_variant"] += 1
        return state, _card_reply(state)
    if "就这张" in text or "确认" in text:
        return state, Reply("🎄 搞定！礼物和贺卡都选好了，圣诞快乐！想再挑一次就回「重新开始」。",
                            end_session=True)
    return state, _card_reply(state)
