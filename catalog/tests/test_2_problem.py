"""문제 2 회원가 — 재현 테스트: 고치기 전에는 실패가 정상, 고친 뒤 통과.

맞다고 볼 금액은 업무 규칙(docs/rules-2.md)으로 계산한 값이다. 지금 화면의 장바구니 단가(3,920원)를 정답으로 옮기지 않았다.
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import follow_report, source_report


class MemberPriceProblemTests(TestCase):
    def setUp(self):
        bread = make_category("식빵", "bread")  # Given: 호두 깜빠뉴 정가 4,350원
        make_product("호두 깜빠뉴", bread, price=4350, slug="walnut-campagne")

    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_unit_matches_detail_member_price(self):
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 10}):  # Given: 할인율 10%
            seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")  # When: 골드로 2개
        # Then: 규칙 P2 4,350 × 90 ÷ 100 = 3,915 → 3,910원, P3 3,910 × 2 = 7,820원
        self.assertEqual(
            (seen["detail"], seen["cart_unit"]), ("3,910원", "3,910원"),
            f"상세 회원가 {seen['detail']} · 장바구니 단가 {seen['cart_unit']} (둘 다 3,910원이어야 한다)",
        )
        self.assertEqual(
            (seen["cart_total"], seen["order_total"]), ("7,820원", "7,820원"),
            f"장바구니 합계 {seen['cart_total']} · 주문 금액 {seen['order_total']} (둘 다 7,820원이어야 한다)",
        )

    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    def test_g1_all_screens_follow_rate_setting(self):
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):  # Given: 테스트 안에서만 15%
            seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")  # When
        report = follow_report(seen)  # 4,350 × 85 ÷ 100 = 3,697.5 → 3,690원 · 「골드 회원 15% 할인」
        missed = {name: value for name, (ok, value) in report.items() if not ok}
        following = len(report) - len(missed)
        self.assertEqual(missed, {}, f"설정 반영 화면 {following}/{len(report)} — 따르지 않는 화면: {missed}")  # Then: 5/5

    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_rate_read_in_one_place_without_literals(self):
        found = source_report()  # When: 앱 코드(catalog .py · templates .html)를 검색한다
        reads, literals = found["setting_reads"], found["literals"]
        # Then: 설정 참조 1곳 · 하드코딩 0곳
        self.assertEqual((len(reads), len(literals)), (1, 0),
                         f"설정 참조 {len(reads)}곳 {reads} · 하드코딩 {len(literals)}곳 {literals}")
