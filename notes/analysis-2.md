# 문제 2 회원가 — 원인 분석

코드는 고치지 않았다. 「문제 2 담당」의 보고를 메인 대화가 옮겨 적었다.

## 따라간 길

| 화면 | 주소 → 뷰 | 금액 계산 | 템플릿 |
|---|---|---|---|
| 목록 | `catalog/urls.py:9` → `views.product_list` | `catalog/templatetags/member.py:14-18` (설정, 버림) | `templates/catalog/product_list.html:22` |
| 상세 | `catalog/urls.py:10` → `shop_views.product_detail` | `catalog/shop_views.py:17-19` (설정, 버림) | `templates/catalog/product_detail.html:9` |
| 장바구니 | `catalog/urls.py:12` → `shop_views.cart_view` | `catalog/shop_views.py:68-73` (0.9 직접, 반올림) | `templates/catalog/cart.html:13-20` |
| 주문 | `catalog/urls.py:15-16` → `order_create` → `order_complete` | `catalog/shop_views.py:91-97` (0.9 직접, 버림) 뒤 저장 | `templates/catalog/order_complete.html:12-19` |
| 헤더 배너 | `templates/base.html:57`이 모든 화면에 넣음 | 계산 없음, 「10%」 글자 | `templates/partials/header_extra.html:11` |

- 등급은 세션 `member_tier`에서 읽는다(`shop_views.py:16,60,80`, `context_processors.py:7`).
- 설정은 `bakery/settings.py:69` `{"basic": 0, "gold": 10}`.

## 원인과 금액 대조 (골드, 호두 깜빠뉴 4,350원 2개)

| 화면 | 코드대로 계산 | 1단계에 잰 값 | 규칙 |
|---|---|---|---|
| 목록 · 상세 | 4,350 × 90 // 100 = 3,915, 3,915 − 5 = 3,910 | 3,910 | 3,910 |
| 장바구니 | 4,350 × 0.9 = 3,915.0 → `quantize(1E1, ROUND_HALF_UP)` = 3,920, ×2 = 7,840 | 3,920 / 7,840 | 3,910 / 7,820 |
| 주문 완료 | int(3,915.0) // 10 × 10 = 3,910, ×2 = 7,820 | 7,820 | 7,820 |

- 사람이 본 3,910원과 3,920원이 이 계산으로 나온다.
- 장바구니가 어긋나는 것은 할인 뒤 일의 자리가 5 이상인 정가다. 0~4면 반올림과 버림이 같아 드러나지 않는다.
- 15%로 덮어쓰면 목록 · 상세만 3,690원으로 따라간다. 장바구니 3,920, 주문 3,910, 배너 10%는 그대로다(1단계 측정 2/5).

## 15%로 바꿀 때 고칠 곳 (지금 코드): 4곳

1. `bakery/settings.py:69` — 설정값
2. `catalog/shop_views.py:70` — 장바구니의 `0.9` (69행 주석 「10%」도 낡는다)
3. `catalog/shop_views.py:92` — 주문의 `0.9` (같은 줄 주석 포함)
4. `templates/partials/header_extra.html:11` — 배너 「10%」

고친 뒤에는 1번 한 곳이어야 한다. 1번은 운영팀이 바꾼다(제약 3).

## 방법 비교

| | 방법 A (추천) | 방법 B |
|---|---|---|
| 내용 | `templatetags/member.py`를 계산 한 곳으로. `discount_rate` 필터 추가, 뷰가 import, 배너는 필터 사용 | 새 `catalog/pricing.py`를 만들고 필터 · 뷰 · context processor가 사용 |
| 바꾸는 파일 | 3개 | 5개 (`pricing.py`, `shop_views.py`, `member.py`, `context_processors.py`, `header_extra.html`) |
| 결과(계산값, 미측정) | 10%: 3,910 / 7,820. 15%: 3,690, 배너 15%. 설정 참조 1곳, 하드코딩 0곳 | 같음 |
| 약점 | 뷰가 템플릿 태그 모듈에 의존한다. 배너 때문에 `member.py`가 모든 화면이 실행하는 코드가 된다 | 파일이 더 많고 모든 화면이 실행하는 context processor를 바꾼다 |

업무 규칙을 지키면서 파일이 적은 A를 추천한다.

## 저지르기 쉬운 실수

- `product_detail`의 지역 변수 `member_price`(`shop_views.py:19`)와 import한 함수 이름이 겹치면 `UnboundLocalError`가 난다. 지역 변수를 없애고 context에 바로 넣는다.
- 장바구니 · 주문에서 일반 등급에도 버림까지 적용하면 끝자리 있는 정가가 깎인다(P1 위반). 일반 등급은 정가를 그대로 돌려준다.
- 배너에 숫자를 다시 적거나 `.py` docstring에 「10%」를 남기면 하드코딩으로 잡힌다.
- 설정을 두 번째 곳에서 읽으면 G2 실패(뮤테이션 `second-setting-read`).
- 설정값을 모듈 상수로 미리 읽으면 `override_settings`가 안 먹는다(G1). 함수 안에서 읽는다.
- 쓰지 않게 된 `Decimal` · `settings` import를 지운다.
- 뮤테이션 자리: `round-not-floor`, `basic-gets-discount`(`'if tier == "gold":'`), `cart-ignores-quantity`(`"line_total": unit_price * quantity`), `banner-wrong-rate`는 고치기 전 기준이고, `extra-literal`, `second-setting-read`는 고친 뒤 `shop_views.py` 끝에 덧붙인다(`harness/problems/p2_member_price.py:134-179`).

## 범위와 쓰는 곳 검색 근거

| 정의 | 쓰는 곳 |
|---|---|
| `member_price` 필터 `member.py:14` | `product_list.html:2,22` |
| 설정 참조 | `shop_views.py:17`, `member.py:16` |
| 직접 적은 할인 계산 · 문구 | `shop_views.py:70,92`, `header_extra.html:11` |
| `header_extra.html` | `base.html:57` → 홈 · 목록 · 상세 · 장바구니 · 주문 완료 · 픽업 예약 · 예약 완료 |

- **수정 파일:** `catalog/templatetags/member.py` · `catalog/shop_views.py` · `templates/partials/header_extra.html`
- **안 바꾸는 파일:** `bakery/settings.py`(제약 3), `context_processors.py`(배너에 값을 넘길 필요 없음), `views.py`, `models.py`, `urls.py`, `base.html`, `templates/catalog/*.html`(받은 금액을 보여 주기만 함), `reservations/`, 테스트 도구, `harness/*.py`
- 이미 저장된 주문은 저장한 단가를 그대로 보여 준다.

## 영향을 받는 기능

- 목록의 골드 회원가 (P1, P2, G1, G2)
- 상세의 회원가 (P1, P2, C1, G1, G2)
- 장바구니 단가 · 줄 금액 · 합계 (P1, P2, P3, C1, G1, G2)
- 주문 완료 단가 · 줄 금액 · 주문 금액 (P1, P2, P3, C1, G1, G2)
- 모든 화면의 할인 배너 (P4, G1, G2)
- 새 기능: 상세의 재료 · 매장 재고 · 리뷰와 별점, 주문 저장과 장바구니 비우기, 머리글의 등급 선택
