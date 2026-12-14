"""Song Shenme — Fetch.ai / ASI:One agent entry point.

Implements the Agent Chat Protocol (ACP) with uAgents so the agent can be
registered on Agentverse and discovered / used directly inside ASI:One.
The whole gift workflow (intake -> 3 questions -> 3 picks -> card) runs
inside the chat; no custom frontend is required.

Docs this follows:
- https://innovationlab.fetch.ai/resources/docs/examples/chat-protocol/asi-compatible-uagents
- https://innovationlab.fetch.ai/resources/docs/agentverse/agentverse-sdk-uagents
- https://innovationlab.fetch.ai/resources/docs/interactive-cards/asi-interactive-cards

Run:  cp .env.example .env   # set AGENT_SEED_PHRASE to your own secret phrase
      pip install -r requirements.txt
      python agent.py
"""
from __future__ import annotations

import os

from dotenv import load_dotenv
from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    EndSessionContent,
    MetadataContent,
    TextContent,
    chat_protocol_spec,
)

from song_shenme import cards
from song_shenme.conversation import advance

load_dotenv()

seed = os.getenv("AGENT_SEED_PHRASE")
if not seed:
    raise RuntimeError(
        "AGENT_SEED_PHRASE is not set. Invent a private seed phrase, put it in .env "
        "(see .env.example), and never commit or share it. The same seed must be "
        "used for Agentverse registration."
    )

agent = Agent(
    name="song-shenme",
    seed=seed,
    port=int(os.getenv("PORT", "8001")),
    mailbox=True,
    publish_agent_details=True,
)

chat_proto = Protocol(spec=chat_protocol_spec)


@chat_proto.on_message(ChatMessage)
async def handle_message(ctx: Context, sender: str, msg: ChatMessage):
    await ctx.send(sender, ChatAcknowledgement(acknowledged_msg_id=msg.msg_id))
    text = "".join(item.text for item in msg.content if isinstance(item, TextContent))
    state = ctx.storage.get(sender) or {}
    state, reply = advance(state, text)
    ctx.storage.set(sender, state)

    content: list = [TextContent(type="text", text=reply.text)]
    if reply.card_kind and reply.card_payload:
        content.append(
            MetadataContent(
                type="metadata",
                metadata=cards.card_metadata(reply.card_kind, reply.card_payload),
            )
        )
    if reply.end_session:
        content.append(EndSessionContent(type="end-session"))
    await ctx.send(sender, ChatMessage(content=content))


@chat_proto.on_message(ChatAcknowledgement)
async def handle_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
    ctx.logger.info(f"ACK from {sender} for {msg.acknowledged_msg_id}")


# publish_manifest=True publishes AgentChatProtocol so Agentverse / ASI:One
# can discover that this agent speaks the chat protocol.
agent.include(chat_proto, publish_manifest=True)

if __name__ == "__main__":
    agent.run()
