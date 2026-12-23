"""문제 2 회원가 — 회귀 테스트 (harness/CONTRACT-2.md 「지킬 기능」).

데이터는 notes/keep-2.md의 정답 데이터셋이고, 기대값은 업무 규칙(docs/rules-2.md)으로 계산했다.
4,350원 골드의 장바구니 금액은 이번 문제라 여기서 보지 않고 test_2_problem.py의 C1이 본다.
"""

from django.test import TestCase

from catalog.models import Order, OrderLine
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pricing_flow import _rows, _text, screen_prices, set_tier


class PricingTestCase(TestCase):
    def setUp(self):
        self.bread = make_category("식빵", "bread")


class PriceTest(PricingTestCase):
    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_sees_list_price(self):
        # Given: 정답 데이터셋
        make_product("호두 깜빠뉴", self.bread, price=4350, slug="campagne")
        make_product("단팥빵", self.bread, price=2995, slug="bun")
        screens = ("list", "detail", "cart_unit", "order_unit")
        rows = [
            ("campagne", "basic", 2, {**dict.fromkeys(screens, "4,350원"), "banner": ""}),
            ("campagne", "gold", 2, dict.fromkeys(("list", "detail"), "3,910원")),
            ("bun", "basic", 3, {**dict.fromkeys(screens, "2,995원"), "cart_line": "8,985원",
                                 "cart_total": "8,985원", "order_total": "8,985원", "banner": ""}),
        ]
        for slug, tier, quantity, expected in rows:
            with self.subTest(slug=slug, tier=tier):
                # When: 화면을 차례로 연다
                seen = screen_prices(self.client, slug, quantity=quantity, tier=tier)
                # Then: 화면에 보이는 금액
                self.assertEqual({key: seen[key] for key in expected}, expected)

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_price_floors_to_10won(self):
        for price, expected in [(4350, "3,910원"), (5000, "4,500원")]:
            with self.subTest(price=price):
                # Given: 정답 데이터셋 한 줄
                make_product(f"빵{price}", self.bread, price=price, slug=f"bread-{price}")
                # When: 골드로 화면을 차례로 연다
                seen = screen_prices(self.client, f"bread-{price}", tier="gold")
                # Then: 화면에 보이는 회원가
                self.assertEqual([seen["list"], seen["detail"], seen["order_unit"]], [expected] * 3)


class LineTotalTest(PricingTestCase):
    def setUp(self):
        super().setUp()
        make_product("호두 깜빠뉴", self.bread, price=4350, slug="campagne")
        make_product("우유 식빵", self.bread, price=5000, slug="milk")
        make_product("모닝빵", self.bread, price=4000, slug="roll")

    def fill_cart(self, tier, items):
        set_tier(self.client, tier)
        self.client.post("/cart/clear/")
        for slug, quantity in items:
            self.client.post(f"/cart/add/{slug}/", {"quantity": quantity})

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_order_line_and_total(self):
        # Given: 골드 주문의 정답 데이터셋
        rows = [
            ([("campagne", 2)], ["7,820원"], "7,820원"),
            ([("campagne", 2), ("milk", 1)], ["7,820원", "4,500원"], "12,320원"),
        ]
        for items, lines, total in rows:
            with self.subTest(total=total):
                self.fill_cart("gold", items)
                # When: 주문한다
                page = self.client.post("/order/", follow=True).content.decode("utf-8")
                # Then: 주문 완료의 줄 금액과 주문 금액
                self.assertEqual([row["line_total"] for row in _rows(page, "data-line")], lines)
                self.assertEqual(_text(page, "order-total"), total)

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-002
    def test_p3_cart_line_and_total(self):
        # Given: 지금도 규칙대로인 장바구니(골드는 끝자리가 없는 정가, 일반은 정가)
        rows = [
            ("gold", [("milk", 2), ("roll", 1)], ["9,000원", "3,600원"], "12,600원"),
            ("basic", [("campagne", 2), ("milk", 1)], ["8,700원", "5,000원"], "13,700원"),
        ]
        for tier, items, lines, total in rows:
            with self.subTest(tier=tier):
                self.fill_cart(tier, items)
                # When: 장바구니를 연다
                page = self.client.get("/cart/").content.decode("utf-8")
                # Then: 줄 금액과 합계
                self.assertEqual([row["line_total"] for row in _rows(page, "data-line")], lines)
                self.assertEqual(_text(page, "cart-total"), total)


class BannerTest(PricingTestCase):
    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_shows_applied_rate(self):
        # Given: 할인율 10%인 골드 등급
        make_product("호두 깜빠뉴", self.bread, price=4350, slug="campagne")
        set_tier(self.client, "gold")
        self.client.post("/cart/add/campagne/", {"quantity": 1})
        for url in ["/", "/products/", "/products/campagne/", "/cart/", "/reservations/new/", "/order/"]:
            with self.subTest(url=url):
                # When: 화면을 연다(/order/는 주문해서 주문 완료 화면을 연다)
                page = self.client.post(url, follow=True) if url == "/order/" else self.client.get(url)
                # Then: 배너 글자
                self.assertEqual(_text(page.content.decode("utf-8"), "member-banner"), "골드 회원 10% 할인")


