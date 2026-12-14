# Song Shenme — What Should I Gift? 🎄

A Christmas gift agent you can hire inside **ASI:One**: tell it who the gift
is for, your budget, and what they like; answer three quick questions
(style, delivery, red flags); get **three concrete gift picks** you can
actually buy, plus a shareable Christmas card message.

Built for the **Merry Shipmas** hackathon (Dec 12–19, 2026),
Fetch.ai main challenge **“Hire Your Next Agent”**.
Submissions due **Dec 19, 23:59 PT** (Dec 20, 15:59 Beijing).

> **Honest status (2026-12-14):** the agent code, recommendation tool,
> conversation flow, Interactive Card payloads and local tests are done
> and verified locally, including `hosted_agent.py`, the single-file
> Agentverse **Hosted Agent** version, which is now the **recommended
> registration route** (no local machine or public endpoint to keep
> online for judging). The Hosted Agent was created in Agentverse
> (Song Shenme Christmas Gifts, @song-shenme-christma). The first paste
> of `hosted_agent.py` failed to start in the hosted runner
> (`AttributeError: 'NoneType' object has no attribute '__dict__'`;
> root cause reproduced locally: `from __future__ import annotations`
> + dataclasses under a hosted exec namespace not registered in
> `sys.modules`). The fixed version (no future annotations,
> module-registration shim, `protocol` variable name, defensive
> imports/storage) was re-pasted and **started successfully**
> (logs: “Successfully started agent”, “Registered to Almanac fast
> track”), and a **live ASI:One reply is verified**: messaging
> `@agent1q... 送女朋友，预算 300，喜欢咖啡和阅读` got a reply from
> Song Shenme Christmas Gifts asking question 1/3. That live test also
> found a real bug: the reply said **预算 ¥42**, because the budget
> regex matched the “42” inside the @agent address before reaching
> 预算 300. Mention stripping + robust budget parsing were fixed
> in both `hosted_agent.py` and `song_shenme/conversation.py`,
> verified locally (13 unit tests), then **deployed to the live
> Hosted Agent through the Agentverse hosting API** on 2026-12-14
> (logs: “Successfully started agent”, Almanac registration normal).
> Two full live relay conversations against the deployed agent,
> with an @agent-address prefix on every message to reproduce
> ASI:One routing, then passed: girlfriend / 预算 ¥300 (no longer
> ¥42) / coffee + reading → 不要香薰 hard-filtered across 换一批 →
> gift pick → Christmas card → 就这张, with Interactive Card
> metadata present; and friend / 预算 ¥200 / 宠物 → all three picks
> were pet gifts. Public GitHub publication, live Nebius model
> wiring (no key added yet), the Agentverse profile/discovery
> polish, saving the ASI:One link to Merry Shipmas, real users and
> the demo video are **not done yet** — see the checklist at the
> bottom. Nothing below claims otherwise.

## Why hire it?

Everyone gets stuck on the same December question: *what do I buy for
this person?* Song Shenme turns a budget, a recipient and three quick
answers into three buyable picks with reasons — and it respects hard
exclusions: say “不要香薰” (no aromatherapy) and aromatherapy gifts
never come back, even after reshuffling. Say they love pets and at
least one pet gift is guaranteed in the top 3.

## How the workflow runs (entirely in ASI:One chat)

1. **Intake** — recipient, budget, interests (11 interests incl. 宠物),
   as free text, numbered replies, or an Interactive **form** card.
2. **Three follow-ups** — style （仪式/实用/惊喜）, delivery
   （寄到家/当面送/都可以）, red flags (preset options + free text).
3. **Tool execution** — `song_shenme/recommend.py` hard-filters the
   33-gift catalog by red flags, scores by budget/recipient/interest/
   style/delivery, applies the pet guarantee, and returns
   首选/稳妥/惊喜 picks with reference prices, reasons and JD/Taobao
   search links, shown as text + an Interactive **carousel** card.
   “换一批” reshuffles *inside the filtered pool only*.
4. **Card** — pick a gift, give the card recipient/signature, get a
   Christmas card message (template-based; optional live Nebius model
   in `hosted_agent.py`), shown as
   text + an Interactive **review** card.

