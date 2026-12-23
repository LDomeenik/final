"""
레시피 공유 글(COM-03)의 요청 검증과 수정 화면용 응답입니다.
"""

from django.db.models import Q
from rest_framework import serializers

from common.uploads import get_image_url, is_own_image
from ingredients.models import IngredientGroup
from recipes.serializers import DISH_TYPES

from .badge_tags import BadgeCodesField
from .serializers import CONTENT_MAX_LENGTH


# 재료 한 줄
class RecipePostIngredientSerializer(serializers.Serializer):
    """
    - group_id: 자동완성에서 고른 재료 그룹 (목록에 없는 재료면 null)
    """

    ingredient_name = serializers.CharField(max_length=50)
    amount_text = serializers.CharField(max_length=50)
    group_id = serializers.IntegerField(required=False, allow_null=True, default=None)


# 조리 단계 하나
class RecipePostStepSerializer(serializers.Serializer):
    """
    - image_path: 단계 사진 (선택, 업로드 용도 recipe_step)
    """

    text = serializers.CharField(max_length=500)
    image_path = serializers.CharField(
        required=False, allow_null=True, default=None, max_length=300
    )

    def validate_image_path(self, path):
        if path is None:
            return None
        if not is_own_image(self.context["request"].user, path, "recipe_step"):
            raise serializers.ValidationError("사진을 다시 올려 주세요.")
        return path


# 레시피 공유 글 작성·수정 요청 (수정할 때도 양식 전체를 받음)
class RecipePostSerializer(serializers.Serializer):
    """
    - image_path: 완성 사진 1장 (글의 대표 사진이면서 레시피 탭의 사진)
    - image_paths: 자유 사진 0~4장
    - content: 하고 싶은 말 (선택)
    - badge_codes: 태그로 붙일, 내가 받은 뱃지 (선택)
    """

    recipe_name = serializers.CharField(max_length=100)
    servings = serializers.IntegerField(min_value=1, max_value=20)
    dish_type = serializers.ChoiceField(
        choices=DISH_TYPES, required=False, allow_null=True, default=None
    )
    image_path = serializers.CharField(max_length=300)
    image_paths = serializers.ListField(
        child=serializers.CharField(max_length=300),
        required=False,
        default=list,
        max_length=4,
        error_messages={"max_length": "자유 사진은 4장까지 올릴 수 있어요."},
    )
    content = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=CONTENT_MAX_LENGTH
    )
    badge_codes = BadgeCodesField()
    ingredients = RecipePostIngredientSerializer(
        many=True,
        min_length=1,
        max_length=50,
        error_messages={
            "min_length": "재료를 1개 이상 넣어 주세요.",
            "max_length": "재료는 50개까지 넣을 수 있어요.",
        },
    )
    steps = RecipePostStepSerializer(
        many=True,
        min_length=1,
        max_length=20,
        error_messages={
            "min_length": "조리 순서를 1개 이상 적어 주세요.",
            "max_length": "조리 순서는 20개까지 적을 수 있어요.",
        },
    )

    def validate_image_path(self, path):
        if not is_own_image(self.context["request"].user, path, "post"):
            raise serializers.ValidationError("사진을 다시 올려 주세요.")
        return path

    def validate_image_paths(self, paths):
        for path in paths:
            self.validate_image_path(path)
        return paths

    # 재료마다 group을 붙임 (번호로 찾고, 번호가 없으면 이름이 같은 그룹)
    def validate_ingredients(self, rows):
        group_ids = []
        names = []
        for row in rows:
            names.append(row["ingredient_name"])
            if row["group_id"] is not None:
                group_ids.append(row["group_id"])

        groups_by_id = {}
        groups_by_name = {}
        groups = IngredientGroup.objects.filter(Q(group_id__in=group_ids) | Q(group_name__in=names))
        for group in groups:
            groups_by_id[group.group_id] = group
            groups_by_name[group.group_name] = group

        for row in rows:
            if row["group_id"] is None:
                row["group"] = groups_by_name.get(row["ingredient_name"])
            elif row["group_id"] in groups_by_id:
                row["group"] = groups_by_id[row["group_id"]]
            else:
                raise serializers.ValidationError("없는 재료가 있어요. 재료를 다시 골라 주세요.")
        return rows

    def validate(self, attrs):
        paths = [attrs["image_path"], *attrs["image_paths"]]
        if len(set(paths)) != len(paths):
            raise serializers.ValidationError({"image_paths": ["같은 사진이 두 번 들어 있어요."]})
        return attrs


# 수정 화면에 채울 레시피 값 (완성 사진과 자유 사진은 게시글의 images에 있음)
def get_recipe_form(recipe, request):
    ingredients = []
    for item in recipe.ingredients.all():
        ingredients.append(
            {
                "ingredient_name": item.ingredient_name,
                "amount_text": item.amount_text,
                "group_id": item.group_id,
            }
        )

    steps = []
    for step in recipe.steps:
        image = None
        if step["image_url"]:
            image = {
                "image_path": step["image_url"],
                "url": get_image_url(step["image_url"], request),
            }
        steps.append({"text": step["text"], "image": image})

    return {
        "recipe_name": recipe.recipe_name,
        "servings": recipe.servings,
        "dish_type": recipe.dish_type,
        "ingredients": ingredients,
        "steps": steps,
    }
