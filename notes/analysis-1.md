# 원인 분석 — 요청 1 상품 목록이 느리다

코드는 고치지 않았다. 근거는 `파일:줄`이다.

## 1. 요청을 따라간 길

| 순서 | 위치 | 하는 일 |
|---|---|---|
| 주소 | `catalog/urls.py:9` | `/products/` → `views.product_list` |
| 뷰 | `catalog/views.py:27-40` | 판매 중 상품을 종류 순서 · 이름순으로 조회. 연관 데이터(종류 · 재료 · 재고 · 리뷰)는 미리 읽지 않는다 |
| 템플릿 | `templates/catalog/product_list.html:17-28` | 상품마다 한 줄. 줄 안에서 연관 데이터를 하나씩 읽는다 |
| 모델 | `catalog/models.py:51-72` | `ingredient_names` · `stock_total` · `rating_summary`가 부를 때마다 쿼리를 낸다 |

## 2. 원인 — 상품 한 줄마다 쿼리 5개 (N+1 쿼리)

| 줄마다 읽는 것 | 부르는 곳 | 쿼리를 내는 곳 | 줄당 쿼리 |
|---|---|---|---|
| 종류 이름 | `product_list.html:20` | `views.py:29` (`select_related` 없음) | 1 |
| 주요 재료 | `product_list.html:23` | `models.py:54` | 1 |
| 재고 | `product_list.html:24` (`with`로 한 번) | `models.py:62` | 1 |
| 평균 별점 | `product_list.html:27` — **두 번** 부른다(`class` 조건 · 본문) | `models.py:68` | 2 |
| 합 | | | **5** |

줄 수와 무관한 쿼리: 상품 목록 1(`views.py:29`, `products|length`와 `for`가 같은 결과를 쓴다) + 종류 필터 1(`views.py:9-13`) + 종류를 고른 경우 종류 조회 1(`views.py:33`).

### 계산과 측정 대조

| 화면 | 계산 | 잰 값(`CONTRACT-1.md` 재현) |
|---|---|---|
| 케이크 | 5 × 20 + 3 = 103 | 103 |
| 식빵·하드빵 | 5 × 120 + 3 = 603 | 603 |
| 전체 | 5 × 600 + 2 = 3,002 | 3,002 |

디버그 바 `?sql=1`(케이크)의 패턴별 횟수도 같다: 리뷰 합계 40 · 종류 20 · 재료 20 · 재고 20 · 그 밖 1씩 3개.

## 3. 고칠 방법 두 가지

### 방법 A — 미리 읽어 오기 (추천)

- 뷰: `select_related("category")`, `prefetch_related`로 재료 · 영업 매장 재고 · 숨기지 않은 리뷰를 한꺼번에 읽는다.
- 모델: 세 속성이 미리 읽어 둔 것이 있으면 그것으로 계산하고, 없으면 지금처럼 조회한다. 속성 이름과 결과 글자는 그대로라 템플릿은 안 바뀐다.
- 쿼리 수(코드로 계산, 측정 아님): 전체 5개(상품+종류 · 재료 · 재고 · 리뷰 · 종류 필터), 종류를 고르면 6개.

### 방법 B — DB에서 집계해 오기

- 뷰: 재고 합계, 리뷰 별점 합 · 수를 `Subquery`로 상품 조회에 붙이고, 재료만 `prefetch_related`로 읽는다.
- 붙인 값은 속성 이름(`stock_total` 등)과 겹칠 수 없어, 템플릿이 새 이름을 읽거나 모델 속성에 갈래를 더해야 한다.
- 쿼리 수(계산): 전체 3개, 종류를 고르면 4개.

| 비교 | A 미리 읽기 | B DB 집계 |
|---|---|---|
| 바꾸는 파일 | 2개 (`views.py` · `models.py`) | 2~3개 (+ `product_list.html`) |
| 쿼리 수(전체) | 5 | 3 |
| 읽어 오는 양 | 리뷰 행 전부(지금 2,093개). 리뷰가 늘면 함께 는다 | 상품당 합계만 |
| 코드 | 계산식(R3 · R5)이 지금 자리에 그대로 | 서브쿼리가 늘고, 리뷰 · 재고를 함께 JOIN하면 합계가 부풀려지는 실수가 나기 쉽다 |

**추천: A.** 파일이 적고, 완료 조건(쿼리 수가 상품 수와 무관, 8개 이하)을 채우며, R3 · R5 계산식을 옮기지 않는다. 약점은 리뷰가 아주 많아지면 메모리 · 시간이 늘 수 있다는 점이다(추측, 재지 않았다).

