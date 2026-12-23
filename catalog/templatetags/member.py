"""모든 화면이 쓰는 회원가 · 할인율. 뷰는 함수로 부르고, 템플릿은 필터로 쓴다.

    {% load member %}
    {{ product.price|member_price:member_tier|won }}
    {{ member_tier|discount_rate }}
"""

from django import template
from django.conf import settings

register = template.Library()


@register.filter
def discount_rate(tier):
    """회원 등급의 할인율(%). 할인율 설정은 여기서만 읽는다."""
    return settings.MEMBER_DISCOUNT_RATES[tier]


@register.filter
def member_price(price, tier):
    """정가와 회원 등급으로 모든 화면에 보일 단가(원)를 계산한다."""
    if tier == "basic":
        return price  # 일반 등급은 정가 그대로(끝자리를 버리지 않는다)
    discounted = price * (100 - discount_rate(tier)) // 100
    return discounted - discounted % 10  # 10원 미만 버림
