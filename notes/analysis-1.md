# 문제 1 상품 목록 — 원인 분석 (2단계, 코드는 고치지 않았다)

근거: `docs/request-1.md` · `docs/rules-1.md` · `notes/problems.md` · `harness/CONTRACT-1.md` 「문제 기록」(측정 `harness/results/1/measure-repro.json`) · 직접 열어 본 코드.

## 1. 왜 느린가 — 요청 주소에서 모델까지

| 단계 | 코드 | 하는 일 | 쿼리 |
|---|---|---|---|
| 주소 | `bakery/urls.py:4` → `catalog/urls.py:9` | `/products/` → `views.product_list` | |
| 뷰 | `catalog/views.py:29` | 판매 중 상품을 종류 순서 · 이름순으로 가져온다. `select_related`/`prefetch_related`가 없다 | 1 |
| 뷰 | `catalog/views.py:32-33` | `?category=`가 있을 때만 종류를 하나 가져온다 | 0 또는 1 |
| 뷰 | `catalog/views.py:37`, `:9-13` | 종류 필터 칸(`category_nav`) | 1 |
| 템플릿 | `product_list.html:5`, `:17` | `products|length`가 상품을 한 번에 가져오고, `for`가 그 결과를 다시 쓴다 | (위 1에 포함) |
| 템플릿 | `product_list.html:20` `product.category.name` | 종류를 상품마다 따로 가져온다 | 상품당 1 |
| 모델 | `models.py:54` `ingredient_names` → `self.ingredients.order_by("name")` | 재료를 상품마다 다시 조회한다(`order_by`가 미리 가져온 결과를 못 쓰게 한다) | 상품당 1 |
| 모델 | `models.py:62` `stock_total` → `self.stocks.filter(...).aggregate(...)` | 재고 합을 상품마다 조회한다 | 상품당 1 |
| 모델 | `models.py:68` `rating_summary` → `self.reviews.filter(...).aggregate(...)` | 별점을 상품마다 조회한다. 템플릿이 두 번 부른다(`product_list.html:27`의 `class` 판단과 본문) | 상품당 2 |

그 밖의 공통부분은 쿼리가 없다: `member` 컨텍스트(`context_processors.py`)와 `partials/*.html`은 세션만 읽고, 세션은 서명 쿠키라(`settings.py:31`) DB를 쓰지 않는다. `won` · `member_price` 필터는 계산만 한다.

**원인: 상품 목록의 N+1이다.** 행 하나를 그릴 때마다 상품당 쿼리 5개(종류 1 + 재료 1 + 재고 1 + 별점 2)가 나간다.

### 계산한 쿼리 수 vs 잰 쿼리 수

식: 쿼리 = 5 × 상품 수 + (상품 목록 1 + 종류 필터 1) + (종류를 고르면 1)

| 화면 | 상품 수 | 계산 | 잰 값 |
|---|---|---|---|
| `?category=cake` | 20 | 5×20 + 2 + 1 = 103 | 103 ✔ |
| `?category=bread` | 120 | 5×120 + 2 + 1 = 603 | 603 ✔ |
| 전체 | 600 | 5×600 + 2 = 3,002 | 3,002 ✔ |

세 화면 모두 코드에서 계산한 수가 잰 숫자와 일치한다. 시간(13.7 → 77.2 → 363.8ms)도 상품 수에 따라 같이 늘어난다(상품당 약 0.6ms).

## 2. 어떻게 고칠까 — 두 방법

미리 가져오기(`prefetch_related`)만 붙여서는 안 된다. 모델 속성이 `order_by` · `filter`로 다시 조회하므로 미리 가져온 결과를 쓰지 않고, 속성은 setter가 없어 뷰에서 값을 덮어쓸 수 없다. 그래서 두 방법이 갈린다.