### 고칠 때 주의할 것

- `filter()` · `order_by()` · `aggregate()`는 미리 읽어 둔 결과를 쓰지 않고 쿼리를 다시 낸다. 뷰만 고치면 쿼리가 줄지 않는다.
- 재료는 `self.ingredients.all()`을 읽어 Python에서 이름순으로 정렬한다(R3).
- 재고 · 리뷰는 `Prefetch(..., to_attr=...)`로 따로 담는다. `product.reviews`에 그대로 담으면 `mutate.py`의 `extra-query-per-row`(줄마다 `reviews.count`)가 쿼리를 내지 않아 잡히지 않는다.
- `store__is_open=True` 조건은 `models.py`에 한 번만 두고 뷰가 가져다 쓴다(R4 규칙을 한 곳에. `mutate.py`의 `closed-store-stock`도 이 자리를 찾는다).
- 별점의 `ROUND_HALF_UP`(R5)과 `if len(names) <= 3:`(R3)은 그대로 둔다.
- 화면 저장(캐시) · 페이지 나누기는 쓰지 않는다(제약 1 · 2).

## 4. 범위

### 수정 파일을 고른 근거 — 쓰는 곳 검색

`*.py` · `*.html`에서 `product_list|ingredient_names|stock_total|rating_summary`를 단어 단위로 검색했다(`harness/`의 검사 설정과 주석은 뺐다).

| 바꿀 코드 | 정의 | 쓰는 곳 | 결론 |
|---|---|---|---|
| `product_list` | `catalog/views.py:27` | `catalog/urls.py:9` | 조회를 만드는 곳이라 여기서 미리 읽는다 |
| `ingredient_names` | `catalog/models.py:52` | `product_list.html:23` | 목록만 |
| `stock_total` | `catalog/models.py:60` | `product_list.html:24` | 목록만 |
| `rating_summary` | `catalog/models.py:66` | `product_list.html:27`, `product_detail.html:21` | 목록 + 상세 |

`catalog:product_list`라는 템플릿 링크(`base.html:54`, `home.html:11,13`, `order_complete.html:20`, `product_detail.html:5`, `product_list.html:7,9`)는 주소를 만들 뿐이라 영향이 없다.

`views.py`만 바꾸면 `models.py:54,62,68`의 `order_by` · `filter` · `aggregate`가 미리 읽은 결과를 쓰지 않아 쿼리가 줄지 않는다(그래서 `models.py`도 바꾼다). 속성 이름과 결과 글자가 그대로라 템플릿은 바꾸지 않는다.

- **수정 파일:** `catalog/views.py`, `catalog/models.py`
- **건드리지 않을 파일:** `templates/catalog/product_list.html` · `product_detail.html`, `catalog/shop_views.py` · `urls.py` · `context_processors.py` · `templatetags/` · `seeding.py` · `migrations/`, `reservations/`, `bakery/`, `harness/`
- **함께 영향받는 화면:** 상품 상세 `/products/<slug>/`의 리뷰 제목 옆 별점(`product_detail.html:21`이 `rating_summary`를 쓴다)

`ingredient_names` · `stock_total`은 목록만 쓴다. 상세의 재료 · 매장 재고는 `shop_views.py:24-25`가 따로 조회한다. 홈은 `category_nav()`를 쓰지만 이 함수는 바꾸지 않는다.

## 5. 영향을 받는 기능 (테스트로 지킬 것)

| 화면 | 기능 | 검증 기준 번호 |
|---|---|---|
| 상품 목록 | 판매 중인 상품만 보인다 | R1 |
| 상품 목록 | 종류 순서 · 상품명 가나다순 | R2 |
| 상품 목록 | 주요 재료 3개 + 「외 N개」 | R3 |
| 상품 목록 | 영업 매장 재고, 0이면 「품절」 | R4 |
| 상품 목록 | 별점(숨김 제외)과 리뷰 수, 「리뷰 없음」 | R5 |
| 상품 목록 | 상품명 → 상세 화면 | R6 |
| 상품 목록 | 재고 · 리뷰 변경이 다음 요청에 보인다 | R7 |
| 상품 목록 | 종류를 고르면 그 종류만 보인다 | 새 기능 |
| 상품 목록 | 제목 옆 상품 수 「N개」 | 새 기능 |
| 상품 목록 | 골드 회원이면 회원가 칸이 보인다(금액 규칙은 요청 2) | 새 기능 |
| 상품 상세 | 리뷰 제목 옆 별점 (리뷰 수) | 새 기능 |