class DetailInfoTest(PricingTestCase):
    def detail(self, slug):
        return self.client.get(f"/products/{slug}/")

    # 기능: 상품 상세에 주요 재료가 가나다순으로 보인다 (N1) · F-CATALOG-014 · T-CATALOG-014-FUNC-001
    def test_n1_detail_ingredients(self):
        rows = [("full", ["호두", "밀가루", "버터"], "재료: 밀가루, 버터, 호두"), ("none", [], "등록된 재료 없음")]
        for slug, ingredients, expected in rows:
            with self.subTest(slug=slug):
                # Given: 재료가 있는 상품과 없는 상품
                make_product(slug, self.bread, slug=slug, ingredients=ingredients)
                # When: 상세를 연다
                page = self.detail(slug)
                # Then: 재료 글자
                self.assertContains(page, expected)

    # 기능: 상품 상세에 영업 중인 매장의 재고만 보이고, 없으면 품절이다 (N2) · F-CATALOG-015 · T-CATALOG-015-FUNC-001
    def test_n2_detail_open_store_stock(self):
        # Given: 영업 매장 둘(이름순과 다르게 저장)과 휴업 매장 하나
        second, first, closed = make_store("연산점"), make_store("본점"), make_store("수원점", is_open=False)
        make_product("재고 빵", self.bread, slug="some", stocks=[(second, 2), (first, 3), (closed, 10)])
        make_product("다 팔린 빵",self.bread, slug="none", stocks=[(closed, 10)])
        rows = [("some", ["본점: 3개", "연산점: 2개"]), ("none", ["품절"])]
        for slug, expected in rows:
            with self.subTest(slug=slug):
                # When: 상세를 연다
                page = self.detail(slug)
                # Then: 영업 매장만 이름순으로 보인다
                for text in expected:
                    self.assertContains(page, text)
                self.assertNotContains(page, "수원점")
                html = page.content.decode("utf-8")
                self.assertEqual(sorted(expected, key=html.index), expected)

    # 기능: 상품 상세에 숨기지 않은 리뷰와 별점이 보인다 (N3) · F-CATALOG-016 · T-CATALOG-016-FUNC-001
    def test_n3_detail_visible_reviews(self):
        rows = [
            ("some", [4, (1, True), 5], ["4.5 (2)", "★5", "★4"]),
            ("hidden", [(1, True)], ["리뷰 없음"]),
        ]
        for slug, reviews, expected in rows:
            with self.subTest(slug=slug):
                # Given: 숨김 리뷰가 섞인 상품
                make_product(slug, self.bread, slug=slug, reviews=reviews)
                # When: 상세를 연다
                page = self.detail(slug)
                # Then: 숨기지 않은 리뷰만 최신순으로 보인다
                for text in expected:
                    self.assertContains(page, text)
                self.assertNotContains(page, "★1")
                html = page.content.decode("utf-8")
                self.assertEqual(sorted(expected, key=html.index), expected)


class OrderSaveTest(PricingTestCase):
    # 기능: 주문하면 주문이 저장되고 장바구니가 비워진다 (N4) · F-PRICING-009 · T-PRICING-009-FUNC-001
    def test_n4_order_is_saved_and_cart_emptied(self):
        # Given: 골드, 5,000원 상품
        make_product("우유 식빵", self.bread, price=5000, slug="milk")
        set_tier(self.client, "gold")
        for quantity, orders, totals in [(0, 0, []), (2, 1, [9000])]:
            with self.subTest(quantity=quantity):
                if quantity:
                    self.client.post("/cart/add/milk/", {"quantity": quantity})
                # When: 주문한다
                self.client.post("/order/", follow=True)
                # Then: 저장된 수와 빈 장바구니
                self.assertEqual((Order.objects.count(), OrderLine.objects.count()), (orders, orders))
                self.assertEqual([order.total for order in Order.objects.all()], totals)
                self.assertContains(self.client.get("/cart/"), "장바구니가 비어 있습니다.")


class TierSelectTest(PricingTestCase):
    # 기능: 머리글에서 고른 회원 등급이 다음 화면에도 유지된다 (N5) · F-COMMON-001 · T-COMMON-001-FUNC-001
    def test_n5_selected_tier_is_kept(self):
        for tier, label, banners in [("gold", "골드", 1), ("basic", "일반", 0)]:
            with self.subTest(tier=tier):
                # Given: 머리글에서 등급을 고른다
                set_tier(self.client, tier)
                # When: 상품 목록을 연다
                page = self.client.get("/products/")
                # Then: 고른 등급이 선택돼 있고 배너가 등급을 따른다
                self.assertContains(page, f'<option value="{tier}" selected>{label}</option>', html=True)
                self.assertContains(page, 'id="member-banner"', count=banners)
