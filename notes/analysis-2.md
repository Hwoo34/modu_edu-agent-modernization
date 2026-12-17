# 문제 2 원인 분석 — 골드 회원 금액이 화면마다 다르다

(담당 서브에이전트의 분석 메모를 옮긴 것이다. 추천안 본문은 `harness/CONTRACT-2.md` 「원인 분석 추천안」.)

## 증상
골드 회원, 호두 깜빠뉴(정가 4,350원) 2개. 목록 · 상세는 3,910원, 장바구니는 단가 3,920원 · 합계 7,840원, 주문 완료는 7,820원이다. 배너는 「골드 회원 10% 할인」이다. 할인율을 15%로 바꾸면 따라가는 화면은 목록 · 상세 2/5뿐이다.

## 원인
회원가 계산이 네 군데 따로 있다.
- 목록 `catalog/templatetags/member.py:16-18`, 상세 `catalog/shop_views.py:17-19`: 설정을 읽어 `price*(100-rate)//100` 뒤 10원 미만을 **버린다**.
- 장바구니 `catalog/shop_views.py:70`: `price*0.9`를 직접 적고 10원 단위 **반올림**(HALF_UP).
- 주문 `catalog/shop_views.py:92`: `int(price*0.9)//10*10`, 할인율을 직접 적고 버린다.
- 배너 `templates/partials/header_extra.html:11`: 「10%」를 글자로 적었다.

## 두 금액 계산
- 규칙 P2: 4,350 × 90 ÷ 100 = 3,915 → 10원 미만 버림 → **3,910원**(상세).
- 장바구니: 4,350 × 0.9 = 3,915.0 → 10원 단위 반올림(5는 올림) → **3,920원**, 합계 7,840원.
- 주문: int(3,915.0) = 3,915 → //10*10 = 3,910원, × 2 = 7,820원.
- 15%로 덮어써도 장바구니 3,920원 · 주문 3,910원 그대로(설정을 읽지 않는다는 측정과 맞다).

## 가설
1. 장바구니의 반올림 — 채택(끝자리 5 미만 가격은 같고 4,350처럼 5 이상이면 다르다는 예측이 맞다).
2. 할인율 `0.9` · `10%` 직접 적기 — 15% 측정으로 확인, 채택.
3. 주문의 float 곱셈 — 이번 금액엔 영향 없음, 다른 정가의 위험(추측).
4. 세션 등급이 화면마다 다름 — 기각(장바구니에도 골드 할인이 적용).

## 대안 비교
- A(추천): 새 `catalog/pricing.py`에 할인율 읽기와 P2 계산을 한 번만 둔다. 뷰 3곳과 목록 필터가 부르고, 배너는 컨텍스트 프로세서가 할인율을 넘긴다. 설정 참조 1곳 · 하드코딩 0곳. 수정 파일 5개.
- B: `shop_views.py:70` · `:92`만 설정 읽기 + 버림. 설정 참조 4곳(G2 실패), 끝자리 규칙 4곳 중복, 배너 남음.
- C: 계산을 `member.py` 필터에 두고 뷰가 import. 뷰가 템플릿 태그에 기대는 거꾸로 된 구조.
- A′: 배너를 `member.py` simple_tag로 처리. 파일 4개로 줄지만 `context_processors.py` 독스트링과 어긋나 A를 추천.

## 할인율 15% 변경 시 고칠 곳: 4곳
검색한 말: `MEMBER_DISCOUNT_RATES` · `0.9` · `10%` · `% 10` · `// 10` · `discount` · `할인`
- `bakery/settings.py:69`(설정) · `catalog/shop_views.py:70` · `catalog/shop_views.py:92` · `templates/partials/header_extra.html:11`
- `shop_views.py:17` · `member.py:16`은 설정을 읽으므로 고칠 필요 없음.

## 파일
- 수정: `catalog/pricing.py`(새) · `catalog/shop_views.py` · `catalog/templatetags/member.py` · `catalog/context_processors.py` · `templates/partials/header_extra.html`
- 건드리지 않을 것: `bakery/settings.py`(제약 3) · `catalog/views.py` · `templates/catalog/*.html`(제약 4) · `bakery_format.py` · `models.py` · `base.html` · `nav_extra.html` · `reservations/` · seed · diagnostics · 테스트 · harness .py
- 공유 자원: `header_extra.html`(7개 화면) · `context_processors.member`(모든 요청) · `member_price` 필터(문제 1 F-PRICING-008) · `product_detail` 뷰(문제 1 F-CATALOG-008)

## 위험
수정 파일에 공용 파일 둘(`header_extra.html` · `context_processors.py`)이 든다 — 예약 화면 머리글까지 영향. 측정: `harness/results/2/measure-analysis.json`.
