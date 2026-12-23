"""문제 3 회귀 테스트 — 픽업 예약에서 고친 뒤에도 그대로여야 하는 기능(harness/CONTRACT-3.md 「지킬 기능」).

지금 시각은 2026-12-01(화) 14:00 서울 시각으로 고정한다. 픽업 날짜는 화~토요일로 잡는다(휴무 요일 판단은 재현 테스트가 본다).
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity
from reservations.tests.flow import frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
SAVED_ONE = {"reservations": 1, "notifications": 1}
NOTHING = {"reservations": 0, "notifications": 0}
MSG_QUANTITY = "한 번에 1~10개까지 예약할 수 있습니다."
MSG_DATE = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
MSG_OVER = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {}개)."
MSG_INPUT = "입력을 확인해 주세요(매장, 상품, 수량, 날짜, 시각)."
DONE = r"^예약 완료: 확인 번호 P\d{5}$"


class PickupCase(TestCase):
    def setUp(self):
        self.enterContext(frozen_now(NOW))
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.bread = make_category("빵", "bread")
        make_product("호두 깜빠뉴", self.bread, slug="walnut-campagne")

    def assert_outcome(self, request, expected):
        """request = (매장, 상품, 수량, 날짜, 시각). expected가 None이면 접수(1건씩 늘어남), 문구면 거절(저장 없음)."""
        before = saved_counts()
        result = reserve(self.client, *request)
        added = {key: count - before[key] for key, count in saved_counts().items()}
        if expected is None:
            self.assertRegex(result["message"], DONE)
            self.assertEqual(added, SAVED_ONE)
        else:
            self.assertEqual(result["message"], expected)
            self.assertEqual(added, NOTHING)


class AcceptTest(PickupCase):
    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_valid_reservation_is_saved_with_notification(self):
        # Given: 수요일 11:00, 2개
        request = (self.store, "walnut-campagne", 2, "2026-12-02", "11:00")
        # When / Then: 「예약 완료: 확인 번호」, 예약 1건 · 알림 1건
        self.assert_outcome(request, None)


class TimeRuleTest(PickupCase):
    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_opening_and_last_pickup_boundaries(self):
        for time, expected in [("19:30", None), ("19:31", MSG_HOURS), ("08:00", None), ("07:59", MSG_HOURS)]:  # Given
            with self.subTest(time=time):
                # When / Then
                self.assert_outcome((self.store, "walnut-campagne", 2, "2026-12-02", time), expected)

    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_two_hour_lead_boundary(self):
        for time, expected in [("16:00", None), ("15:59", MSG_LEAD)]:  # Given: 지금 14:00, 오늘 픽업
            with self.subTest(time=time):
                # When / Then
                self.assert_outcome((self.store, "walnut-campagne", 2, "2026-12-01", time), expected)


class DateAndQuantityTest(PickupCase):
    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_seven_day_boundary(self):
        for date, expected in [("2026-12-08", None), ("2026-12-09", MSG_DATE), ("2026-11-30", MSG_DATE)]:  # Given
            with self.subTest(date=date):
                # When / Then
                self.assert_outcome((self.store, "walnut-campagne", 2, date, "11:00"), expected)

    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity_boundaries(self):
        for quantity, expected in [(1, None), (10, None), (0, MSG_QUANTITY), (11, MSG_QUANTITY)]:  # Given
            with self.subTest(quantity=quantity):
                # When / Then
                self.assert_outcome((self.store, "walnut-campagne", quantity, "2026-12-02", "11:00"), expected)


class CapacityTest(PickupCase):
    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_same_time_over_limit_is_rejected(self):
        rows = [  # (하루 한도, 먼저 있던 수량들, 이번 수량, 기대). 한도 None = 한도 행 없음(20개)
            (12, [10], 2, None),
            (12, [10], 3, MSG_OVER.format(2)),
            (12, [6, 4], 3, MSG_OVER.format(2)),
            (None, [10], 10, None),
            (None, [10, 10], 1, MSG_OVER.format(0)),
        ]
        for number, (limit, prior, quantity, expected) in enumerate(rows):
            with self.subTest(limit=limit, prior=prior, quantity=quantity):
                # Given: 행마다 새 상품, 같은 시각에 먼저 있던 예약
                slug = f"bread-{number}"
                product = make_product(f"빵{number}", self.bread, slug=slug)
                if limit is not None:
                    DailyCapacity.objects.create(store=self.store, product=product, daily_limit=limit)
                for count in prior:
                    self.assert_outcome((self.store, slug, count, "2026-12-02", "11:00"), None)
                # When / Then
                self.assert_outcome((self.store, slug, quantity, "2026-12-02", "11:00"), expected)

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-002
    def test_rp6_other_day_store_product_are_not_counted(self):
        # Given: 한도 12개. 다른 날(서울 08:00은 UTC로 전날) · 다른 매장 · 다른 상품에 10개씩
        other_store = make_pickup_store("강남점", closed_weekday=6)
        other = make_product("우유 식빵", self.bread, slug="milk-bread")
        walnut = make_product("호두 파운드", self.bread, slug="walnut-pound")
        for store, product in [(self.store, walnut), (other_store, walnut), (self.store, other)]:
            DailyCapacity.objects.create(store=store, product=product, daily_limit=12)
        self.assert_outcome((self.store, "walnut-pound", 10, "2026-12-03", "08:00"), None)
        self.assert_outcome((other_store, "walnut-pound", 10, "2026-12-02", "12:00"), None)
        self.assert_outcome((self.store, "milk-bread", 10, "2026-12-02", "12:00"), None)
        # When / Then: 12-02 본점 호두 파운드는 하나도 없으니 10개를 받는다
        self.assert_outcome((self.store, "walnut-pound", 10, "2026-12-02", "12:00"), None)


class PriorityTest(PickupCase):
    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_only_first_message_is_shown(self):
        # Given: 하루 한도 1개(2개부터는 한도도 어긴다)
        product = make_product("호두 파운드", self.bread, slug="walnut-pound")
        DailyCapacity.objects.create(store=self.store, product=product, daily_limit=1)
        for quantity, date, time, expected in [
            (11, "2026-12-09", "07:59", MSG_QUANTITY),  # 수량 + 8일째 + 영업시간 + 한도
            (2, "2026-12-09", "07:59", MSG_DATE),  # 8일째 + 영업시간 + 한도
            (2, "2026-12-01", "07:59", MSG_HOURS),  # 영업시간 + 2시간 + 한도
            (2, "2026-12-01", "15:59", MSG_LEAD),  # 2시간 + 한도
        ]:
            with self.subTest(quantity=quantity, date=date, time=time):
                # When / Then: 안내는 하나, 저장 없음
                self.assert_outcome((self.store, "walnut-pound", quantity, date, time), expected)


class ScreenTest(PickupCase):
    # 기능: 예약 화면을 열면 내일 11:00, 1개가 기본값으로 채워진다 (N1) · F-PICKUP-010 · T-PICKUP-010-FUNC-001
    def test_n1_form_opens_with_defaults(self):
        # Given: 지금 2026-12-01 14:00
        # When
        response = self.client.get("/reservations/new/")
        # Then
        for field in [
            '<input type="date" name="pickup_date" id="pickup_date" value="2026-12-02">',
            '<input type="time" name="pickup_time" id="pickup_time" value="11:00">',
            '<input type="number" name="quantity" id="quantity" value="1" style="width:80px">',
        ]:
            self.assertContains(response, field, html=True)
        self.assertNotContains(response, 'id="result-message"')
        self.assertEqual(saved_counts(), NOTHING)

    # 기능: 입력이 잘못되면 입력 확인을 안내하고 저장하지 않는다 (N2) · F-PICKUP-011 · T-PICKUP-011-FUNC-001
    def test_n2_invalid_input_is_rejected(self):
        for slug, quantity, date, time in [  # Given: 한 칸씩 잘못된 입력
            ("walnut-campagne", "두 개", "2026-12-02", "11:00"),
            ("walnut-campagne", 2, "", "11:00"),
            ("walnut-campagne", 2, "2026-12-02", ""),
            ("no-such-bread", 2, "2026-12-02", "11:00"),
        ]:
            with self.subTest(slug=slug, quantity=quantity, date=date, time=time):
                # When
                result = reserve(self.client, self.store, slug, quantity, date, time)
                # Then
                self.assertEqual((result["status"], result["message"]), (400, MSG_INPUT))
                self.assertEqual(saved_counts(), NOTHING)

    # 기능: 예약 현황 표는 픽업 날짜별로 더한 합계와 하루 한도를 날짜 순서로 보인다 (N3) · F-PICKUP-012 · T-PICKUP-012-FUNC-001
    def test_n3_status_table_sums_by_pickup_date(self):
        # Given: 늦은 날짜를 먼저, 같은 날은 시각을 다르게(08:00 서울은 UTC로 전날)
        for quantity, date, time in [(2, "2026-12-03", "11:00"), (3, "2026-12-02", "12:00"), (4, "2026-12-02", "08:00")]:
            self.assert_outcome((self.store, "walnut-campagne", quantity, date, time), None)
        # When
        response = self.client.get("/reservations/new/")
        # Then
        row = (
            '<tr><td data-col="date">{}</td><td data-col="store">본점 (08:00~20:00, 월요일 휴무)</td>'
            '<td data-col="product">호두 깜빠뉴</td><td class="num" data-col="total">{}개</td>'
            '<td class="num" data-col="limit">20개</td><td data-col="state">정상</td></tr>'
        )
        table = (
            '<table class="list" id="reservation-status">'
            '<tr><th>픽업 날짜</th><th>매장</th><th>상품</th><th class="num">예약 합계</th>'
            '<th class="num">하루 한도</th><th>상태</th></tr>'
            + row.format("12-02(수)", 7) + row.format("12-03(목)", 2) + "</table>"
        )
        self.assertContains(response, table, html=True)
