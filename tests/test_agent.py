"""Local tests: python -m unittest discover -s tests -v"""
import json
import unittest

from song_shenme import cards
from song_shenme.catalog import CATALOG
from song_shenme.conversation import _parse_budget, _strip_mentions, advance
from song_shenme.recommend import GiftRequest, is_hard_excluded, recommend_gifts


class TestRecommend(unittest.TestCase):
    def test_catalog_33_with_3_pet(self):
        self.assertEqual(len(CATALOG), 33)
        self.assertEqual(sum(1 for g in CATALOG if "pet" in g.tags), 3)

    def test_hard_filter_aromatherapy_across_reshuffles(self):
        req = GiftRequest(budget=300, recipient="朋友", interests=("家居", "咖啡"),
                          style="仪式", delivery="寄到家", red_flag_text="不要香薰")
        for offset in range(0, 30, 3):  # 10 reshuffles
            picks = recommend_gifts(req, offset=offset)
            self.assertEqual(len(picks), 3)
            for p in picks:
                self.assertNotIn("aromatherapy", p.gift.tags, p.gift.name)
                self.assertNotIn("香薰", p.gift.name)

    def test_hard_filter_caffeine_and_food_option(self):
        req = GiftRequest(budget=300, recipient="朋友", interests=("咖啡",),
                          red_flag_text="不要咖啡因")
        for offset in range(0, 15, 3):
            for p in recommend_gifts(req, offset=offset):
                self.assertNotIn("caffeine", p.gift.tags, p.gift.name)
        req2 = GiftRequest(budget=300, recipient="朋友", interests=("美食", "宠物"),
                           red_flag_options=("别送吃的",))
        for p in recommend_gifts(req2):
            self.assertNotIn("food", p.gift.tags, p.gift.name)

    def test_pet_guarantee_including_ceremony_and_home_delivery(self):
        req = GiftRequest(budget=300, recipient="女朋友", interests=("宠物",),
                          style="仪式", delivery="寄到家")
        picks = recommend_gifts(req)
        self.assertTrue(any("pet" in p.gift.tags for p in picks),
                        [p.gift.name for p in picks])

    def test_budget_case_girlfriend_coffee_reading_300(self):
        req = GiftRequest(budget=300, recipient="女朋友", interests=("咖啡", "阅读"),
                          style="仪式", delivery="寄到家")
        picks = recommend_gifts(req)
        self.assertEqual([p.label for p in picks], ["首选", "稳妥", "惊喜"])
        self.assertTrue(all(p.gift.price_low <= 300 for p in picks))
        self.assertTrue(any(set(p.gift.interests) & {"咖啡", "阅读"} for p in picks))
        for p in picks:
            self.assertIn("search.jd.com", p.gift.jd_url)
            self.assertIn("taobao.com", p.gift.taobao_url)

    def test_low_budget_flags_over_budget_honestly(self):
        req = GiftRequest(budget=50, recipient="朋友", interests=("游戏",))
        picks = recommend_gifts(req)
        self.assertTrue(picks)
        self.assertTrue(all(p.over_budget for p in picks))  # cheapest gift is ¥69
        self.assertIn("略超", picks[0].reason)


class TestConversation(unittest.TestCase):
    def test_full_simulated_conversation(self):
        state, reply = advance(None, "送女朋友，预算 300，喜欢咖啡和阅读")
        self.assertIn("问题 1/3", reply.text)
        state, reply = advance(state, "1")
        self.assertIn("问题 2/3", reply.text)
        state, reply = advance(state, "1")
        self.assertIn("问题 3/3", reply.text)
        state, reply = advance(state, "不要香薰")
        self.assertIn("首选", reply.text)
        self.assertNotIn("香薰蜡烛", reply.text)
        self.assertNotIn("香薰机", reply.text)
        self.assertEqual(reply.card_kind, "carousel")
        state, reply = advance(state, "换一批")
        self.assertNotIn("香薰", reply.text.split("京东搜")[0].replace("不要香薰", ""))
        state, reply = advance(state, "1")
        self.assertIn("贺卡写给谁", reply.text)
        state, reply = advance(state, "小明 / Qiamiao")
        self.assertIn("小明", reply.text)
        self.assertIn("Qiamiao", reply.text)
        state, reply = advance(state, "就这张")
        self.assertTrue(reply.end_session)

    def test_pet_conversation(self):
        state, _ = advance(None, "送女朋友，预算 300，喜欢宠物")
        state, _ = advance(state, "1")  # 仪式
        state, _ = advance(state, "1")  # 寄到家
        state, reply = advance(state, "4")  # 没有雷区
        self.assertTrue(any(name in reply.text for name in
                            ("宠物零食礼盒", "宠物互动玩具", "宠物保暖窝")), reply.text)

    def test_card_selection_json_and_payloads(self):
        payload = cards.intake_form()
        meta = cards.card_metadata("form", payload)
        self.assertEqual(meta["card_protocol_version"], "1")
        self.assertEqual(json.loads(meta["card_payload"])["title"], payload["title"])
        state, reply = advance(None, json.dumps(
            {"action": "submit_intake", "recipient": "同事", "budget": "100",
             "interest": "音乐", "note": ""}, ensure_ascii=False))
        self.assertIn("问题 1/3", reply.text)


