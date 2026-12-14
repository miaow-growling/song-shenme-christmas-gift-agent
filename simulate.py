"""Local conversation simulation (no uAgents / no network needed).

Usage: python simulate.py          # scripted demo conversation
       python simulate.py --chat   # type replies yourself
"""
from __future__ import annotations

import sys

from song_shenme.conversation import advance

SCRIPT = [
    "送女朋友，预算 300，喜欢咖啡和阅读",
    "1",            # 仪式感
    "1",            # 寄到家
    "不要香薰",      # free-text red flag (hard filter)
    "换一批",
    "1",            # pick first gift
    "小明 / Qiamiao",
    "就这张",
]


def run_script() -> None:
    state = None
    for user in SCRIPT:
        print(f"\n👤 {user}")
        state, reply = advance(state, user)
        print(f"🎄 {reply.text}")
        if reply.card_kind:
            print(f"   [Interactive Card: {reply.card_kind}]")


def run_chat() -> None:
    state, reply = advance(None, "")
    print(f"🎄 {reply.text}")
    while True:
        try:
            user = input("\n👤 ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        state, reply = advance(state, user)
        print(f"🎄 {reply.text}")


if __name__ == "__main__":
    run_chat() if "--chat" in sys.argv else run_script()
