import tempfile
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import Region, User

from .management.commands.seed_reference import (
    FORMAL_DAYS,
    GROUP_CSV,
    read_csv,
    to_bool,
    to_keep_days,
)
from .models import DEFAULT_KEEP_DAYS, Ingredient, IngredientGroup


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


# 기준 데이터 시드 (seed_reference)
class SeedReferenceTests(TestCase):
    def run_seed(self):
        # 결과 문구가 테스트 출력에 섞이지 않게 StringIO로 받음
        call_command("seed_reference", stdout=StringIO())

    def test_seed_twice_without_duplicates(self):
        self.run_seed()
        self.run_seed()

        # 그룹마다 같은 이름의 대표 표준 재료가 하나씩, 모두 presence
        group_count = len(read_csv(GROUP_CSV))
        self.assertEqual(IngredientGroup.objects.count(), group_count)
        self.assertEqual(Ingredient.objects.count(), group_count)
        self.assertEqual(Ingredient.objects.filter(quantity_mode="presence").count(), group_count)

        # 보관 일수는 기본 위치에만 형식값, TRUE는 True로 들어갔는지
        egg = Ingredient.objects.get(ingredient_name="계란")
        self.assertEqual(egg.group.group_name, "계란")
        self.assertEqual(egg.default_storage, "fridge")
        self.assertEqual(egg.fridge_days, FORMAL_DAYS)
        self.assertIsNone(egg.freezer_days)
        self.assertIsNone(egg.room_days)
        self.assertIsNone(egg.default_unit)
        self.assertTrue(egg.group.is_featured)

        # 보관 기준 일수: CSV 값 그대로, 양념은 비워 두면 기본값
        self.assertEqual(egg.group.keep_days, 21)
        self.assertEqual(IngredientGroup.objects.get(group_name="김치").keep_days, 35)
        soy = IngredientGroup.objects.get(group_name="간장")
        self.assertEqual(soy.keep_days, DEFAULT_KEEP_DAYS)

    def test_existing_ingredients_are_kept(self):
        # 시드 전에 있던 재료: 그룹과 이름이 같으면 presence로 바뀌고, 다르면 그대로 남음
        milk = IngredientGroup.objects.create(group_name="우유", category="유제품·계란")
        create_ingredient(milk, "우유", fridge_days=10)
        create_ingredient(milk, "저지방우유", fridge_days=10)

        self.run_seed()

        whole = Ingredient.objects.get(ingredient_name="우유")
        self.assertEqual(whole.quantity_mode, "presence")

        low_fat = Ingredient.objects.get(ingredient_name="저지방우유")
        self.assertEqual(low_fat.quantity_mode, "amount")
        self.assertEqual(low_fat.fridge_days, 10)

        # 같은 이름의 그룹이 새로 생기지 않음
        self.assertEqual(IngredientGroup.objects.filter(group_name="우유").count(), 1)

    def test_wrong_choice_rolls_back(self):
        # 둘째 줄에 보관 위치 오타(fride)가 있는 그룹 CSV로 바꿔서 실행
        with tempfile.TemporaryDirectory() as folder:
            bad_csv = Path(folder) / "ingredient_groups.csv"
            bad_csv.write_text(
                "group_name,category,icon,is_featured,default_storage,keep_days\n"
                "우유,유제품·계란,,TRUE,fridge,7\n"
                "계란,유제품·계란,,TRUE,fride,21\n",
                encoding="utf-8",
            )
            with patch("ingredients.management.commands.seed_reference.GROUP_CSV", bad_csv):
                with self.assertRaises(CommandError):
                    self.run_seed()

        # 앞에서 넣은 시·군·구, 첫째 줄의 그룹과 재료까지 전부 되돌아감
        self.assertEqual(IngredientGroup.objects.count(), 0)
        self.assertEqual(Ingredient.objects.count(), 0)
        self.assertEqual(Region.objects.count(), 0)

    # 보관 기준 일수: 양념이 아닌데 비었거나, 0 이하·글자면 실패
    def test_wrong_keep_days(self):
        for value in ["", "0", "-3", "일주일"]:
            with self.subTest(value=value), self.assertRaises(CommandError):
                to_keep_days({"group_name": "우유", "category": "유제품·계란", "keep_days": value})

    def test_to_bool_rejects_other_values(self):
        self.assertTrue(to_bool("TRUE"))
        self.assertFalse(to_bool("FALSE"))
        with self.assertRaises(CommandError):
            to_bool("true")


# fixture에서 재료 그룹을 이름으로 연결
class IngredientGroupNaturalKeyTests(TestCase):
    def test_group_is_found_by_natural_key(self):
        group = IngredientGroup.objects.create(group_name="양파", category="채소·과일")

        found = IngredientGroup.objects.get_by_natural_key(*group.natural_key())

        self.assertEqual(found, group)
