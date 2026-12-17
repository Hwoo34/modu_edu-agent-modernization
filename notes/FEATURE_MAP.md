# 기능 · 코드 · 테스트 매핑

기능 ID(F-…) · 코드(파일:함수) · 테스트 ID(T-…)를 한 표로 잇는다. 목적은 파일 하나를 고칠 때마다 전체 테스트를 돌리지 않고, 바뀐 파일의 영향 범위 테스트만 먼저 돌리는 것이다.

- 보는 법: 바뀐 파일 → 이 표에서 그 파일이 든 행 → 그 행의 테스트 이름 → `manage.py test <라벨>`(CLAUDE.md 「검사 명령」). 파일이 「공용 코드」 표에 있거나 어느 행에도 없으면 전부 돌린다. 끝에는 늘 `check.py all`을 돌린다.
- 유지 규칙은 CLAUDE.md 「공통 규칙」의 선별 · 유지를 따른다. 이 파일은 담당이 아니라 메인 대화가 적는다.
- 표 형식(`catalog/tests/ids.py`가 읽는다): 기능 행은 `| 기능 ID | 기능 | 코드 | 테스트 | 번호 |`, 테스트 칸은 `T-ID → 테스트 이름`을 ` · `로 잇는다. 테스트가 아직 없으면 칸을 비운다.

## 공용 코드 — 모든 화면이 실행한다(바뀌면 전부 돌린다)

| 파일 | 이유 |
|---|---|
| `templates/base.html` | 모든 화면 템플릿이 확장한다 |
| `templates/partials/nav_extra.html` | 모든 화면의 메뉴 |
| `templates/partials/header_extra.html` | 모든 화면의 머리글(등급 선택 · 배너) |
| `catalog/context_processors.py:member` | 모든 화면에 회원 등급과 할인율(배너)을 넘긴다 |
| `catalog/pricing.py` | 할인율 읽기 · 회원가 계산. `context_processors.member`가 모든 요청에서 `discount_rate`를 부른다 |
| `bakery/settings.py` | 설정 |
| `bakery/urls.py` | 주소 |

## 문제 1 상품 목록

테스트 파일: `catalog/tests/test_1_features.py`(FUNC) · `catalog/tests/test_1_problem.py`(REG). 근거: `harness/CONTRACT-1.md` 「영향 범위」 표. 문제 1 테스트는 베이스라인 뒤라 주석에 ID를 붙이지 않았다 — 이 표가 ID의 유일한 자리다.

