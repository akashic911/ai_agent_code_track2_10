"""문제 3 재현 테스트 — 고치기 전에는 실패가 정상, 고친 뒤 통과(harness/CONTRACT-3.md 「재현 테스트」).

지금 시각은 2026-12-01(화) 14:00 서울 시각으로 고정한다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity
from reservations.tests.flow import frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
NOTHING = {"reservations": 0, "notifications": 0}
SAVED_ONE = {"reservations": 1, "notifications": 1}
DONE = r"^예약 완료: 확인 번호 P\d{5}$"
MSG_CLOSED = "선택한 날({}요일)은 {} 휴무일입니다."


class ClosedWeekdayTest(TestCase):
    def setUp(self):
        self.enterContext(frozen_now(NOW))
        self.main = make_pickup_store("본점", closed_weekday=0)  # 월요일 휴무
        self.ilsan = make_pickup_store("일산점", closed_weekday=2)  # 수요일 휴무
        make_product("호두 깜빠뉴", make_category("빵", "bread"), slug="walnut-campagne")

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_closed_weekday_is_rejected(self):
        for store, date, time, expected in [  # Given: 매장의 휴무 요일 픽업
            (self.main, "2026-12-07", "11:00", MSG_CLOSED.format("월", "본점")),
            (self.main, "2026-12-07", "07:59", MSG_CLOSED.format("월", "본점")),  # 영업시간보다 휴무가 먼저(제약 1)
            (self.ilsan, "2026-12-02", "11:00", MSG_CLOSED.format("수", "일산점")),
        ]:
            with self.subTest(store=store.name, date=date, time=time):
                # When
                result = reserve(self.client, store, "walnut-campagne", 2, date, time)
                # Then
                self.assertEqual(result["message"], expected)
                self.assertEqual(saved_counts(), NOTHING)

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-002
    def test_c1_open_weekday_is_accepted(self):
        for store, date, time in [  # Given: 휴무가 아닌 요일(휴무일 전날)
            (self.main, "2026-12-06", "11:00"),
            (self.ilsan, "2026-12-01", "16:00"),
        ]:
            with self.subTest(store=store.name, date=date):
                before = saved_counts()
                # When
                result = reserve(self.client, store, "walnut-campagne", 2, date, time)
                # Then
                self.assertRegex(result["message"], DONE)
                self.assertEqual(saved_counts()["reservations"] - before["reservations"], SAVED_ONE["reservations"])
                self.assertEqual(saved_counts()["notifications"] - before["notifications"], SAVED_ONE["notifications"])


class DailyLimitTest(TestCase):
    def setUp(self):
        self.enterContext(frozen_now(NOW))
        self.store = make_pickup_store("본점", closed_weekday=0)
        self.bread = make_category("빵", "bread")

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_daily_limit_sums_all_times_of_the_day(self):
        rows = [  # (먼저 있던 시각, 이번 수량, 기대 문구(None=접수), 저장된 예약 수)
            ("11:00", 3, "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개).", 0),
            ("11:00", 2, None, 1),
            ("08:00", 3, "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개).", 0),  # 서울 08:00은 UTC로 전날
        ]
        for number, (prior_time, quantity, expected, added) in enumerate(rows):
            with self.subTest(prior_time=prior_time, quantity=quantity):
                # Given: 한도 12개, 같은 날 다른 시각에 10개
                slug = f"bread-{number}"
                product = make_product(f"빵{number}", self.bread, slug=slug)
                DailyCapacity.objects.create(store=self.store, product=product, daily_limit=12)
                self.assertRegex(reserve(self.client, self.store, slug, 10, "2026-12-02", prior_time)["message"], DONE)
                before = saved_counts()
                # When
                result = reserve(self.client, self.store, slug, quantity, "2026-12-02", "12:00")
                # Then
                if expected is None:
                    self.assertRegex(result["message"], DONE)
                else:
                    self.assertEqual(result["message"], expected)
                self.assertEqual(saved_counts()["reservations"] - before["reservations"], added)
                self.assertEqual(saved_counts()["notifications"] - before["notifications"], added)