| | 방법 A: 뷰 한 곳에서 처리 | 방법 B: 뷰 + 모델 |
|---|---|---|
| 바꾸는 파일 | `catalog/views.py` 1개 | `catalog/views.py` · `catalog/models.py` 2개 |
| 내용 | `select_related("category")` + 재료 · (영업 매장) 재고 · (숨김 아닌) 리뷰를 `prefetch_related`로 한꺼번에 가져온 뒤, 뷰가 화면에 쓸 값(`ingredient_names` · `stock_total` · `rating_summary` 등 템플릿이 읽는 이름)을 행마다 계산해 템플릿에 넘긴다. 템플릿은 그대로 | 뷰는 같게 미리 가져오고, 모델 속성 세 개를 「미리 가져온 값이 있으면 그것으로, 없으면 지금처럼 조회」하도록 고친다 |
| 목록 쿼리 수 | 5개(상품 · 재료 · 재고 · 리뷰 · 종류 필터), 종류를 고르면 6개 | 같음 |
| 상품 상세 영향 | 없음(모델을 안 건드림) | `rating_summary`를 상세도 써서(`product_detail.html:21`) 영향 |
| 단점 | 재료 · 재고 · 별점 규칙(R3 · R4 · R5)이 뷰에도 한 벌 더 생겨 모델과 어긋날 수 있다 | 파일이 하나 더 늘고 상세 화면까지 영향 |

**추천: 방법 A.** 요청한 기준(화면 값 그대로, 바꾸는 파일이 적은 쪽)에서 파일이 1개이고 모델 · 상세 화면에 영향이 없다. 단점(규칙이 뷰에 한 벌 더 있음)은 그 값을 만드는 부분을 한 함수에 모아 두고, 테스트가 규칙으로 계산한 값을 확인해 막는다. 이 단점이 더 크다고 보면 방법 B가 대안이다(사람이 정한다).

고칠 때 지킬 점(방법 A):
- 별점 반올림은 「5 이상 올림」(`ROUND_HALF_UP`)이다. 파이썬 `round()`를 쓰면 4.25 → 4.2로 규칙과 다르다(`docs/rules-1.md` 용어).
- 재료는 이름 가나다순, 휴업 매장 재고는 뺀다, 숨김 리뷰는 뺀다(R3 · R4 · R5).
- 제약 1 · 2: 페이지를 나누지 않는다, 결과를 저장해 두지 않는다. 미리 가져오기는 요청마다 새로 조회하므로 R7을 지킨다.
- 템플릿이 읽는 값(`slug` · `name` · `category.name` · `price` · 위 세 값)을 모두 넘긴다. 회원가 칸(`product_list.html:22`)이 `price`를 읽는다.

## 3. 어디까지 영향이 가나

고칠 코드: `catalog/views.py`의 `product_list`(`:27-40`). 이 함수를 쓰는 곳은 `catalog/urls.py:9` 한 줄(`/products/`, `?category=`)이다. `category_nav`(`:9`)는 홈도 쓰므로 바꾸지 않는다.

| 화면 · 기능 | 영향 | 근거 |
|---|---|---|
| 목록 표 각 칸: 상품명 링크 · 종류 · 정가 · 주요 재료 · 재고/품절 · 별점 | 직접 영향(값을 만드는 곳이 바뀐다) | `product_list.html:19-27` |
| 판매 중인 상품만 · 종류 순서 → 상품명 순서 | 영향(조회 조건이 같은 줄에 있다) | `views.py:29` |
| 목록 제목의 「N개」와 「판매 중인 상품이 없습니다」 | 영향(넘기는 값이 목록 모양으로 바뀐다) | `product_list.html:5`, `:29-31` |
| 골드 회원가 칸 | 영향 가능(`price`를 읽는다. 요청 2와 별개라 값은 바꾸지 않는다) | `product_list.html:22` |
| 재고 · 리뷰를 바꾸면 다음 요청에 바로 보임 | 영향(조회 방식이 바뀐다) | R7 · 제약 2 |
| 종류 필터 버튼과 건수 | 영향 없음(`category_nav` 그대로)이지만 같은 화면이라 함께 확인 | `views.py:37` |
| 상품 상세 · 홈 · 장바구니 · 주문 · 픽업 예약 | 영향 없음(방법 A는 모델 · 다른 뷰를 안 건드림) | `shop_views.py` · `home` · `reservations/views.py`가 `product_list`를 쓰지 않음 |

