"""회원가 계산 — 할인율 읽기와 회원가(업무 규칙 P2)를 한 곳에 둔다.

목록 · 상세 · 장바구니 · 주문 · 헤더 배너가 모두 여기를 부른다.
할인율은 운영 설정에서만 읽는다(이 파일이 설정에 접근하는 유일한 곳).
"""

from django.conf import settings


def discount_rate(tier):
    """회원 등급의 할인율(%)."""
    return settings.MEMBER_DISCOUNT_RATES[tier]


def member_price(price, tier):
    """정가에서 할인율만큼 깎고 10원 미만을 버린 회원가(원). 할인이 없는 등급은 정가 그대로다."""
    rate = discount_rate(tier)
    if not rate:
        return price
    discounted = price * (100 - rate) // 100
    return discounted - discounted % 10