class TestMentionParsing(unittest.TestCase):
    """ASI:One @mention routing tokens (live bug, 2026-12-14).

    The exact live message parsed budget ¥42 from the "42" inside the
    @agent1q... address instead of 预算 300. ASI:One also pre-fills
    the mention on follow-ups, so every stage must tolerate it.
    """

    ADDRESS = "@agent1q0dajptnqul4g0muucz5zzzu2d7a0ux8gef0wufx42wmudf4r56fwed03jy"
    HANDLE = "@song-shenme-christma"

    def test_live_intake_with_agent_address_prefix_budget_300(self):
        state, reply = advance(
            None, f"{self.ADDRESS} 送女朋友，预算 300，喜欢咖啡和阅读")
        self.assertEqual(state["budget"], 300)
        self.assertIn("预算 ¥300", reply.text)
        self.assertNotIn("¥42", reply.text)
        self.assertIn("问题 1/3", reply.text)

    def test_followups_with_mention_prefix_advance(self):
        state, _ = advance(
            None, f"{self.ADDRESS} 送女朋友，预算 300，喜欢咖啡和阅读")
        state, reply = advance(state, f"{self.ADDRESS} 1")  # 仪式
        self.assertIn("问题 2/3", reply.text)
        state, reply = advance(state, f"{self.HANDLE} 1")  # 寄到家
        self.assertIn("问题 3/3", reply.text)
        state, reply = advance(state, f"{self.ADDRESS} 不要香薰")
        self.assertIn("首选", reply.text)
        self.assertNotIn("香薰蜡烛", reply.text)
        self.assertNotIn("香薰机", reply.text)
        self.assertEqual(state["red_flag_text"], "不要香薰")
        first_picks = list(state["pick_ids"])
        state, reply = advance(state, f"{self.HANDLE} 换一批")
        self.assertIn("首选", reply.text)
        self.assertNotEqual(state["pick_ids"], first_picks)
        self.assertNotIn("香薰蜡烛", reply.text)
        state, reply = advance(state, f"{self.ADDRESS} 1")  # pick
        self.assertIn("贺卡写给谁", reply.text)
        state, reply = advance(state, f"{self.HANDLE} 小明 / Qiamiao")
        self.assertIn("小明", reply.text)
        self.assertIn("Qiamiao", reply.text)
        state, reply = advance(state, f"{self.ADDRESS} 就这张")
        self.assertTrue(reply.end_session)

    def test_budget_variants_and_embedded_digits(self):
        self.assertEqual(_parse_budget(f"{self.HANDLE} 送朋友，¥500，喜欢音乐"), 500)
        self.assertEqual(_parse_budget("送朋友，300元以内，喜欢音乐"), 300)
        self.assertEqual(_parse_budget(f"{self.ADDRESS} 300"), 300)
        # Digits embedded in the agent address are never a budget.
        self.assertEqual(_parse_budget(f"{self.ADDRESS} 送女朋友，喜欢咖啡"), 0)
        state, reply = advance(None, f"{self.ADDRESS} 送女朋友，喜欢咖啡")
        self.assertEqual(state["budget"], 0)
        self.assertIn("预算最高多少", reply.text)

    def test_strip_mentions_preserves_meaningful_content(self):
        self.assertEqual(_strip_mentions(f"{self.HANDLE} 1"), "1")
        self.assertEqual(
            _strip_mentions("联系 foo@example.com，预算 300"),
            "联系 foo@example.com，预算 300")


if __name__ == "__main__":
    unittest.main()
