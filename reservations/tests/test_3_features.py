"""문제 3 픽업 예약 — 지킬 기능(회귀) 테스트. 고치기 전후 모두 통과해야 한다.

맞다고 볼 결과는 업무 규칙(docs/rules-3.md RP1~RP6 · 제약 사항)으로 정한 결과다. 지금 화면 결과를 베끼지 않았다.
화면의 결과 문구(#result-message)와 저장된 예약 · 알림 수로만 확인한다(쿼리 모양 · 함수 이름은 보지 않는다).
공통 조건: 본점 08:00~20:00 · 월요일 휴무, 상품 호두 깜빠뉴, 지금 = 2026-12-01(화) 14:00 서울 시각(frozen_now로 고정).
픽업 날짜는 화~토요일로 잡는다 — 월요일 · 일요일은 이번에 고칠 휴무 요일 판단(재현 테스트 C1)이 걸려 있다.
데이터셋 한 줄 = subTest 한 행이고, 행마다 저장한 것을 되돌려 행끼리 섞이지 않게 한다.
"""

import re

from django.db import transaction
from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity
from reservations.tests.flow import frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"  # 화요일
SLUG = "walnut-campagne"
DONE = "예약 완료"  # 접수 문구는 「예약 완료: 확인 번호 P00001」 꼴이다(제약 2)
DONE_TEXT = re.compile(r"^예약 완료: 확인 번호 P\d{5}$")
# 업무 규칙의 안내 문구(제약 3: 문구와 숫자는 그대로) — 숫자는 규칙으로 계산했다
MSG_QUANTITY = "한 번에 1~10개까지 예약할 수 있습니다."  # RP5: 1~10개
MSG_DAYS = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."  # RP4: 7일
MSG_TIME = "픽업 시각은 08:00~19:30 사이여야 합니다."  # RP2: 20:00 − 30분 = 19:30
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."  # RP3: 2시간


def msg_over(left):
    return f"선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {left}개)."  # RP6