Every card message also carries the full plain-text version, so the
flow works with numbered replies even if a card fails to render.

## Architecture

| File | What it does |
|---|---|
| `hosted_agent.py` | **Recommended for Agentverse:** the whole agent in one self-contained file for the Hosted Agent Build editor (`Agent()` with no local identity/network arguments, ACP, per-sender state, text + Interactive Card metadata, optional Nebius card model) |
| `agent.py` | Local / Connect Agent uAgents entry point; implements Agent Chat Protocol (ACP), acks messages, keeps per-sender session state, sends text + Interactive Card metadata |
| `song_shenme/conversation.py` | Pure-Python multi-turn state machine (intake → 3 questions → picks → card); parses free text, numbers, and card-selection JSON |
| `song_shenme/recommend.py` | The gift tool: hard-filter red flags, scoring, pet guarantee, reshuffle |
| `song_shenme/catalog.py` | 33 sample gifts (incl. 3 pet gifts), reference price ranges, JD/Taobao search links |
| `song_shenme/cards.py` | ASI:One Interactive Card payload builders (form / carousel / review) |
| `song_shenme/card.py` | Christmas card text: templates, plus optional OpenAI integration |
| `simulate.py` | Local scripted conversation, no network needed |
| `tests/test_agent.py` | Unit tests (hard filter, pet guarantee, budget, full conversation) |

The earlier web skeleton (budget/recipient/interests → 3 questions →
3 picks → shareable card) is reused here as the agent's tool; the web
page becomes a showcase/share surface, not a required frontend.

## Run and test locally

Requires Python 3.10+.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 1) Tests (no keys, no network)
python -m unittest discover -s tests -v

# 2) Scripted conversation simulation
python simulate.py
python simulate.py --chat   # type replies yourself

# 3) The real ACP agent
cp .env.example .env        # set AGENT_SEED_PHRASE to your own secret phrase
python agent.py             # mailbox agent on port 8001
```

Verified locally on 2026-12-14: 9 unit tests pass; with
`uagents==0.25.5` installed, `chat_protocol_spec` reports
`AgentChatProtocol 0.3.0`, `agent.py` imports/constructs the agent
successfully, and `hosted_agent.py` compiles, imports, constructs
`Agent()`, and passes a scripted conversation (不要香薰 hard filter
across reshuffles, pet guarantee incl. 仪式+寄到家, full flow to the
Christmas card, template fallback with no Nebius key, and model-name
+ latency line formatting with mocked HTTP — **not** a live Nebius
call). After the 2026-12-14 hosted startup failure (see honest status
above), the fixed `hosted_agent.py` was re-verified: py_compile,
import/construct with `uagents==0.25.5`, scripted conversation
（不要香薰 + 换一批 ×2 + pick + card + 就这张）, pet guarantee,
9 unit tests, a hosted-style exec simulation (fresh namespace,
`__name__` not `__main__` and not pre-registered in `sys.modules`;
globals `agent`/`protocol` present), and `handle_message` with a
deliberately broken `ctx.storage` (in-memory fallback). Hosted
re-paste and live ASI:One test were still TODO at that point. Since
then the fixed file was re-pasted, started successfully in Agentverse
(Almanac registration in logs) and replied live in ASI:One, which
exposed the @mention budget bug （预算 ¥42 from digits inside the
@agent address). The mention-stripping/budget fix is verified locally:
13 unit tests pass (9 existing + 4 new mention-parsing tests using the
exact live @agent address), py_compile, a hosted-style exec simulation
(fresh unregistered namespace) running the full conversation with an
@mention prefix on every message （预算 ¥300, 1 → 1 → 不要香薰 →
换一批 → pick → card names → 就这张）, pet guarantee, and
`handle_message` with broken `ctx.storage`. The mention fix was then
deployed to the live Hosted Agent via the Agentverse hosting API and
live relay-tested end to end on 2026-12-14 (see honest status above).

### Optional live-model card text (Nebius Power-Up)

In `hosted_agent.py`, add Agentverse secrets `NEBIUS_API_KEY` and
`NEBIUS_MODEL` (exact model ID from the Token Factory catalog;
`NEBIUS_BASE_URL` optional, defaults to
`https://api.tokenfactory.nebius.com/v1`). The card text is then
generated by that live Nebius model via its OpenAI-compatible chat
completions API (stdlib HTTP, no extra package), and the reply shows
the model name and latency, as the Nebius Power-Up requires. Keys are
read from the environment only, never hardcoded; without them, or on
any failure, the card falls back to templates. **TODO: claim the
Nebius credits / get a key, add the secrets, and verify a card reply
shows the model line — until then Nebius is not wired or tested.**
(The local package version in `song_shenme/card.py` still has the
older optional OpenAI integration point.)

