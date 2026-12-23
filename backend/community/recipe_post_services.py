"""
레시피 공유 글(COM-03) 저장 로직입니다.
글과 레시피를 함께 저장해서, 등록하면 레시피 탭에서도 볼 수 있습니다.
"""

from django.db import transaction

from ingredients.models import SEASONING_CATEGORY
from recipes.models import Recipe, RecipeIngredient

from .models import FeedDetail, Post
from .services import delete_post, save_post_images, update_post


# 이 글이 등록한 레시피 (나눔 글, 자랑 글, 남의 레시피나 공공 레시피를 연결한 글이면 None)
def get_shared_recipe(post):
    if post.board != Post.Board.FEED:
        return None
    detail = post.feed_detail
    if detail.feed_type != FeedDetail.FeedType.RECIPE or detail.recipe is None:
        return None
    if detail.recipe.author_id != post.author_id:
        return None
    return detail.recipe


# 입력값 → 레시피 컬럼 (사진은 주소 대신 업로드 경로로 저장하고, 응답할 때 주소로 바꿈)
def build_recipe_values(data):
    steps = []
    for order, step in enumerate(data["steps"], start=1):
        steps.append({"order": order, "text": step["text"], "image_url": step["image_path"]})

    return {
        "recipe_name": data["recipe_name"],
        "servings": data["servings"],
        "dish_type": data["dish_type"],
        "image_url": data["image_path"],
        "steps": steps,
    }


# 재료를 받은 순서대로 저장
def save_ingredients(recipe, rows):
    ingredients = []
    for order, row in enumerate(rows, start=1):
        group = row["group"]
        ingredients.append(
            RecipeIngredient(
                recipe=recipe,
                group=group,
                raw_text=f"{row['ingredient_name']} {row['amount_text']}"[:100],
                ingredient_name=row["ingredient_name"],
                amount_text=row["amount_text"],
                is_seasoning=group is not None and group.category == SEASONING_CATEGORY,
                match_source=RecipeIngredient.MatchSource.USER,
                sort_order=order,
            )
        )
    RecipeIngredient.objects.bulk_create(ingredients)


# 레시피 공유 글 작성 (POST /posts/feed/recipe/)
@transaction.atomic
def create_recipe_post(user, data):
    """
    - data: RecipePostSerializer가 확인한 값
    - 반환: 만든 글
    글·레시피·재료·사진 중 하나라도 실패하면 모두 저장하지 않습니다.
    """

    recipe = Recipe.objects.create(
        source=Recipe.Source.USER,
        author=user,
        is_recommendable=False,  # 사용자 레시피는 추천 후보에서 제외 (기능 명세 COM-03)
        **build_recipe_values(data),
    )
    save_ingredients(recipe, data["ingredients"])

    post = Post.objects.create(author=user, board=Post.Board.FEED, content=data["content"])
    detail = FeedDetail.objects.create(
        post=post, feed_type=FeedDetail.FeedType.RECIPE, recipe=recipe
    )
    detail.badges.set(data.get("badge_codes", []))
    save_post_images(post, [data["image_path"], *data["image_paths"]])
    return post


# 레시피 공유 글 수정 (PATCH /posts/{post_id}/, 양식 전체를 다시 저장)
@transaction.atomic
def update_recipe_post(post, recipe, data):
    """
    이미 이 레시피로 요리한 사람의 완료 기록은 그대로 둡니다. (레시피 번호가 바뀌지 않음)
    """

    update_post(
        post,
        data["content"],
        [data["image_path"], *data["image_paths"]],
        data.get("badge_codes"),
    )

    # 바꾼 컬럼만 저장 (is_active 등 다른 값을 덮어쓰지 않도록)
    values = build_recipe_values(data)
    for name, value in values.items():
        setattr(recipe, name, value)
    recipe.save(update_fields=[*values, "updated_at"])

    recipe.ingredients.all().delete()
    save_ingredients(recipe, data["ingredients"])


# 레시피 공유 글 삭제 (글은 삭제 표시, 레시피는 레시피 탭에서 빠지게 비활성화)
@transaction.atomic
def delete_recipe_post(post, recipe):
    delete_post(post)
    recipe.is_active = False
    recipe.save(update_fields=["is_active", "updated_at"])