class PickupFeatureTests(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)  # 08:00~20:00, 월요일 휴무
        self.bread = make_category("빵", "bread")
        self.walnut = make_product("호두 깜빠뉴", self.bread, slug=SLUG)

    def try_row(self, expected, quantity, date, time, prior=(), slug=SLUG):
        """데이터셋 한 줄: 먼저 있는 예약(prior)을 화면으로 넣고 이번 예약을 보낸 뒤 결과 문구와 저장 수를 본다. 끝나면 되돌린다."""
        with transaction.atomic():
            for p_quantity, p_date, p_time in prior:
                self.assertTrue(reserve(self.client, self.store, slug, p_quantity, p_date, p_time)["ok"], "먼저 있는 예약이 들어가지 않았다")
            before = saved_counts()
            result = reserve(self.client, self.store, slug, quantity, date, time)
            after = saved_counts()
            added = {key: after[key] - before[key] for key in after}
            if expected == DONE:
                self.assertRegex(result["message"], DONE_TEXT)
                self.assertEqual(added, {"reservations": 1, "notifications": 1}, "예약에 성공하면 예약 1건 · 알림 1건을 저장한다")
            else:
                self.assertEqual(result["message"], expected)
                self.assertEqual(added, {"reservations": 0, "notifications": 0}, "거절하면 아무것도 저장하지 않는다")
            transaction.set_rollback(True)

    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_valid_reservation_is_saved_with_notification(self):
        with frozen_now(NOW):  # Given: 지금 = 12-01(화) 14:00, 예약 없음
            result = reserve(self.client, self.store, SLUG, 2, "2026-12-02", "11:00")  # When: 수요일 11:00, 2개 (E1)
        self.assertRegex(result["message"], DONE_TEXT)  # Then: 「예약 완료: 확인 번호 P#####」
        self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})  # Then: 예약 1건 · 알림 1건

    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_pickup_time_within_hours_until_30_minutes_before_close(self):
        # Given: 12-02(수) 2개 — 마지막 픽업 = 20:00 − 30분 = 19:30, 여는 시각 08:00
        rows = [("19:30", DONE), ("19:31", MSG_TIME), ("08:00", DONE), ("07:59", MSG_TIME)]
        with frozen_now(NOW):
            for time, expected in rows:
                with self.subTest(time=time):
                    self.try_row(expected, 2, "2026-12-02", time)  # When: 예약하기 → Then: 문구 · 저장 수

    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_pickup_from_two_hours_after_now(self):
        # Given: 지금 14:00 → 가장 이른 픽업 = 16:00 (오늘 12-01(화), 2개)
        rows = [("16:00", DONE), ("15:59", MSG_LEAD)]
        with frozen_now(NOW):
            for time, expected in rows:
                with self.subTest(time=time):
                    self.try_row(expected, 2, "2026-12-01", time)  # When → Then

    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_pickup_date_within_seven_days_from_today(self):
        # Given: 받는 날 = 12-01(오늘) ~ 12-08(7일째). 11-30은 월요일이지만 날짜 범위를 휴무보다 먼저 본다(제약 1)
        rows = [
            ("2026-12-01", "17:00", DONE),  # 오늘
            ("2026-11-30", "11:00", MSG_DAYS),  # 어제
            ("2026-12-08", "11:00", DONE),  # 7일째(화)
            ("2026-12-09", "11:00", MSG_DAYS),  # 8일째(수)
        ]
        with frozen_now(NOW):
            for date, time, expected in rows:
                with self.subTest(date=date):
                    self.try_row(expected, 2, date, time)  # When → Then

    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity_one_to_ten(self):
        rows = [(1, DONE), (0, MSG_QUANTITY), (10, DONE), (11, MSG_QUANTITY)]  # Given: 12-02(수) 11:00
        with frozen_now(NOW):
            for quantity, expected in rows:
                with self.subTest(quantity=quantity):
                    self.try_row(expected, quantity, "2026-12-02", "11:00")  # When → Then

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_same_time_over_daily_limit_shows_remaining(self):
        # Given: 호두 깜빠뉴 한도 12, 우유 식빵은 한도 없음 → 기본 20. 먼저 있는 예약도 같은 12-02 11:00
        DailyCapacity.objects.create(store=self.store, product=self.walnut, daily_limit=12)
        make_product("우유 식빵", self.bread, slug="milk-bread")
        rows = [
            (SLUG, [(10, "2026-12-02", "11:00")], 3, msg_over(2)),  # 10 + 3 > 12, 남은 12 − 10 = 2
            (SLUG, [(10, "2026-12-02", "11:00")], 2, DONE),  # 10 + 2 = 12, 딱 채움
            ("milk-bread", [(10, "2026-12-02", "11:00"), (5, "2026-12-02", "11:00")], 6, msg_over(5)),  # 15 + 6 > 20, 남은 5
            ("milk-bread", [(10, "2026-12-02", "11:00"), (5, "2026-12-02", "11:00")], 5, DONE),  # 15 + 5 = 20, 딱 채움
        ]
        with frozen_now(NOW):
            for slug, prior, quantity, expected in rows:
                with self.subTest(product=slug, quantity=quantity):
                    self.try_row(expected, quantity, "2026-12-02", "11:00", prior=prior, slug=slug)  # When → Then

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_only_highest_priority_message_is_shown(self):
        # Given: 순서 = 수량(RP5) → 날짜 범위(RP4) → 휴무(RP1) → 영업시간(RP2) → 2시간(RP3) → 한도(RP6). 버터 크루아상 한도 2
        croissant = make_product("버터 크루아상", self.bread, slug="butter-croissant")
        DailyCapacity.objects.create(store=self.store, product=croissant, daily_limit=2)
        rows = [
            ("수량+날짜", SLUG, 11, "2026-12-09", "11:00", MSG_QUANTITY),
            ("날짜+휴무", SLUG, 2, "2026-12-14", "11:00", MSG_DAYS),  # 12-14는 월요일이고 8일째 뒤
            ("날짜+영업시간", SLUG, 2, "2026-12-09", "19:45", MSG_DAYS),
            ("영업시간+2시간", SLUG, 2, "2026-12-01", "07:00", MSG_TIME),
            ("2시간+한도", "butter-croissant", 3, "2026-12-01", "15:00", MSG_LEAD),  # 3 > 한도 2
        ]
        with frozen_now(NOW):
            for case, slug, quantity, date, time, expected in rows:
                with self.subTest(case=case):
                    self.try_row(expected, quantity, date, time, slug=slug)  # When → Then: 안내 하나 · 저장 0
