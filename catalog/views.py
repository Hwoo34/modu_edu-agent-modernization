"""본사 화면: 홈과 상품 목록. 상품 상세·회원 등급·장바구니·주문 화면은 shop_views.py에 있다."""

from decimal import ROUND_HALF_UP, Decimal
from types import SimpleNamespace

from django.db.models import Count, Prefetch, Q
from django.shortcuts import get_object_or_404, render

from .models import Category, Ingredient, Product, Review, Stock, Store


def category_nav():
    """종류 필터에 보여 줄 종류와 판매 중인 상품 수(쿼리 1번)."""
    return Category.objects.annotate(active_count=Count("products", filter=Q(products__is_active=True))).order_by(
        "display_order"
    )


def home(request):
    context = {
        "product_count": Product.objects.filter(is_active=True).count(),
        "store_count": Store.objects.count(),
        "open_store_count": Store.objects.filter(is_open=True).count(),
        "review_count": Review.objects.count(),
        "categories": category_nav(),
    }
    return render(request, "catalog/home.html", context)


def _list_row(product):
    """목록 한 줄에 보여 줄 값을 미리 가져온 데이터로 만든다(R3 · R4 · R5). 쿼리를 더 하지 않는다."""
    names = [i.name for i in product.ingredients.all()]
    if len(names) <= 3:
        ingredient_names = ", ".join(names)
    else:
        ingredient_names = f"{', '.join(names[:3])} 외 {len(names) - 3}개"

    stock_total = sum(s.quantity for s in product.open_stocks)

    reviews = product.visible_reviews
    if not reviews:
        rating_summary = "리뷰 없음"
    else:
        average = (Decimal(sum(r.rating for r in reviews)) / Decimal(len(reviews))).quantize(
            Decimal("0.1"), rounding=ROUND_HALF_UP
        )
        rating_summary = f"{average} ({len(reviews)})"

    return SimpleNamespace(
        slug=product.slug,
        name=product.name,
        category=product.category,
        price=product.price,
        ingredient_names=ingredient_names,
        stock_total=stock_total,
        rating_summary=rating_summary,
    )


def product_list(request):
    """본사 상품 목록. ?category=<slug>로 종류를 고른다. 판매 중지 상품은 보여 주지 않는다(R1)."""
    products = (
        Product.objects.filter(is_active=True)
        .select_related("category")
        .prefetch_related(
            Prefetch("ingredients", queryset=Ingredient.objects.order_by("name")),
            Prefetch("stocks", queryset=Stock.objects.filter(store__is_open=True), to_attr="open_stocks"),
            Prefetch("reviews", queryset=Review.objects.filter(is_hidden=False), to_attr="visible_reviews"),
        )
        .order_by("category__display_order", "name")
    )
    selected = None
    slug = request.GET.get("category")
    if slug:
        selected = get_object_or_404(Category, slug=slug)
        products = products.filter(category=selected)
    context = {
        "products": [_list_row(product) for product in products],
        "categories": category_nav(),
        "selected": selected,
    }
    return render(request, "catalog/product_list.html", context)