## Register on Agentverse & become discoverable in ASI:One (owner steps)

These steps need the project owner's accounts — they cannot be done
from this repo. Official guides:
[ASI:One-compatible uAgent](https://innovationlab.fetch.ai/resources/docs/examples/chat-protocol/asi-compatible-uagents) ·
[Launch an ASI:One-compatible uAgent](https://innovationlab.fetch.ai/resources/docs/agentverse/agentverse-sdk-uagents) ·
[Enable the Chat Protocol](https://docs.agentverse.ai/documentation/getting-started/enable-chat-protocol) ·
[Interactive Cards](https://innovationlab.fetch.ai/resources/docs/interactive-cards/asi-interactive-cards) ·
[Hackpack](https://innovationlab.fetch.ai/events/hackathons/merry-shipmas-2026-a-christmas-hackathon-by-nerdconf-x-fetch-ai/hackpack)

**Recommended route — Hosted Agent (do this one):**

1. ✅ Done 2026-12-14: Merry Shipmas onboarding, ASI:One account
   activation, Fetch.ai main challenge + Nebius Power-Up chosen,
   project created.
2. ✅ Done 2026-12-14: Agentverse account signed in, **Hosted Agent**
   created (Song Shenme Christmas Gifts, @song-shenme-christma,
   Active / ASI Available / Hosted; generated code started and
   registered to the Almanac).
3. ✅ Done 2026-12-14: fixed `hosted_agent.py` first re-pasted whole
   into the **Build** editor (logs: “Successfully started agent”,
   Almanac registration), then the @mention/budget fix was deployed
   through the Agentverse hosting API — no further manual paste
   needed. Future code updates should deploy the whole current
   `hosted_agent.py` the same way and confirm a successful start in
   the logs. Hosted hosting provides the identity, registers it in
   the Almanac and keeps it online for judging.
4. [TODO] Fill in the agent profile README + discovery keywords
   (suggested: `christmas gift`, `gift recommendation`,
   `shopping agent`, `圣诞礼物`, `送什么`, `gift ideas`,
   `holiday shopping`): what it does, example prompts
   (“送女朋友，预算 300，喜欢咖啡和阅读，不要香薰”), inputs/outputs.
5. ✅ Live flow verified 2026-12-14: @mention in ASI:One got a live
   reply (which exposed the ¥42 bug); after the fix was deployed,
   two full live relay conversations with an @agent-address prefix
   on every message passed — 预算 ¥300, 不要香薰 hard-filtered across
   换一批, gift pick, Christmas card, 就这张, Interactive Card
   metadata present, plus a 宠物 case where all three picks were pet
   gifts. Still TODO: eyeball card rendering in the ASI:One UI /
   [Card Playground](https://asi1.ai/developer/card-playground)
   before recording the demo.
6. [TODO] Add Nebius secrets (`NEBIUS_API_KEY`, `NEBIUS_MODEL`,
   optional `NEBIUS_BASE_URL`), re-run, and verify a card reply shows
   the model name + latency line.
7. [TODO] Publish this folder (including `hosted_agent.py`, so the
   Nebius integration is in the public repo) as a **public GitHub
   repo**, save the repo URL on the Merry Shipmas project, then record
   the demo video inside ASI:One.

**Alternative route — Connect Agent (local `agent.py`, only if the
hosted route fails):** this needs a machine or public HTTPS endpoint
kept online through judging, which is why hosted is preferred.

1. Create/sign in to **Agentverse** and **ASI:One** accounts; create an
   Agentverse API key if the flow asks for one.
2. Set `AGENT_SEED_PHRASE` in `.env` (invent a private phrase, keep it
   secret, reuse the same seed for registration), run `python agent.py`,
   and copy the `agent1q…` address + Agent inspector URL from the log.
3. Open the inspector URL, click **Connect → Mailbox** so the local
   agent can receive ASI:One messages (`mailbox=True` is already set).
   Keep the agent running and reachable during evaluation and judging —
   decide hosting: keep a machine online, or deploy the agent to a
   public HTTPS endpoint. [TODO: hosting decision]
4. In Agentverse: **Agents → Launch an Agent → Connect Agent →
   Chat Protocol**, enter agent name + endpoint, add discovery keywords
   (suggested: `christmas gift`, `gift recommendation`, `shopping agent`,
   `圣诞礼物`, `送什么`, `gift ideas`, `holiday shopping`), run the
   generated registration script if Agentverse shows one (some
   `uagents` agents skip it), then **Evaluate Registration** and
   **View My Agent**.
5. Edit the Agentverse profile README and test with **Chat with
   Agent** as in hosted steps 4–5 above, then publish the public
   GitHub repo and record the demo video as in hosted step 7 (check
   `.env` is not committed).

## Demo script (~90 seconds, inside ASI:One)

1. (0–10s) “给女朋友买圣诞礼物，预算 300，完全没头绪 — 这就是
   「送什么」解决的问题。”
2. (10–40s) In ASI:One, message the agent: 送女朋友，预算 300，
   喜欢咖啡和阅读 → answer style 仪式， delivery 寄到家，
   red flag 不要香薰.
3. (40–60s) Show the 3 picks; reshuffle twice and point out
   aromatherapy never appears (hard filter).
4. (60–80s) Pick one gift, generate the Christmas card.
5. (80–90s) Close with a real-user quote/number. [TODO: fill after
   real-user testing]

## Mandatory-requirements checklist

| Requirement (Fetch.ai hackpack) | Status |
|---|---|
| Agent registered on Agentverse | ✅ Hosted Agent live (@song-shenme-christma), current `hosted_agent.py` deployed via hosting API 2026-12-14, started successfully, registered to the Almanac |
| Agent Chat Protocol (ACP) implemented | ✅ `hosted_agent.py` (recommended) and `agent.py`, verified import with uagents 0.25.5 / ACP 0.3.0 |
| Discoverable & directly usable in ASI:One | ✅ @mention reply verified in ASI:One and full live flow relay-tested 2026-12-14; ⏳ profile/discovery polish + direct link still TODO |
| Solves a real problem | ✅ Christmas gift choice, with buyable picks |
| Meaningful tool execution | ✅ Catalog filter/score/pet-guarantee tool + card generation |
| Primary workflow entirely in ASI:One, no custom frontend | ✅ Implemented in chat (+ Interactive Cards) and live full-flow verified 2026-12-14 (intake → 3 questions → picks → reshuffle → card) |
| Public GitHub repo with run/test instructions | ⏳ TODO — publish this folder incl. `hosted_agent.py`; save repo URL on the project before submit |
| In-ASI:One demo video + problem/value explanation | ⏳ TODO — script above |
| Nebius Power-Up: live model, name + latency shown, integration in public repo | ⏳ TODO — integration point ready in `hosted_agent.py` (mocked-HTTP formatting verified only); claim credits, add `NEBIUS_API_KEY`/`NEBIUS_MODEL` secrets, verify live model line |

## Sources

- Hackpack: https://innovationlab.fetch.ai/events/hackathons/merry-shipmas-2026-a-christmas-hackathon-by-nerdconf-x-fetch-ai/hackpack
- ASI:One-compatible uAgent: https://innovationlab.fetch.ai/resources/docs/examples/chat-protocol/asi-compatible-uagents
- Launch/register in Agentverse: https://innovationlab.fetch.ai/resources/docs/agentverse/agentverse-sdk-uagents
- Interactive Cards: https://innovationlab.fetch.ai/resources/docs/interactive-cards/asi-interactive-cards
- Card Playground: https://asi1.ai/developer/card-playground
- Enable the Chat Protocol (hosted agents): https://docs.agentverse.ai/documentation/getting-started/enable-chat-protocol
- Nebius Token Factory API: https://docs.tokenfactory.nebius.com/switch
