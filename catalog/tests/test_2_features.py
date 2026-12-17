"""문제 2 회원가 — 지킬 기능(회귀) 테스트: 고치기 전후 모두 통과.

맞다고 볼 금액은 업무 규칙(docs/rules-2.md P1~P4)으로 계산한 값이다. 지금 화면 값을 베끼지 않았다.
화면에 보이는 글자로만 확인한다(함수 이름 · 계산 방식은 보지 않는다).
할인율은 규칙 예시와 같은 10%로 테스트 안에서 고정한다(운영 설정값이 바뀌어도 이 테스트의 정답은 그대로다 — 제약 3).
장바구니 단가가 상세 회원가와 다른 것(정가 4,350원 → 3,920원)은 이번에 고칠 문제라 재현 테스트 C1이 맡는다.
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import _rows, _text, screen_prices, set_tier

RATES_10 = {"basic": 0, "gold": 10}


@override_settings(MEMBER_DISCOUNT_RATES=RATES_10)
class MemberPriceFeatureTests(TestCase):
    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_sees_list_price_on_every_screen(self):
        bread = make_category("식빵", "bread")  # Given
        make_product("호두 깜빠뉴", bread, price=4350, slug="walnut")
        make_product("우유 식빵", bread, price=2995, slug="milk")
        rows = [
            # (데이터셋 한 줄, slug, 수량, 등급, {화면: 규칙으로 계산한 글자})
            ("일반 4,350원", "walnut", 1, "basic",
             {"list": "4,350원", "detail": "4,350원", "cart_unit": "4,350원", "order_unit": "4,350원"}),  # P1: 정가 그대로
            ("골드 4,350원", "walnut", 1, "gold",
             {"list": "3,910원", "detail": "3,910원", "order_unit": "3,910원"}),  # 4,350 × 90 ÷ 100 = 3,915 → 3,910
            ("일반 2,995원 3개", "milk", 3, "basic",
             {"list": "2,995원", "detail": "2,995원", "cart_unit": "2,995원", "cart_line": "8,985원",
              "cart_total": "8,985원", "order_unit": "2,995원", "order_total": "8,985원", "banner": ""}),  # 2,995 × 3
        ]
        for case, slug, quantity, tier, expect in rows:
            with self.subTest(case=case):
                seen = screen_prices(self.client, slug, quantity=quantity, tier=tier)  # When
                for screen, text in expect.items():  # Then
                    self.assertEqual(seen[screen], text, f"{case} {screen}: 화면 「{seen[screen]}」, 맞는 값 「{text}」")

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_price_drops_under_ten_won(self):
        bread = make_category("식빵", "bread")  # Given
        # 4,350 × 90 ÷ 100 = 3,915 → 3,910(버릴 끝자리 있음) · 5,000 × 90 ÷ 100 = 4,500(없음)
        for price, shown in [(4350, "3,910원"), (5000, "4,500원")]:
            with self.subTest(price=price):
                make_product(f"빵 {price}", bread, price=price, slug=f"p{price}")  # Given
                seen = screen_prices(self.client, f"p{price}", quantity=1, tier="gold")  # When
                for screen in ("list", "detail", "order_unit"):  # Then (장바구니 단가는 C1)
                    self.assertEqual(seen[screen], shown, f"정가 {price:,}원 {screen}: 화면 「{seen[screen]}」, 맞는 값 「{shown}」")

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_line_total_and_sum(self):
        bread = make_category("식빵", "bread")  # Given
        make_product("회원가 3,910원 빵", bread, price=4345, slug="p4345")  # 4,345 × 90 ÷ 100 = 3,910.5 → 3,910
        make_product("회원가 4,500원 빵", bread, price=5000, slug="p5000")  # 5,000 × 90 ÷ 100 = 4,500

        with self.subTest(case="3,910원 2개"):
            seen = screen_prices(self.client, "p4345", quantity=2, tier="gold")  # When
            for screen in ("cart_line", "cart_total", "order_total"):  # Then: 3,910 × 2 = 7,820
                self.assertEqual(seen[screen], "7,820원", f"{screen}: 화면 「{seen[screen]}」, 맞는 값 「7,820원」")

        with self.subTest(case="3,910원 2개 + 4,500원 1개"):
            set_tier(self.client, "gold")  # Given: 골드로 두 상품을 담는다
            self.client.post("/cart/clear/")
            self.client.post("/cart/add/p4345/", {"quantity": 2})
            self.client.post("/cart/add/p5000/", {"quantity": 1})
            cart = self.client.get("/cart/").content.decode("utf-8")  # When
            order = self.client.post("/order/", follow=True).content.decode("utf-8")
            lines = {row["slug"]: row["line_total"] for row in _rows(order, "data-line")}  # Then
            self.assertEqual(lines, {"p4345": "7,820원", "p5000": "4,500원"})  # 3,910 × 2 · 4,500 × 1
            self.assertEqual(_text(cart, "cart-total"), "12,320원")  # 7,820 + 4,500
            self.assertEqual(_text(order, "order-total"), "12,320원")

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_rate_matches_applied_rate(self):
        bread = make_category("식빵", "bread")  # Given
        make_product("호두 깜빠뉴", bread, price=4350, slug="walnut")
        rate = RATES_10["gold"]
        banner = f"골드 회원 {rate}% 할인"  # P4: 할인율 10% → 「골드 회원 10% 할인」
        with self.subTest(case="할인율 10%인 골드 등급"):
            set_tier(self.client, "gold")
            # 머리글(header_extra.html)을 넣는 화면마다 배너를 읽는다
            for url in ["/", "/products/", "/products/walnut/", "/cart/", "/reservations/new/"]:
                html = self.client.get(url).content.decode("utf-8")  # When
                self.assertEqual(_text(html, "member-banner"), banner, f"{url} 배너")  # Then
