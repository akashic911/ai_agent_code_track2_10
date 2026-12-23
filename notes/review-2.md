**결론:** 필수 수정은 없습니다. 바뀐 3개 파일은 승인한 범위 안에 있고, 문제 2의 회귀·재현 테스트가 모두 통과했습니다.

**검사 실행 방식:** 저는 읽기 전용이라 `check.py 2 --label after`는 실행하지 않았습니다. 이 명령은 `measure-after.json`을 덮어씁니다. 대신 다음으로 확인했습니다.
- `check.py 2`(측정 없음)와 `check.py all`을 실행했습니다.
- `[범위]`와 before/after 비교는 `check.py`가 쓰는 `scope.check`, `results.compare` 함수를 직접 불러 출력했습니다.
- after 측정값은 저장돼 있던 `C:\Users\akash\Downloads\2026_12_AI_AgentCode\lab\module\app\harness\results\2\measure-after.json`을 읽었습니다. 생성 시각(16:54:02)이 마지막 코드 수정(16:53:46)보다 뒤입니다. 이 측정을 제가 새로 한 것은 아닙니다.

아래 파일 경로는 `C:\Users\akash\Downloads\2026_12_AI_AgentCode\lab\module\app` 기준입니다.

| 확인할 것 | 결과 | 근거 |
|---|---|---|
| 수정 파일만 바뀜 | 지킴 | `git status`에 `catalog/templatetags/member.py`, `catalog/shop_views.py`, `templates/partials/header_extra.html`만 있고 새 파일은 없음. `[범위] 통과` |
| 테스트·검증 기준·검증 도구·seed | 베이스라인 그대로 | `git diff baseline-2`에 `harness/`, 테스트, seed, `bakery/` 변경 없음 |
| 「영향 범위」의 기능 | 모두 테스트가 있고 통과 | 테스트 없는 기능 0개. ★ 9개 중 9개 통과, 재현 3개 중 3개 통과 |
| 바뀐 함수를 쓰는 곳 | 문제 없음 | `member_price`는 `shop_views.py:17,63,82`와 `product_list.html:22`에서, `discount_rate`는 `member.py`와 `header_extra.html:11`에서 씀 |
| 제약 1·2 (설정 한 곳, 화면 코드에 숫자·버림 규칙 없음) | 지킴 | 설정 참조는 `member.py:17` 1곳, 하드코딩 0곳. 뷰의 할인·버림 계산은 모두 삭제됨 |
| 제약 3·4 (설정값, 표시 형식·화면 구성) | 지킴 | `bakery/settings.py` 변경 없음. 템플릿은 배너의 할인율 숫자만 바뀜 |
| 테스트 데이터에 맞춘 분기·상수 | 없음 | 새 분기는 `tier == "basic"` 하나이고 P1 규칙에 해당 |
| 완료 조건 1: 모든 화면이 P1~P4대로 같음 | 충족 | P1~P4, C1 통과. 측정의 장바구니 단가 3,910원, 합계·주문 7,820원 |
| 완료 조건 2: 설정 한 곳만 바꾸면 다섯 화면이 따라감 | 충족 | G1, G2 통과. 설정 반영 화면 2에서 5로, 15%로 바꿀 곳 4에서 1로 |

**검사 출력 요약 줄**

```
[영향 범위] 바꿀 코드 8곳 → 영향을 받는 기능 12개 · 그중 테스트가 없는 기능 0개
[회귀 테스트] 9개 중 9개 통과
[재현 테스트] 3개 중 3개 통과
[그 밖의 테스트] test_2_ids.py — 3개 중 3개 통과
[범위] 통과 — baseline-2 뒤 수정 파일 3개 중 3개 바뀜 · 범위 밖 0개 · 테스트와 검증 도구 그대로
[완료 확인] 공통 테스트 통과
  문제 1  회귀 13개 중 13개 · 재현 1개 중 1개
  문제 2  회귀 9개 중 9개 · 재현 3개 중 3개 · 그 밖 3개 중 3개
  문제 3  회귀 10개 중 10개 · 재현 2개 중 0개 · 그 밖 3개 중 3개
```

문제 3의 재현 0개는 아직 고치지 않은 문제라 정상입니다.

**지적**

필수 수정: 없음

| 구분 | 파일:줄 | 내용 | 고칠 방법 |
|---|---|---|---|
| 참고 | `catalog/templatetags/member.py:23-24` | 일반 등급은 설정을 읽지 않고 정가를 돌려줍니다. 그래서 `MEMBER_DISCOUNT_RATES["basic"]`을 0이 아닌 값으로 바꿔도 반영되지 않습니다. P1(일반은 정가)에는 맞습니다. | 지금은 고칠 필요 없음 |
| 참고 | `catalog/shop_views.py:82` | 새 계산은 이후 주문에 적용됩니다. 이미 저장된 주문의 단가와 금액은 그대로입니다. | 코드 수정 대상 아님 |

**저장:** 저는 파일을 만들지 않았습니다. `notes/review-2.md` 저장은 호출한 쪽에서 해야 합니다. 사용자가 요청한 `check.py 2 --label after`를 아직 실행하지 않았다면 그것도 호출한 쪽에서 실행해야 합니다.

---

# 두 번째 리뷰 — `code-review` (범위 `baseline-2...fixed-2`)

「문제 2 담당」의 보고를 메인 대화가 옮겨 적었다.

**결론:** 문제 2는 필수 수정이 없다. Standards와 Spec 두 축 모두 참고 사항만 있다.

커밋은 `01d0256` 하나다. `check.py 2`(측정 없음)는 현재 HEAD에서 실행했다: `[회귀 테스트] 9개 중 9개 통과` · `[재현 테스트] 3개 중 3개 통과` · `test_2_ids.py — 3개 중 3개 통과`. `harness/`와 테스트 폴더는 범위 안에서 바뀌지 않았다. `[범위]`는 `--label` 실행을 하지 않아 확인하지 못했다.

## Standards

**필수 수정:** 없음

| 참고 (판단 사항) | 내용 | 고칠 방법 |
|---|---|---|
| `catalog/shop_views.py:7` | 뷰가 `templatetags.member`에서 계산 함수를 가져와 가격 규칙이 템플릿 계층에 있다 | 승인한 추천안대로라 유지. 계산이 늘면 `catalog/pricing.py`로 옮긴다 |
| `notes/FEATURE_MAP.md:27` | F-PRICING-002의 「코드」 칸에 `discount_rate`가 없다 | 추가한다 |
| `notes/FEATURE_MAP.md:23,26-32` | `member_price`의 「공용」 표시가 행마다 다르다. 홈처럼 실행하지 않는 화면도 있다 | 표시 기준을 하나로 맞춘다 |

## Spec

**필수 수정:** 없음

- P1: `catalog/templatetags/member.py:23-24`가 일반 등급에 정가를 돌려준다.
- P2 · P3: 목록 · 상세 · 장바구니 · 주문이 모두 `member_price` 하나를 쓴다(`shop_views.py:17,63,82`, `product_list.html:22`).
- P4: `templates/partials/header_extra.html:11`이 설정값을 보인다.
- 제약 1 · 2: 설정 참조는 `member.py:17` 한 곳이고 `0.9` · `10%` 하드코딩이 없다.
- 제약 3 · 4: 설정값(`bakery/settings.py:69`)과 화면 구성은 그대로다.
- 요청하지 않은 동작 추가는 없다.
- 참고: `member.py:23` — `MEMBER_DISCOUNT_RATES["basic"]`을 바꿔도 가격에 반영되지 않는다. P1에는 맞아 고치지 않는다.