| 기능 ID | 기능 | 코드 | 테스트 | 번호 |
|---|---|---|---|---|
| F-CATALOG-001 | 판매 중인 상품만 목록에 보인다 | `catalog/views.py:product_list` · `templates/catalog/product_list.html` | T-CATALOG-001-FUNC-001 → test_r1_only_active_products_are_listed | R1 |
| F-CATALOG-002 | 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 | `catalog/views.py:product_list` · `templates/catalog/product_list.html` | T-CATALOG-002-FUNC-001 → test_r2_ordered_by_category_then_name | R2 |
| F-CATALOG-003 | 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 | `catalog/views.py:product_list` · `catalog/views.py:_list_row` · `templates/catalog/product_list.html` | T-CATALOG-003-FUNC-001 → test_r3_ingredients_sorted_limited_to_three | R3 |
| F-CATALOG-004 | 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 | `catalog/views.py:product_list` · `catalog/views.py:_list_row` · `templates/catalog/product_list.html` | T-CATALOG-004-FUNC-001 → test_r4_stock_sums_open_stores_only | R4 |
| F-CATALOG-005 | 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 | `catalog/views.py:product_list` · `catalog/views.py:_list_row` · `templates/catalog/product_list.html` | T-CATALOG-005-FUNC-001 → test_r5_rating_excludes_hidden_and_rounds_half_up | R5 |
| F-CATALOG-006 | 상품명을 누르면 그 상품의 상세 화면으로 간다 | `catalog/views.py:product_list` · `templates/catalog/product_list.html` · `catalog/shop_views.py:product_detail` | T-CATALOG-006-FUNC-001 → test_r6_name_links_to_detail | R6 |
| F-CATALOG-007 | 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 | `catalog/views.py:product_list` · `catalog/views.py:_list_row` | T-CATALOG-007-FUNC-001 → test_r7_changes_show_on_next_request | R7 |
| F-CATALOG-008 | 상품 상세의 별점도 목록과 같게 보인다 | `catalog/shop_views.py:product_detail` · `catalog/models.py:Product.rating_summary` · `templates/catalog/product_detail.html` · `catalog/views.py:_list_row` | T-CATALOG-008-FUNC-001 → test_r8_detail_rating_matches_list | R8 |
| F-CATALOG-009 | 상품 목록 제목의 「N개」는 판매 중인 상품 수이고, 상품이 많아도 한 화면에 모두 보인다 | `catalog/views.py:product_list` · `templates/catalog/product_list.html` | T-CATALOG-009-FUNC-001 → test_r9_title_count_and_no_paging · T-CATALOG-009-FUNC-002 → test_r9_many_products_on_one_page | R9 |
| F-PRICING-008 | 골드 회원이면 목록에 회원가 칸이 보이고, 일반 회원이면 보이지 않는다 | `templates/catalog/product_list.html` · `catalog/templatetags/member.py:member_price` · `catalog/templatetags/bakery_format.py:won` · 공용 `catalog/context_processors.py:member` | T-PRICING-008-FUNC-001 → test_r10_gold_member_price_column | R10 |
| F-CATALOG-010 | 종류 필터 버튼에 그 종류의 판매 중 상품 수가 보이고, 종류를 고르면 그 종류만 보인다 | `catalog/views.py:category_nav` · `catalog/views.py:product_list` · `templates/catalog/product_list.html` | T-CATALOG-010-FUNC-001 → test_r11_category_filter_counts_and_selection | R11 |
| F-CATALOG-011 | 목록을 여는 쿼리 수가 상품 수와 무관하다 | `catalog/views.py:product_list` · `catalog/views.py:_list_row` | T-CATALOG-011-REG-001 → test_g1_query_count_does_not_grow_with_products | G1 |

## 문제 2 회원가 금액

테스트 파일: `catalog/tests/test_2_*.py`(3단계에서 만든다 — 테스트 칸은 그때 채운다). 근거: `harness/CONTRACT-2.md` 「영향 범위」 표. 번호 001~007은 문제 2의 P1~P4 · C1 · G1 · G2다(문제 1의 골드 회원가 칸은 F-PRICING-008). 문제 2 수정 뒤 회원가 계산과 할인율 읽기는 공용 `catalog/pricing.py` 한 곳이고, 목록 필터 · 세 뷰 · 컨텍스트 프로세서가 이것을 부른다.

| 기능 ID | 기능 | 코드 | 테스트 | 번호 |
|---|---|---|---|---|
| F-PRICING-001 | 일반 등급에는 모든 화면에서 정가가 보인다 | 공용 `catalog/pricing.py:member_price` · `catalog/templatetags/member.py:member_price` · `catalog/shop_views.py:product_detail` · `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` | T-PRICING-001-FUNC-001 → test_p1_basic_sees_list_price_on_every_screen | P1 |
| F-PRICING-002 | 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 | 공용 `catalog/pricing.py:member_price` · `catalog/templatetags/member.py:member_price` · `catalog/shop_views.py:product_detail` · `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` | T-PRICING-002-FUNC-001 → test_p2_gold_price_drops_under_ten_won | P2 |
| F-PRICING-003 | 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 | `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` | T-PRICING-003-FUNC-001 → test_p3_line_total_and_sum | P3 |
| F-PRICING-004 | 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 | 공용 `templates/partials/header_extra.html` · 공용 `catalog/context_processors.py:member` · 공용 `catalog/pricing.py:discount_rate` | T-PRICING-004-FUNC-001 → test_p4_banner_rate_matches_applied_rate | P4 |
| F-PRICING-005 | 장바구니 단가도 상세 화면의 회원가와 같다 | 공용 `catalog/pricing.py:member_price` · `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:product_detail` | T-PRICING-005-REG-001 → test_c1_cart_unit_matches_detail_member_price | C1 |
| F-PRICING-006 | 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 | 공용 `catalog/pricing.py` · `catalog/templatetags/member.py:member_price` · `catalog/shop_views.py` · 공용 `catalog/context_processors.py:member` · 공용 `templates/partials/header_extra.html` | T-PRICING-006-REG-001 → test_g1_all_screens_follow_rate_setting | G1 |
| F-PRICING-007 | 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 | 공용 `catalog/pricing.py` · `catalog/shop_views.py` · `catalog/templatetags/member.py` · 공용 `catalog/context_processors.py:member` · 공용 `templates/partials/header_extra.html` | T-PRICING-007-REG-001 → test_g2_rate_read_in_one_place_without_literals | G2 |

