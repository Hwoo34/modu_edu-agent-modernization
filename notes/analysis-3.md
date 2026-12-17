# 문제 3 원인 분석 — 받으면 안 되는 픽업 예약이 들어온다

(담당 서브에이전트의 분석 메모를 옮긴 것이다. 추천안 본문은 `harness/CONTRACT-3.md` 「원인 분석 추천안」.)

## 증상
본점(월요일 휴무)인데 월요일 예약은 받아지고, 일요일 예약은 「선택한 날(월요일)은 본점 휴무일입니다.」로 거절된다. 하루 한도 12개인 호두 깜빠뉴가 시각만 바꾸면 20개까지 받아진다. 측정은 2/5만 규칙과 같다(`measure.py 3 --label repro`). 처리 코드는 `reservations/views.py:reservation_new`.

## 결론: 원인은 둘이다
두 결함 모두 `reservation_new` 안에 있지만 줄도 원리도 다르다.

### 원인 A — 휴무 요일
`views.py:51`: `int(pickup_date.strftime("%w")) == setting.closed_weekday`. `%w`는 0=일 … 6=토인데 휴무 요일 값은 0=월 … 6=일이다(`models.py:9` · `:14`). 안내 문구는 고른 날짜가 아니라 휴무 요일 값으로 요일 이름을 만든다(`:52`).

### 원인 B — 하루 한도
`views.py:66`: `Reservation.objects.filter(store, product, pickup_at=pickup_at)`. 같은 날짜 **그리고 같은 시각**의 예약만 더해, 다른 시각 예약이 빠진다.

## 세 결과 추적 (본점 closed_weekday=0, 지금 12-01(화) 14:00)
1. 12-07(월) 11:00, 2개: `:51` `%w`=1 ≠ 0 → 휴무로 안 봄 → 나머지 규칙 통과, 합계 0 → 저장.
2. 12-06(일) 11:00, 2개: `%w`=0 == 0 → 휴무로 봄 → `WEEKDAYS[0]`=「월」 → 「월요일 휴무」 거절.
3. 12-02(수) 11:00에 10개가 있고 12:00에 10개: 조건이 `pickup_at=12:00`이라 already=0 → 0+10 ≤ 12 → 받음(하루 20개, 13:00에도 계속 받아진다).

## 가설
- H1 `%w`/`weekday()` 체계 불일치 — 채택. H5 합계를 같은 시각만 셈 — 채택.
- H2 휴무 데이터 오류(seed 본점 0 = 월, 모델 정의 일치) · H3 시간대 날짜 밀림(`:42` 서울 make_aware) · H4 한도 행 조회 실패(한도를 딱 채우는 경우 정상) — 기각.

## 대안 비교
- 휴무: (추천) `pickup_date.weekday()`. `(%w+6)%7` 변환은 읽기 어렵고, 모델 · 데이터를 0=일로 바꾸면 규칙 · seed(금지 파일)와 어긋나 기각.
- 한도: (추천) 서울 날짜 하루 범위(`make_aware(combine(date, time.min))` 이상 ~ +1일 미만)로 거른다. `pickup_at__date`도 시간대가 Asia/Seoul이라 결과는 같다. `status.daily_status()` 재사용은 표시용이라 기각.

## 한 원인인가 두 원인인가
두 원인이다. 줄이 다르고(`:51` / `:66`) 원리가 다르며(요일 번호 체계 / 합계 묶는 단위) 하나를 고쳐도 다른 하나가 남는다. 측정에서도 갈린다 — 휴무 경우는 기존 예약이 없어 한도 결함이 끼어들 수 없고, 한도 경우는 수요일이라 요일 결함이 끼어들 수 없는데 각각 틀린다.

## 파일
- 수정: `reservations/views.py`
- 건드리지 않을 것: `reservations/models.py`(0=월 정의가 규칙과 맞다) · `status.py` · `_status.html` · `new.html` · `done.html` · `bakery/settings.py`(제약 3) · seeding · `tests/flow.py` · harness · docs · `catalog/`
- 공유 자원: 모델 `Reservation` · `DailyCapacity` · `PickupSetting` / `status.daily_status`(뷰 `:26` · `:38` · `:74` · `:84`) / `_status.html` · `base.html` / 설정 `RESERVATION_*` · `TIME_ZONE`. `reservation_new`는 `reservations/urls.py:8` 한 곳에서만 부른다.

## 위험
`harness/problems/p3_pickup.py`의 뮤테이션이 `views.py`의 줄 글자(`if already + quantity > daily_limit:`, `pickup_time > last_pickup` 등)를 그대로 찾는다. 고칠 때 이 줄의 글자를 바꾸지 않아야 뮤테이션이 「적용할 수 없음」이 되지 않는다.
