# 원인 분석 — 요청 3 받으면 안 되는 픽업 예약

코드는 고치지 않았다. 근거는 `파일:줄`이다. 「문제 3 담당」의 보고를 메인 대화가 옮겨 적었다.

## 1. 요청을 따라간 길

| 순서 | 위치 | 하는 일 |
|---|---|---|
| 주소 | `bakery/urls.py:5`, `reservations/urls.py:8` | `/reservations/new/` → `views.reservation_new` |
| 뷰: 입력 해석 | `reservations/views.py:30-44` | 매장 · 상품 · 수량 · 날짜 · 시각을 읽고 `pickup_at`(서울 시각)과 매장 픽업 설정을 만든다 |
| 뷰: 규칙 판단 | `views.py:46-70` | 수량 → 날짜 범위 → 휴무 → 영업시간 → 2시간 → 한도 |
| 뷰: 저장 | `views.py:77-83` | 예약 1건과 매장 알림 1건 |
| 템플릿 | `templates/reservations/new.html` · `done.html` → `_status.html` | 안내 문구 또는 확인 번호, 아래에 「예약 현황」 |
| 현황 표 | `reservations/status.py:15-40` | 서울 날짜 · 매장 · 상품별 합계와 한도 |
| 모델 · 설정 | `reservations/models.py:8-36`, `bakery/settings.py:71-76`, `reservations/seeding.py:11-23` | 휴무 요일(0=월), 하루 한도, 규칙 숫자 |

## 2. 원인 — 서로 다른 두 개

### 2-1. 휴무 요일: 요일 번호 체계가 다르다 (`views.py:51`)

`int(pickup_date.strftime("%w")) == setting.closed_weekday`

`%w`는 0=일 … 6=토이고, 설정은 0=월 … 6=일이다(`models.py:9,14`, `seeding.py:11`). 본점 설정은 0이다(`seeding.py:13`).

| 픽업 | `%w` | 설정 | 코드의 결과 | 본 것 |
|---|---|---|---|---|
| 12-07(월) | 1 | 0 | 같지 않아 통과 → 예약 완료 | 월요일 예약이 받아짐 |
| 12-06(일) | 0 | 0 | 같아서 거절, 문구의 요일은 `WEEKDAYS[0]`="월"(`views.py:15,52`) | 「선택한 날(월요일)은 본점 휴무일입니다.」 |

모든 매장에서 설정한 휴무일의 전날이 거절된다(코드로 계산). 강남점(일 휴무)은 토요일, 판교점(화 휴무)은 월요일, 일산점(수 휴무)은 화요일이 거절된다.

### 2-2. 하루 한도: 같은 시각의 예약만 더한다 (`views.py:65-67`)

`Reservation.objects.filter(store=store, product=product, pickup_at=pickup_at)`

`pickup_at`은 날짜와 시각이 모두 들어 있는 값이다. RP6은 그날 하루의 합계를 요구한다.

| 예약 | 코드의 `already` | 판단(`views.py:69`) | 결과 |
|---|---|---|---|
| 11:00에 10개 | 0 | 0+10 ≤ 12 | 접수 |
| 같은 날 12:00에 10개 | 0 (11:00은 안 셈) | 0+10 ≤ 12 | 접수 → 그날 20개 |
| 11:00에 10개 뒤 12:00에 3개(재현) | 0 | 0+3 ≤ 12 | 접수(규칙: 「남은 수량 2개」 거절) |

현황 표는 서울 날짜로 더하므로(`status.py:25-26,36`) 20 > 12로 「한도 초과」를 보인다(`status.py:39`).

세 결과(월요일 접수 · 일요일 거절 · 20개 접수)가 모두 이 코드로 나온다. `CONTRACT-3.md` 「재현」의 5경우(다름 3, 같음 2)와도 맞는다.

### 2-3. 한 원인인가

아니다. 줄도 조건도 다르다. 요일 줄만 고쳐도 합계는 여전히 같은 시각만 세고, 합계만 고쳐도 요일은 여전히 하루 어긋난다. 공통점은 둘 다 `reservation_new` 안의 규칙 판단이라는 것뿐이다.

## 3. 고칠 방법 두 가지

- **A(추천):** `views.py` 두 곳만 고친다. 요일은 `pickup_date.weekday()`, 합계 조건은 `pickup_at__date=pickup_date`.
- **B:** 휴무 판단은 `PickupSetting`의 메서드(`models.py`)로, 날짜별 합계는 현황 표와 함께 쓰는 함수(`status.py`)로 옮긴다.