## 문제 3 픽업 예약

테스트 파일: `reservations/tests/test_3_*.py`(3단계에서 만든다). 근거: `harness/CONTRACT-3.md` 「영향 범위」 표. 코드는 모두 `reservations/views.py:reservation_new` 한 함수다(진입은 `reservations/urls.py:8`). 3단계에서 「새 기능」(다른 매장 휴무 요일 · 날짜 경계 · 한도 미설정 기본 20개 · 예약 현황 표)이 더해지면 이 표 끝에 010번부터 붙인다(이미 정한 번호를 밀지 않는다).

| 기능 ID | 기능 | 코드 | 테스트 | 번호 |
|---|---|---|---|---|
| F-PICKUP-001 | 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 | `reservations/views.py:reservation_new` · `templates/reservations/done.html` | T-PICKUP-001-FUNC-001 → test_ok_valid_reservation_is_saved_with_notification | OK |
| F-PICKUP-002 | 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 | `reservations/views.py:reservation_new` | T-PICKUP-002-FUNC-001 → test_rp2_pickup_time_within_hours_until_30_minutes_before_close | RP2 |
| F-PICKUP-003 | 픽업은 지금부터 2시간 뒤부터 받는다 | `reservations/views.py:reservation_new` | T-PICKUP-003-FUNC-001 → test_rp3_pickup_from_two_hours_after_now | RP3 |
| F-PICKUP-004 | 픽업 날짜는 오늘부터 7일 이내만 받는다 | `reservations/views.py:reservation_new` | T-PICKUP-004-FUNC-001 → test_rp4_pickup_date_within_seven_days_from_today | RP4 |
| F-PICKUP-005 | 한 번에 1~10개만 받는다 | `reservations/views.py:reservation_new` | T-PICKUP-005-FUNC-001 → test_rp5_quantity_one_to_ten | RP5 |
| F-PICKUP-006 | 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 | `reservations/views.py:reservation_new` | T-PICKUP-006-FUNC-001 → test_rp6_same_time_over_daily_limit_shows_remaining | RP6 |
| F-PICKUP-007 | 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 | `reservations/views.py:reservation_new` | T-PICKUP-007-FUNC-001 → test_prio_only_highest_priority_message_is_shown | PRIO |
| F-PICKUP-008 | 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 | `reservations/views.py:reservation_new`(휴무 판단 `pickup_date.weekday()`로 수정, :51) · `reservations/models.py:PickupSetting`(정의, 수정 안 함) | T-PICKUP-008-REG-001 → test_c1_closed_weekday_rejected_and_open_weekday_accepted | C1 |
| F-PICKUP-009 | 하루 한도는 시각이 달라도 그날 합계로 센다 | `reservations/views.py:reservation_new`(기존 예약 합계를 서울 날짜 하루 범위로 조회로 수정, :65-74) | T-PICKUP-009-REG-001 → test_c2_daily_limit_counts_whole_day_across_times | C2 |
