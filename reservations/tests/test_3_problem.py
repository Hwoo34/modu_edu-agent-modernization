"""문제 3 픽업 예약 — 재현 테스트. 고치기 전에는 실패가 정상이고, 고친 뒤 통과해야 한다.

맞다고 볼 결과는 업무 규칙(docs/rules-3.md RP1 · RP6 · 제약 1~3, 결정 테이블 E2 · E3 · E8 · E9)으로 정한 결과다.
지금 화면 결과(월요일 예약 완료 · 한도를 넘긴 예약 완료)를 정답으로 옮겨 적지 않았다.
공통 조건: 본점 08:00~20:00 · 월요일 휴무, 상품 호두 깜빠뉴, 지금 = 2026-12-01(화) 14:00 서울 시각(frozen_now로 고정).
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
DONE = "예약 완료"
DONE_TEXT = re.compile(r"^예약 완료: 확인 번호 P\d{5}$")


class PickupProblemTests(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)  # 월요일(0) 휴무
        self.walnut = make_product("호두 깜빠뉴", make_category("빵", "bread"), slug=SLUG)

    def try_row(self, store, expected, quantity, date, time, prior=()):
        """데이터셋 한 줄: 먼저 있는 예약(prior)을 화면으로 넣고 이번 예약을 보낸 뒤 결과 문구와 저장 수를 본다. 끝나면 되돌린다."""
        with transaction.atomic():
            for p_quantity, p_date, p_time in prior:
                self.assertTrue(reserve(self.client, store, SLUG, p_quantity, p_date, p_time)["ok"], "먼저 있는 예약이 들어가지 않았다")
            before = saved_counts()
            result = reserve(self.client, store, SLUG, quantity, date, time)
            after = saved_counts()
            added = {key: after[key] - before[key] for key in after}
            if expected == DONE:
                self.assertRegex(result["message"], DONE_TEXT)
                self.assertEqual(added, {"reservations": 1, "notifications": 1}, "예약에 성공하면 예약 1건 · 알림 1건을 저장한다")
            else:
                self.assertEqual(result["message"], expected)
                self.assertEqual(added, {"reservations": 0, "notifications": 0}, "거절하면 아무것도 저장하지 않는다")
            transaction.set_rollback(True)

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_closed_weekday_rejected_and_open_weekday_accepted(self):
        # Given: 본점 월요일 휴무, 강남점 일요일(6) 휴무 — 요일은 픽업 날짜의 서울 시각 기준(0 = 월요일 … 6 = 일요일)
        gangnam = make_pickup_store("강남점", opens=8, closes=20, closed_weekday=6)
        rows = [
            ("본점 월요일", self.store, "2026-12-07", "11:00", "선택한 날(월요일)은 본점 휴무일입니다."),  # E2
            ("본점 일요일", self.store, "2026-12-06", "11:00", DONE),  # E3
            ("본점 월요일 07:00", self.store, "2026-12-07", "07:00", "선택한 날(월요일)은 본점 휴무일입니다."),  # 휴무가 영업시간보다 먼저(제약 1)
            ("강남점 일요일", gangnam, "2026-12-06", "11:00", "선택한 날(일요일)은 강남점 휴무일입니다."),
            ("강남점 토요일", gangnam, "2026-12-05", "11:00", DONE),
        ]
        with frozen_now(NOW):
            for case, store, date, time, expected in rows:
                with self.subTest(case=case):
                    self.try_row(store, expected, 2, date, time)  # When: 2개 예약하기 → Then: 문구 · 저장 수

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_daily_limit_counts_whole_day_across_times(self):
        # Given: 본점 호두 깜빠뉴 하루 한도 12. 「그날」 = 픽업 날짜(서울)가 같은 예약의 수량 합계
        DailyCapacity.objects.create(store=self.store, product=self.walnut, daily_limit=12)
        rows = [
            ("같은 날 11:00에 10개 · 12:00에 3개", [(10, "2026-12-02", "11:00")], 3, "2026-12-02", "12:00",
             "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."),  # E8: 10 + 3 > 12, 남은 12 − 10 = 2
            ("같은 날 11:00에 10개 · 12:00에 2개", [(10, "2026-12-02", "11:00")], 2, "2026-12-02", "12:00", DONE),  # E9: 10 + 2 = 12
            ("다른 날 12-03에 10개 · 12-02에 10개", [(10, "2026-12-03", "11:00")], 10, "2026-12-02", "12:00", DONE),  # 12-02 합계 0 + 10
            ("서울 12-03 08:00(UTC 12-02 23:00)에 10개 · 12-02에 10개", [(10, "2026-12-03", "08:00")], 10, "2026-12-02", "19:00", DONE),
        ]
        with frozen_now(NOW):
            for case, prior, quantity, date, time, expected in rows:
                with self.subTest(case=case):
                    self.try_row(self.store, expected, quantity, date, time, prior=prior)  # When → Then
