"""문제 1 상품 목록 — 지킬 기능(회귀) 테스트.

맞다고 볼 값은 업무 규칙(docs/rules-1.md · rules-2.md)으로 계산한 값이다. 지금 화면 값을 베끼지 않았다.
화면에 보이는 글자와 저장된 데이터 수로만 확인한다(쿼리 모양 · 함수 이름은 보지 않는다).
"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_products, make_store
from catalog.tests.pages import by_name, names, read_rows

LIST = "/products/"
FILTER_LINK = re.compile(r'<a href="/products/\?category=([\w-]+)"[^>]*>([^<]*)</a>')
DETAIL_RATING = re.compile(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", re.S)
ROW_COUNT = re.compile(r'id="row-count"[^>]*>(.*?)</span>', re.S)


def rows(client, url=LIST):
    return read_rows(client.get(url).content)


class ListFeatureTests(TestCase):
    # 판매 중인 상품만 목록에 보인다
    def test_r1_only_active_products_are_listed(self):
        cake = make_category("케이크", "cake", 1)
        for i in range(5):
            make_product(f"판매 중 {i}", cake)
        make_product("판매 중지 상품", cake, is_active=False)  # 판매 중 5개 + 중지 1개 → 5줄
        shown = names(rows(self.client))
        self.assertEqual(len(shown), 5, f"판매 중 5개 + 중지 1개 → 화면 {len(shown)}줄(맞는 값 5줄)")
        self.assertNotIn("판매 중지 상품", shown)

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_ordered_by_category_then_name(self):
        bread = make_category("식빵", "bread", 2)  # 일부러 늦은 종류를 먼저 등록한다
        cake = make_category("케이크", "cake", 1)
        make_product("우유 식빵", bread)
        make_product("호두 롤", cake)
        make_product("녹차 롤", cake)
        self.assertEqual(names(rows(self.client)), ["녹차 롤", "호두 롤", "우유 식빵"])

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_ingredients_sorted_limited_to_three(self):
        cake = make_category("케이크", "cake", 1)
        make_product("재료 3개", cake, ingredients=["호두", "버터", "밀가루"])
        make_product("재료 4개", cake, ingredients=["호두", "버터", "밀가루", "설탕"])
        make_product("재료 5개", cake, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])
        shown = by_name(rows(self.client))
        expect = {
            "재료 3개": "밀가루, 버터, 호두",  # 3개면 모두 가나다순으로, 「외 0개」는 붙지 않는다
            "재료 4개": "밀가루, 버터, 설탕 외 1개",
            "재료 5개": "달걀, 밀가루, 버터 외 2개",
        }
        for name, text in expect.items():
            self.assertEqual(shown[name]["ingredients"], text, f"{name}: 화면 「{shown[name]['ingredients']}」, 맞는 값 「{text}」")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_stock_sums_open_stores_only(self):
        cake = make_category("케이크", "cake", 1)
        main, gangnam = make_store("본점"), make_store("강남점")
        suwon = make_store("수원점", is_open=False)
        # 재료 · 리뷰가 함께 있어도 합이 부풀면 안 된다(영업 3 + 4, 휴업 10 → 7)
        make_product("합산", cake, ingredients=["밀가루", "버터"], reviews=[4, 5, 5],
                     stocks=[(main, 3), (gangnam, 4), (suwon, 10)])
        make_product("휴업만", cake, stocks=[(suwon, 5)])  # 영업 0 + 휴업 5 → 품절
        make_product("영업 0", cake, stocks=[(main, 0)])
        make_product("영업 1", cake, stocks=[(main, 1)])
        make_product("재고 행 없음", cake)
        shown = by_name(rows(self.client))
        expect = {"합산": "7개", "휴업만": "품절", "영업 0": "품절", "영업 1": "1개", "재고 행 없음": "품절"}
        for name, text in expect.items():
            self.assertEqual(shown[name]["stock"], text, f"{name}: 화면 「{shown[name]['stock']}」, 맞는 값 「{text}」")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_rating_excludes_hidden_and_rounds_half_up(self):
        cake = make_category("케이크", "cake", 1)
        make_product("평균 4.25", cake, reviews=[4, 4, 5, 4, (1, True)])  # 17 ÷ 4 = 4.25 → 4.3
        make_product("평균 4.24", cake, reviews=[4] * 19 + [5] * 6)  # 106 ÷ 25 = 4.24 → 4.2
        make_product("리뷰 1개", cake, reviews=[5])
        make_product("리뷰 없음", cake)
        make_product("숨김만", cake, reviews=[(1, True), (2, True)])
        shown = by_name(rows(self.client))
        expect = {
            "평균 4.25": "4.3 (4)", "평균 4.24": "4.2 (25)", "리뷰 1개": "5.0 (1)",
            "리뷰 없음": "리뷰 없음", "숨김만": "리뷰 없음",
        }
        for name, text in expect.items():
            self.assertEqual(shown[name]["rating"], text, f"{name}: 화면 「{shown[name]['rating']}」, 맞는 값 「{text}」")

    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_detail(self):
        cake = make_category("케이크", "cake", 1)
        make_product("호두 롤", cake, slug="cake-001")
        row = rows(self.client)[0]
        self.assertEqual(row["href"], "/products/cake-001/")
        detail = self.client.get(row["href"])
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "호두 롤")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_changes_show_on_next_request(self):
        cake = make_category("케이크", "cake", 1)
        main, gangnam = make_store("본점"), make_store("강남점")
        product = make_product("호두 롤", cake, stocks=[(main, 3), (gangnam, 4)], reviews=[4, 4])
        first = rows(self.client)[0]
        self.assertEqual((first["stock"], first["rating"]), ("7개", "4.0 (2)"))
        Stock.objects.filter(store=main, product=product).update(quantity=8)  # 3 → 8
        Review.objects.create(product=product, rating=5)  # 4, 4, 5 → 4.3
        second = rows(self.client)[0]
        self.assertEqual(second["stock"], "12개", f"본점 재고 3 → 8 뒤 화면 「{second['stock']}」(맞는 값 「12개」)")
        self.assertEqual(second["rating"], "4.3 (3)", f"리뷰 추가 뒤 화면 「{second['rating']}」(맞는 값 「4.3 (3)」)")
        Review.objects.filter(product=product, rating=5).update(is_hidden=True)  # 숨기면 다시 4.0 (2)
        self.assertEqual(rows(self.client)[0]["rating"], "4.0 (2)")

    # 상품 상세의 별점도 목록과 같게 보인다
    def test_r8_detail_rating_matches_list(self):
        cake = make_category("케이크", "cake", 1)
        make_product("평균 4.25", cake, slug="a", reviews=[4, 4, 5, 4, (1, True)])
        make_product("리뷰 없음", cake, slug="b")
        for slug, text in {"a": "4.3 (4)", "b": "리뷰 없음"}.items():
            detail = self.client.get(f"/products/{slug}/").content.decode("utf-8")
            self.assertEqual(" ".join(DETAIL_RATING.search(detail).group(1).split()), text, f"상세 {slug}: 맞는 값 「{text}」")
        listed = by_name(rows(self.client))
        self.assertEqual((listed["평균 4.25"]["rating"], listed["리뷰 없음"]["rating"]), ("4.3 (4)", "리뷰 없음"))

    # 상품 목록 제목의 「N개」는 판매 중인 상품 수이고, 상품이 많아도 한 화면에 모두 보인다
    def test_r9_title_count_and_no_paging(self):
        cake, bread = make_category("케이크", "cake", 1), make_category("식빵", "bread", 2)
        for i in range(2):
            make_product(f"케이크 {i}", cake)
        for i in range(3):
            make_product(f"식빵 {i}", bread)
        make_product("판매 중지", cake, is_active=False)
        for url, count in {LIST: 5, LIST + "?category=cake": 2}.items():
            html = self.client.get(url).content.decode("utf-8")
            title = ROW_COUNT.search(html).group(1).strip()
            self.assertEqual(title, f"{count}개", f"{url}: 제목 「{title}」, 맞는 값 「{count}개」")
            self.assertEqual(len(read_rows(html)), count, f"{url}: 화면 {len(read_rows(html))}줄, 맞는 값 {count}줄")

    # 상품이 많아도 한 화면에 모두 보인다(제약 1)
    def test_r9_many_products_on_one_page(self):
        make_products(30)
        html = self.client.get(LIST).content.decode("utf-8")
        self.assertEqual(len(read_rows(html)), 30, f"판매 중 30개 → 화면 {len(read_rows(html))}줄(맞는 값 30줄)")
        self.assertEqual(ROW_COUNT.search(html).group(1).strip(), "30개")

    # 골드 회원이면 목록에 회원가 칸이 보이고, 일반 회원이면 보이지 않는다
    def test_r10_gold_member_price_column(self):
        cake = make_category("케이크", "cake", 1)
        make_product("정가 4350", cake, price=4350)
        make_product("정가 5000", cake, price=5000)
        make_product("정가 2990", cake, price=2990)
        basic = by_name(rows(self.client))
        self.assertTrue(all("member_price" not in r for r in basic.values()), "일반 회원인데 회원가 칸이 보인다")
        self.assertEqual(basic["정가 4350"]["price"], "4,350원")
        self.client.post("/member/tier/", {"tier": "gold", "next": "/"})
        gold = by_name(rows(self.client))
        # 정가 × 90 ÷ 100에서 10원 미만 버림: 3,915 → 3,910 · 4,500 · 2,691 → 2,690
        expect = {"정가 4350": "3,910원", "정가 5000": "4,500원", "정가 2990": "2,690원"}
        for name, text in expect.items():
            self.assertEqual(gold[name].get("member_price"), text, f"{name}: 화면 「{gold[name].get('member_price')}」, 맞는 값 「{text}」")

    # 종류 필터 버튼에 그 종류의 판매 중 상품 수가 보이고, 종류를 고르면 그 종류만 보인다
    def test_r11_category_filter_counts_and_selection(self):
        cake, bread = make_category("케이크", "cake", 1), make_category("식빵", "bread", 2)
        make_product("케이크 A", cake)
        make_product("케이크 B", cake)
        make_product("케이크 중지", cake, is_active=False)
        for i in range(3):
            make_product(f"식빵 {i}", bread)
        html = self.client.get(LIST).content.decode("utf-8")
        buttons = {slug: " ".join(text.split()) for slug, text in FILTER_LINK.findall(html)}
        self.assertEqual(buttons, {"cake": "케이크 (2)", "bread": "식빵 (3)"}, f"필터 버튼 {buttons}")
        self.assertEqual(sorted(names(rows(self.client, LIST + "?category=cake"))), ["케이크 A", "케이크 B"])
