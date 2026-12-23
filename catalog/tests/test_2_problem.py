"""문제 2 회원가 — 재현 테스트 (harness/CONTRACT-2.md 「재현 테스트」). 고치기 전에는 실패가 정상이다.

G1 · G2는 검증 도구(harness/problems/p2_member_price.py)의 잣대를 그대로 쓴다.
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import describe_follow, follow_report, source_report


class MemberPriceProblemTest(TestCase):
    def setUp(self):
        bread = make_category("식빵", "bread")
        make_product("호두 깜빠뉴", bread, price=4350, slug="walnut-campagne")

    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_price_matches_detail(self):
        # Given: 골드, 호두 깜빠뉴 4,350원 (setUp)
        # When: 2개를 담아 주문까지 간다
        seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")
        # Then: 장바구니 단가 = 상세 회원가, 장바구니 합계 = 주문 금액
        self.assertEqual(
            (seen["detail"], seen["cart_unit"], seen["cart_total"], seen["order_total"]),
            ("3,910원", "3,910원", "7,820원", "7,820원"),
        )

    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    @override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15})
    def test_g1_all_screens_follow_setting(self):
        # Given: 테스트 안에서만 할인율 15%
        # When: 다섯 화면을 차례로 연다
        report = follow_report(screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold"))
        # Then: 다섯 곳 모두 3,690원 · 「골드 회원 15% 할인」
        self.assertTrue(all(ok for ok, _ in report.values()), describe_follow(report))

    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_rate_is_read_in_one_place(self):
        # Given: 지금 앱 코드
        # When: 설정 참조와 하드코딩을 센다
        found = source_report()
        # Then: 설정 참조 1곳, 하드코딩 0곳
        counts = (len(found["setting_reads"]), len(found["literals"]))
        self.assertEqual(counts, (1, 0), f"설정 참조 {counts[0]}곳 · 하드코딩 {counts[1]}곳")