`notes/keep-1.md`에 없는 기능: 목록 제목의 「N개」 · 골드 회원가 칸 · 종류 필터의 건수. 이 기능도 테스트로 지켜야 한다.

## 수정 파일을 고른 근거 — 코드를 쓰는 곳 검색

바꿀 후보 코드마다 사용처를 검색해(`grep`, 범위 `catalog` · `templates` · `reservations` · `bakery`, 테스트 · 마이그레이션 제외) 나온 곳이다.

| 검색한 코드 | 나온 곳 | 뜻 |
|---|---|---|
| `Product.objects` (상품 조회를 만드는 곳) | `catalog/views.py:18`(개수만 셈) · `:29`(목록) · `shop_views.py:62` · `:82`(장바구니 `in_bulk`) · `reservations/views.py:21` · `:32`(픽업 예약) | 목록에 보일 상품을 만드는 곳은 `catalog/views.py:29` 한 줄이다. 미리 가져오기를 붙일 자리가 여기다 |
| `product_list` (뷰 · URL 이름) | 정의 `catalog/views.py:27` · 연결 `catalog/urls.py:9` · 링크만 `base.html:54` · `home.html:11` · `:13` · `order_complete.html:20` · `product_detail.html:5` | 뷰를 부르는 곳은 주소 한 줄이다. 나머지는 주소 이름으로 링크를 걸 뿐이라 뷰를 바꿔도 그 화면은 영향이 없다 |
| `product_list.html` (템플릿) | 그리는 곳 `catalog/views.py:40` 한 곳 | 이 템플릿은 목록 뷰만 쓴다. 뷰가 같은 이름의 값을 넘기면 템플릿은 그대로 둘 수 있다 |
| `ingredient_names` · `stock_total` | 정의 `models.py:52` · `:60` · 읽는 곳 `product_list.html:23` · `:24` | 목록만 읽는다 |
| `rating_summary` | 정의 `models.py:66` · 읽는 곳 `product_list.html:27` · **`product_detail.html:21`** | 상품 상세도 읽는다 → 모델 속성을 고치면 상세 화면까지 영향이 간다(방법 B가 영향이 더 큰 이유) |
| `category_nav` | 정의 `views.py:9` · 부르는 곳 `views.py:22`(홈) · `:37`(목록) | 홈과 같이 쓰므로 바꾸지 않는다 |
| 목록 템플릿이 읽는 상품 값 | `product.slug` · `name` · `category.name` · `price` · `ingredient_names` · `stock_total` · `rating_summary` | 뷰가 이 이름의 값을 모두 넘기면 템플릿을 고칠 필요가 없다 |

그래서 수정 파일은 `catalog/views.py` 하나다. 모델 속성(`models.py`)은 `order_by` · `filter` · `aggregate`로 직접 조회하고 값을 덮어쓸 수 없어서, 템플릿 · 모델 쪽에서는 미리 가져온 결과를 쓰게 하려면 모델을 고쳐야 한다(방법 B). 방법 A는 값을 뷰에서 만들어 모델 · 템플릿 · 상세 화면을 그대로 둔다.

## 참고(방법 B를 고르면)
영향이 더해진다: `catalog/models.py`의 세 속성. `rating_summary`는 `product_detail.html:21`(상품 상세 「리뷰」 옆 별점)도 쓰고, `ingredient_names` · `stock_total`은 목록 한 곳만 쓴다(검색: `catalog/`, `templates/`, `reservations/`).

## 추측 · 확인하지 못한 것
- 상품당 약 0.6ms는 측정 중앙값에서 내가 계산한 값이다.
- 수정 뒤 쿼리 수 5~6개는 코드에서 센 값이며 아직 재지 않았다(4단계 `check.py 1 --label after`로 잰다).
