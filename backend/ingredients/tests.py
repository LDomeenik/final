from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User

from .models import Ingredient, IngredientGroup


# 응답 results에서 이름만 순서대로 꺼냄
def get_names(response, key):
    names = []
    for row in response.data["results"]:
        names.append(row[key])
    return names


# 테스트용 표준 재료 생성 (보관 일수만 바꿔 가며 사용)
def create_ingredient(group, name, fridge_days=None, freezer_days=None, room_days=None):
    return Ingredient.objects.create(
        group=group,
        ingredient_name=name,
        default_storage="fridge",
        fridge_days=fridge_days,
        freezer_days=freezer_days,
        room_days=room_days,
        expiry_basis="general",
        quantity_mode="amount",
        default_unit="g",
    )


# 표준 재료 자동완성
class IngredientListTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="dang@example.com", password="x", nickname="dang"
        )
        self.client.force_authenticate(user=self.user)

        self.milk = IngredientGroup.objects.create(group_name="우유", category="유제품·계란")
        green_onion = IngredientGroup.objects.create(group_name="대파", category="채소·과일")
        onion = IngredientGroup.objects.create(group_name="양파", category="채소·과일")

        create_ingredient(self.milk, "우유", fridge_days=7)
        create_ingredient(self.milk, "저지방우유", fridge_days=7)
        create_ingredient(green_onion, "대파", fridge_days=7, freezer_days=30, room_days=3)
        create_ingredient(onion, "양파", fridge_days=30, room_days=14)

    def test_로그인_없으면_401(self):
        self.client.force_authenticate(user=None)

        response = self.client.get(reverse("ingredient_list"), {"q": "파"})

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_q와_group_id가_둘_다_없으면_400(self):
        response = self.client.get(reverse("ingredient_list"))

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["error"]["code"], "validation_error")

    def test_공백뿐인_검색어는_400(self):
        response = self.client.get(reverse("ingredient_list"), {"q": "  "})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_한_글자_검색어도_이름에_들어_있으면_가나다순으로_나옴(self):
        response = self.client.get(reverse("ingredient_list"), {"q": "파"})

        self.assertEqual(get_names(response, "ingredient_name"), ["대파", "양파"])

    def test_띄어쓰기가_달라도_유사도로_찾고_가까운_순으로_정렬(self):
        response = self.client.get(reverse("ingredient_list"), {"q": "저지방 우유"})

        self.assertEqual(get_names(response, "ingredient_name")[0], "저지방우유")

    def test_group_id면_그룹의_표준_재료_전체(self):
        response = self.client.get(reverse("ingredient_list"), {"group_id": self.milk.group_id})

        self.assertEqual(get_names(response, "ingredient_name"), ["우유", "저지방우유"])

    def test_응답_필드와_보관_가능_위치(self):
        response = self.client.get(reverse("ingredient_list"), {"q": "대파"})

        row = response.data["results"][0]
        self.assertEqual(
            list(row.keys()),
            [
                "ingredient_id",
                "ingredient_name",
                "group",
                "default_storage",
                "available_storages",
                "quantity_mode",
                "default_unit",
            ],
        )
        self.assertEqual(row["group"]["group_name"], "대파")
        self.assertEqual(row["available_storages"], ["fridge", "freezer", "room"])

    def test_일수가_없는_보관_위치는_빠짐(self):
        response = self.client.get(reverse("ingredient_list"), {"q": "양파"})

        self.assertEqual(response.data["results"][0]["available_storages"], ["fridge", "room"])


# 재료 그룹 목록·검색
class IngredientGroupListTests(APITestCase):
    def setUp(self):
        IngredientGroup.objects.create(group_name="양파", category="채소·과일", is_featured=True)
        IngredientGroup.objects.create(group_name="감자", category="채소·과일", is_featured=True)
        IngredientGroup.objects.create(group_name="두부", category="가공식품", is_featured=True)
        IngredientGroup.objects.create(group_name="고추장", category="음료·소스·양념")

    def test_로그인_없이_분류와_이름_가나다순으로_전체_조회(self):
        response = self.client.get(reverse("ingredient_group_list"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(get_names(response, "group_name"), ["두부", "고추장", "감자", "양파"])

    def test_만료된_토큰이_붙어_와도_200(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer expired-or-broken-token")

        response = self.client.get(reverse("ingredient_group_list"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_featured면_기본_칩만(self):
        response = self.client.get(reverse("ingredient_group_list"), {"featured": "true"})

        self.assertNotIn("고추장", get_names(response, "group_name"))
        self.assertEqual(len(response.data["results"]), 3)

    def test_featured_값이_이상하면_400(self):
        response = self.client.get(reverse("ingredient_group_list"), {"featured": "abc"})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_검색어로_그룹_찾기(self):
        response = self.client.get(reverse("ingredient_group_list"), {"q": "파"})

        self.assertEqual(get_names(response, "group_name"), ["양파"])
