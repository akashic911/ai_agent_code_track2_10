"""문제 1 상품 목록 — 회귀 테스트 (harness/CONTRACT-1.md 「지킬 기능」).

데이터는 notes/keep-1.md의 정답 데이터셋이고, 기대값은 업무 규칙(docs/rules-1.md)으로 계산했다.
"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import names, read_rows


class ListTestCase(TestCase):
    def setUp(self):
        self.cake = make_category("케이크", "cake", display_order=1)

    def page(self, url="/products/"):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        return response.content.decode("utf-8")

    def rows(self, url="/products/"):
        return read_rows(self.page(url))

    def only_row(self):
        rows = self.rows()
        self.assertEqual(len(rows), 1)
        return rows[0]


class ActiveProductTest(ListTestCase):
    # 판매 중인 상품만 목록에 보인다
    def test_r1_inactive_product_is_hidden(self):
        for name in ["가 케이크", "나 케이크", "다 케이크"]:
            make_product(name, self.cake)
        make_product("중지 케이크", self.cake, is_active=False)
        self.assertEqual(names(self.rows()), ["가 케이크", "나 케이크", "다 케이크"])


class OrderTest(TestCase):
    def setUp(self):
        # 표시 순서가 뒤인 종류를 먼저 저장한다(저장 순서로 정렬하는 코드를 잡는다)
        self.bread = make_category("식빵", "bread", display_order=2)
        self.cake = make_category("케이크", "cake", display_order=1)
        make_product("호두 롤", self.cake)
        make_product("녹차 롤", self.cake)

    def listed(self):
        return names(read_rows(self.client.get("/products/").content))

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_order_then_name(self):
        make_product("우유 식빵", self.bread)
        self.assertEqual(self.listed(), ["녹차 롤", "호두 롤", "우유 식빵"])

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_order_comes_before_name(self):
        make_product("검은깨 식빵", self.bread)
        self.assertEqual(self.listed(), ["녹차 롤", "호두 롤", "검은깨 식빵"])


class IngredientTest(ListTestCase):
    def shown(self, ingredients):
        make_product("재료 케이크", self.cake, ingredients=ingredients)
        return self.only_row()["ingredients"]

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_three_ingredients_are_all_shown(self):
        self.assertEqual(self.shown(["호두", "버터", "밀가루"]), "밀가루, 버터, 호두")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_four_ingredients_are_shortened(self):
        self.assertEqual(self.shown(["호두", "버터", "밀가루", "설탕"]), "밀가루, 버터, 설탕 외 1개")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_five_ingredients_are_shortened(self):
        self.assertEqual(self.shown(["호두", "버터", "밀가루", "설탕", "달걀"]), "달걀, 밀가루, 버터 외 2개")


class StockTest(ListTestCase):
    def setUp(self):
        super().setUp()
        self.main = make_store("본점")
        self.gangnam = make_store("강남점")
        self.closed = make_store("수원점", is_open=False)

    def shown(self, stocks, reviews=()):
        make_product("재고 케이크", self.cake, stocks=stocks, reviews=reviews)
        return self.only_row()["stock"]

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_zero_is_sold_out(self):
        self.assertEqual(self.shown([(self.main, 0)]), "품절")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_one_is_counted(self):
        self.assertEqual(self.shown([(self.main, 1)]), "1개")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_closed_store_is_excluded(self):
        stocks = [(self.main, 3), (self.gangnam, 4), (self.closed, 10)]
        self.assertEqual(self.shown(stocks), "7개")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_stock_is_not_multiplied_by_reviews(self):
        stocks = [(self.main, 3), (self.gangnam, 4), (self.closed, 10)]
        self.assertEqual(self.shown(stocks, reviews=[4, 5]), "7개")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_only_closed_store_is_sold_out(self):
        self.assertEqual(self.shown([(self.closed, 5)]), "품절")


class RatingTest(ListTestCase):
    def shown(self, reviews):
        make_product("별점 케이크", self.cake, reviews=reviews)
        return self.only_row()["rating"]

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_hidden_review_excluded_and_half_rounds_up(self):
        self.assertEqual(self.shown([4, 4, 5, 4, (1, True)]), "4.3 (4)")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_below_half_rounds_down(self):
        self.assertEqual(self.shown([4] * 19 + [5] * 6), "4.2 (25)")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_no_review(self):
        self.assertEqual(self.shown([]), "리뷰 없음")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_only_hidden_review(self):
        self.assertEqual(self.shown([(5, True)]), "리뷰 없음")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_one_review(self):
        self.assertEqual(self.shown([5]), "5.0 (1)")


class LinkTest(ListTestCase):
    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_detail(self):
        make_product("링크 케이크", self.cake, slug="cake-001")
        href = self.only_row()["href"]
        self.assertEqual(href, "/products/cake-001/")
        self.assertIn("링크 케이크", self.page(href))


class FreshValueTest(ListTestCase):
    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_stock_change_is_shown_next_request(self):
        main, gangnam = make_store("본점"), make_store("강남점")
        product = make_product("재고 케이크", self.cake, stocks=[(main, 3), (gangnam, 4)])
        self.assertEqual(self.only_row()["stock"], "7개")
        Stock.objects.filter(product=product, store=main).update(quantity=8)
        self.assertEqual(self.only_row()["stock"], "12개")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_new_review_is_shown_next_request(self):
        product = make_product("별점 케이크", self.cake, reviews=[4])
        self.assertEqual(self.only_row()["rating"], "4.0 (1)")
        Review.objects.create(product=product, rating=5)
        self.assertEqual(self.only_row()["rating"], "4.5 (2)")


class ColumnTest(ListTestCase):
    # 목록의 각 줄에 상품명 · 종류 · 정가 · 주요 재료 · 재고 · 평균 별점 칸이 보인다
    def test_c1_row_shows_all_columns(self):
        make_product("호두 파운드", self.cake, price=4350, slug="walnut",
                     ingredients=["호두", "밀가루", "버터"], stocks=[(make_store("본점"), 3)], reviews=[4, 5])
        self.assertEqual(self.only_row(), {
            "slug": "walnut", "name": "호두 파운드", "href": "/products/walnut/", "category": "케이크",
            "price": "4,350원", "ingredients": "밀가루, 버터, 호두", "stock": "3개", "rating": "4.5 (2)",
        })


class OnePageTest(ListTestCase):
    # 판매 중인 상품은 페이지를 나누지 않고 한 화면에 모두 보인다
    def test_c2_all_products_on_one_page(self):
        for i in range(101):
            make_product(f"케이크 {i:03d}", self.cake)
        self.assertEqual(len(self.rows()), 101)


class CategoryFilterTest(ListTestCase):
    def setUp(self):
        super().setUp()
        bread = make_category("식빵", "bread", display_order=2)
        make_product("가 케이크", self.cake)
        make_product("나 케이크", self.cake)
        make_product("우유 식빵", bread)
        make_product("중지 케이크", self.cake, is_active=False)

    def count_text(self, url):
        return re.search(r'id="row-count">([^<]*)<', self.page(url)).group(1).strip()

    # 종류를 고르면 그 종류의 상품만 보인다
    def test_c3_selected_category_only(self):
        self.assertEqual(names(self.rows("/products/?category=cake")), ["가 케이크", "나 케이크"])

    # 종류를 고르면 그 종류의 상품만 보인다
    def test_c3_no_category_shows_all(self):
        self.assertEqual(names(self.rows()), ["가 케이크", "나 케이크", "우유 식빵"])

    # 목록 제목 옆에 지금 보이는 상품 수가 「N개」로 나온다
    def test_c4_count_of_all(self):
        self.assertEqual(self.count_text("/products/"), "3개")

    # 목록 제목 옆에 지금 보이는 상품 수가 「N개」로 나온다
    def test_c4_count_of_category(self):
        self.assertEqual(self.count_text("/products/?category=cake"), "2개")


class MemberColumnTest(ListTestCase):
    def setUp(self):
        super().setUp()
        make_product("회원 케이크", self.cake)

    def table_head(self, html):
        return re.search(r"<thead>.*?</thead>", html, re.S).group(0)

    # 골드 회원이면 목록에 회원가 칸이 보인다
    def test_c5_basic_member_has_no_member_column(self):
        html = self.page()
        self.assertNotIn("회원가", self.table_head(html))
        self.assertNotIn("member_price", read_rows(html)[0])

    # 골드 회원이면 목록에 회원가 칸이 보인다
    def test_c5_gold_member_has_member_column(self):
        self.client.post("/member/tier/", {"tier": "gold"})
        html = self.page()
        self.assertIn("골드 회원가", self.table_head(html))
        self.assertIn("member_price", read_rows(html)[0])  # 금액은 요청 2에서 확인한다


class DetailRatingTest(ListTestCase):
    def detail_rating(self, reviews):
        make_product("상세 케이크", self.cake, slug="detail", reviews=reviews)
        html = self.page("/products/detail/")
        found = re.search(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", html, re.S)
        return " ".join(found.group(1).split())

    # 상품 상세의 리뷰 제목 옆에도 목록과 같은 별점이 보인다
    def test_c6_detail_rating(self):
        self.assertEqual(self.detail_rating([4, 4, 5, 4, (1, True)]), "4.3 (4)")

    # 상품 상세의 리뷰 제목 옆에도 목록과 같은 별점이 보인다
    def test_c6_detail_no_review(self):
        self.assertEqual(self.detail_rating([]), "리뷰 없음")