| 비교 | A | B |
|---|---|---|
| 바꾸는 파일 | 1개 (`views.py`) | 3개 (`views.py` · `models.py` · `status.py`) |
| 결과(계산값, 측정 아님) | 재현 5경우 모두 규칙대로 | 같음 |
| 약점 | 날짜별 합계 방식이 뷰와 현황 표에 따로 남는다 | 범위가 넓고 화면 표시 코드까지 건드린다. `status.py:3`의 「판단은 views」 구분과도 어긋난다 |

추천은 A다. 파일이 가장 적고 RP1 · RP6과 제약 1~3을 지킨다.

`__date` 조회는 `USE_TZ=True`일 때 현재 시간대(`settings.py:59`, Asia/Seoul)로 바꾼 날짜로 비교한다(Django 동작에 대한 지식이며 실행해 확인하지 않았다).

### 고칠 때 주의할 것

- `isoweekday()`는 1=월이라 다시 어긋난다. `weekday()`를 쓴다.
- UTC 날짜로 자르면 안 된다. 서울 08:00 예약은 UTC로 전날이다(`status.py:19`).
- 날짜 조건만 바꾸고 `store` · `product` 조건은 남긴다.
- 판단 순서(if/elif), 안내 문구, `views.py:52`의 `WEEKDAYS[setting.closed_weekday]`는 그대로 둔다.
- `harness/problems/p3_pickup.py:89-126`의 뮤테이션이 찾는 줄(수량 · 날짜 범위 · 영업시간 · 2시간 · `if already + quantity > daily_limit:` · `Notification.objects.create(`)은 모양을 바꾸지 않는다.

## 4. 범위

### 쓰는 곳 검색

`*.py` · `*.html`에서 `reservation|closed_weekday|daily_limit|StoreProduct|PickupStore|status_rows|pickup`을 검색했다(`.venv` · `harness` · `migrations` · `tests` 제외).

| 대상 | 정의 | 쓰는 곳 | 결론 |
|---|---|---|---|
| `reservation_new` | `views.py:18` | `reservations/urls.py:8` | 바꾸는 곳. 다른 화면은 이 함수를 부르지 않는다 |
| `closed_weekday` | `models.py:14` | `views.py:51-52`, `models.py:18`(→ `new.html:10`, `status.py:31`), `seeding.py:34,43` | 판단은 `views.py`만. 설정과 표시는 0=월로 일관 |
| 예약 합계 | `views.py:65-67` | `status.py:21-39`(표시용 별도 계산) | 현황 표는 이미 날짜별이라 안 바꾼다 |
| `daily_status` | `status.py:15` | `views.py:26,38,74,84` | 안 바꾼다. 저장 데이터가 달라지면 표 내용만 달라진다 |
| 주소 `reservations:new` | `urls.py:8` | `nav_extra.html:2`, `done.html:10` | 링크일 뿐이라 영향 없다 |

- **수정 파일:** `reservations/views.py`
- **건드리지 않을 파일:** `reservations/status.py` · `models.py` · `urls.py` · `seeding.py` · `migrations/`, `templates/`, `bakery/`, `catalog/`, `harness/`의 `.py`
- **함께 영향받는 화면:** `/reservations/new/`의 열기 · 거절 · 예약 완료 화면과 「예약 현황」 표
- 이미 저장된 한도 초과 · 휴무일 예약은 코드를 고쳐도 남는다(데이터 정리는 이번 범위가 아니다).

## 5. 영향을 받는 기능 (테스트로 지킬 것)

| 화면 | 기능 | 검증 기준 번호 |
|---|---|---|
| 픽업 예약 | 규칙을 지킨 예약 접수 · 예약 1건과 알림 1건 저장 | OK |
| 픽업 예약 | 영업시간 · 마감 30분 전 | RP2 |
| 픽업 예약 | 지금부터 2시간 뒤 | RP3 |
| 픽업 예약 | 오늘부터 7일 이내 | RP4 |
| 픽업 예약 | 한 번에 1~10개 | RP5 |
| 픽업 예약 | 하루 한도 초과 거절 · 남은 수량 안내 | RP6 |
| 픽업 예약 | 여러 규칙을 어기면 우선순위가 가장 높은 안내 하나 | PRIO |
| 픽업 예약 | 휴무일 거절, 다른 요일 접수(지금 버그) | C1 |
| 픽업 예약 | 시각이 달라도 그날 합계(지금 버그) | C2 |
| 픽업 예약 | 화면 열기와 기본값(내일 11:00, 1개) | 새 기능 |
| 픽업 예약 | 입력 오류 안내(400, 저장 없음) | 새 기능 |
| 픽업 예약 | 「예약 현황」 표 | 새 기능 |
