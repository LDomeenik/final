"""
레시피 공유 글(COM-03) 작성·수정·삭제와 레시피 탭 공개 범위 테스트입니다.
"""

import uuid

from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import Follow
from ingredients.models import SEASONING_CATEGORY, IngredientGroup
from recipes.models import Recipe
from scores.models import Badge, UserBadge

from .models import FeedDetail, Post
from .test_posts import BragTestBase


class RecipePostTestBase(BragTestBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.tofu = IngredientGroup.objects.create(group_name="두부", category="기타")
        cls.soy = IngredientGroup.objects.create(group_name="간장", category=SEASONING_CATEGORY)

    # 작성 요청 값 (바꿀 값만 넘김)
    def make_body(self, user=None, **changes):
        body = {
            "recipe_name": "우리집 두부조림",
            "servings": 2,
            "dish_type": "반찬",
            "image_path": self.make_image(1, user=user),
            "image_paths": [self.make_image(2, user=user)],
            "content": "할머니께 배운 레시피예요",
            "ingredients": [
                {"ingredient_name": "손두부", "amount_text": "1모", "group_id": self.tofu.group_id},
                {"ingredient_name": "간장", "amount_text": "2큰술", "group_id": None},
                {"ingredient_name": "비밀 소스", "amount_text": "약간"},
            ],
            "steps": [
                {
                    "text": "두부를 썬다",
                    "image_path": self.make_image(3, user=user, purpose="recipe_step"),
                },
                {"text": "졸인다"},
            ],
        }
        body.update(changes)
        return body

    def create(self, user=None, **changes):
        user = user or self.user
        client = APIClient()
        client.force_authenticate(user=user)
        return client.post(
            reverse("recipe_post_create"), self.make_body(user, **changes), format="json"
        )

    # 글을 만들고 (글 번호, 레시피) 반환
    def create_post(self, user=None, **changes):
        response = self.create(user, **changes)
        self.assertEqual(response.status_code, 201, response.data)
        post_id = response.data["post_id"]
        return post_id, FeedDetail.objects.get(post_id=post_id).recipe


class RecipePostCreateTests(RecipePostTestBase):
    def test_글과_레시피가_함께_저장됨(self):
        response = self.create()

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["feed"]["feed_type"], "recipe")
        self.assertEqual(response.data["feed"]["recipe"]["recipe_name"], "우리집 두부조림")
        paths = []
        for image in response.data["images"]:
            paths.append(image["image_path"])
        self.assertEqual(paths, [self.make_image(1), self.make_image(2)])

        recipe = Recipe.objects.get(author=self.user)
        self.assertEqual(recipe.source, "user")
        self.assertFalse(recipe.is_recommendable)
        self.assertEqual(recipe.servings, 2)
        self.assertEqual(recipe.steps[1], {"order": 2, "text": "졸인다", "image_url": None})

    def test_재료는_번호나_같은_이름으로_그룹에_연결되고_없으면_비어_있음(self):
        _, recipe = self.create_post()
        saved = []
        for item in recipe.ingredients.all():
            saved.append(
                (item.ingredient_name, item.group_id, item.is_seasoning, item.match_source)
            )
        self.assertEqual(
            saved,
            [
                ("손두부", self.tofu.group_id, False, "user"),
                ("간장", self.soy.group_id, True, "user"),
                ("비밀 소스", None, False, "user"),
            ],
        )

    def test_선택_항목_없이도_작성됨(self):
        post_id, recipe = self.create_post(
            image_paths=[], content="", dish_type=None, steps=[{"text": "끓인다"}]
        )
        self.assertEqual(Post.objects.get(pk=post_id).content, "")
        self.assertIsNone(recipe.dish_type)

    def test_잘못된_값은_400이고_아무것도_저장하지_않음(self):
        cases = [
            ("recipe_name", {"recipe_name": " "}),
            ("servings", {"servings": 0}),
            ("dish_type", {"dish_type": "분식"}),
            ("image_path", {"image_path": self.make_image(1, user=self.other)}),
            ("image_path", {"image_path": "uploads/post/1/none.png"}),
            ("image_paths", {"image_paths": [self.make_image(1)]}),
            ("image_paths", {"image_paths": [self.make_image(9, user=self.other)]}),
            ("image_paths", {"image_paths": self.make_images(6)[1:]}),
            ("ingredients.non_field_errors", {"ingredients": []}),
            (
                "ingredients",
                {
                    "ingredients": [
                        {"ingredient_name": "두부", "amount_text": "1모", "group_id": 999999}
                    ]
                },
            ),
            ("ingredients.0.amount_text", {"ingredients": [{"ingredient_name": "두부"}]}),
            ("steps.non_field_errors", {"steps": []}),
            (
                "steps.0.image_path",
                {"steps": [{"text": "썬다", "image_path": self.make_image(1)}]},
            ),
        ]
        for field, changes in cases:
            with self.subTest(field=field, changes=changes):
                response = self.create(**changes)
                self.assertEqual(response.status_code, 400)
                self.assertIn(field, response.data["error"]["fields"])
        self.assertFalse(Recipe.objects.filter(source="user").exists())
        self.assertFalse(Post.objects.exists())

    def test_뱃지_태그를_붙이고_수정에서_보내지_않으면_그대로(self):
        UserBadge.objects.create(user=self.user, badge=Badge.objects.get(code="cook_10"))
        response = self.create(badge_codes=["cook_10"])
        self.assertEqual(response.status_code, 201)
        codes = ["first_recipe_post", "cook_10"]  # 이 글로 받은 뱃지는 자동으로
        self.assertEqual([tag["code"] for tag in response.data["feed"]["badge_tags"]], codes)

        url = f"/api/v1/posts/{response.data['post_id']}/"
        for changes, expected in (({}, codes), ({"badge_codes": ["cook_10"]}, ["cook_10"])):
            response = self.client.patch(url, self.make_body(**changes), format="json")
            tags = [tag["code"] for tag in response.data["feed"]["badge_tags"]]
            self.assertEqual(tags, expected)

    def test_비회원은_401(self):
        response = APIClient().post(reverse("recipe_post_create"), {}, format="json")
        self.assertEqual(response.status_code, 401)


class RecipePostEditTests(RecipePostTestBase):
    def setUp(self):
        super().setUp()
        self.post_id, self.shared = self.create_post()
        self.url = reverse("post_detail", args=[self.post_id])

    def test_수정_화면에_채울_값은_작성자에게만(self):
        form = self.client.get(self.url).data["feed"]["recipe_form"]
        self.assertEqual(form["recipe_name"], "우리집 두부조림")
        self.assertEqual(form["ingredients"][0]["group_id"], self.tofu.group_id)
        self.assertEqual(
            form["steps"][0]["image"]["image_path"], self.make_image(3, purpose="recipe_step")
        )
        self.assertIsNone(form["steps"][1]["image"])

        self.client.force_authenticate(user=self.other)
        self.assertIsNone(self.client.get(self.url).data["feed"]["recipe_form"])

    def test_수정하면_같은_레시피가_바뀜(self):
        body = self.make_body(
            recipe_name="매운 두부조림",
            image_paths=[],
            ingredients=[{"ingredient_name": "두부", "amount_text": "2모"}],
        )

        response = self.client.patch(self.url, body, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["images"]), 1)
        self.shared.refresh_from_db()
        self.assertEqual(self.shared.recipe_name, "매운 두부조림")
        self.assertEqual(self.shared.ingredients.count(), 1)

    def test_일부만_보내면_400(self):
        response = self.client.patch(self.url, {"content": "본문만"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.shared.refresh_from_db()
        self.assertEqual(self.shared.ingredients.count(), 3)

    def test_남의_글은_수정과_삭제가_403(self):
        self.client.force_authenticate(user=self.other)
        response = self.client.patch(self.url, self.make_body(self.other), format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.client.delete(self.url).status_code, 403)

    def test_삭제하면_레시피_탭에서도_빠지고_상세는_삭제_안내용으로_남음(self):
        self.assertEqual(self.client.delete(self.url).status_code, 204)

        response = self.client.get(reverse("recipe_list"), {"source": "user"})
        self.assertEqual(response.data["count"], 0)
        data = self.client.get(reverse("recipe_detail", args=[self.shared.recipe_id])).data
        self.assertFalse(data["is_active"])
        self.assertIsNone(data["feed_post_id"])

    def test_공공_레시피를_연결한_글을_지워도_레시피는_그대로(self):
        post = self.make_post(feed_type="recipe")
        FeedDetail.objects.filter(post=post).update(recipe=self.recipe)

        self.client.delete(reverse("post_detail", args=[post.post_id]))

        self.recipe.refresh_from_db()
        self.assertTrue(self.recipe.is_active)


class SharedRecipeVisibilityTests(RecipePostTestBase):
    def setUp(self):
        super().setUp()
        _, self.open_recipe = self.create_post(self.other)
        _, self.hidden_recipe = self.create_post(self.private, recipe_name="비밀 조림")

    def get_names(self, client, **params):
        response = client.get(reverse("recipe_list"), params)
        names = []
        for card in response.data["results"]:
            names.append(card["recipe_name"])
        return names

    def complete(self, recipe):
        return self.client.post(
            reverse("recipe_completion_create"),
            {
                "request_key": str(uuid.uuid4()),
                "recipe_id": recipe.recipe_id,
                "confirm_without_inventory": True,
            },
            format="json",
        )

    def test_레시피_탭의_사진과_원본_글_번호(self):
        card = self.client.get(reverse("recipe_list"), {"source": "user"}).data["results"][0]
        self.assertTrue(card["image_url"].startswith("http://testserver/media/uploads/post/"))

        url = reverse("recipe_detail", args=[self.open_recipe.recipe_id])
        data = self.client.get(url).data
        self.assertEqual(data["author"], "이웃")
        self.assertEqual(data["feed_post_id"], self.open_recipe.feed_details.get().post_id)
        self.assertIn("/media/uploads/recipe_step/", data["steps"][0]["image_url"])
        self.assertIsNone(data["steps"][1]["image_url"])

    def test_공공_레시피의_외부_사진_주소는_그대로(self):
        Recipe.objects.filter(pk=self.recipe.pk).update(image_url="https://example.com/a.png")
        data = self.client.get(reverse("recipe_detail", args=[self.recipe.recipe_id])).data
        self.assertEqual(data["image_url"], "https://example.com/a.png")

    def test_비공개_계정의_레시피는_승인된_팔로워와_본인에게만(self):
        guest = APIClient()
        url = reverse("recipe_detail", args=[self.hidden_recipe.recipe_id])
        preview = reverse("completion_preview", args=[self.hidden_recipe.recipe_id])

        for client in [guest, self.client]:
            self.assertEqual(self.get_names(client), ["두부조림", "우리집 두부조림"])
            self.assertEqual(self.get_names(client, q="비밀"), [])
            self.assertEqual(client.get(url).status_code, 403)
        self.assertEqual(self.client.get(preview).status_code, 403)
        self.assertEqual(self.complete(self.hidden_recipe).status_code, 403)

        Follow.objects.create(follower=self.user, following=self.private, status="accepted")
        self.assertEqual(self.get_names(self.client, source="user")[0], "비밀 조림")
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.get(preview).status_code, 200)
        self.assertEqual(self.complete(self.hidden_recipe).status_code, 201)

        self.client.force_authenticate(user=self.private)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_비공개_레시피로_요리한_자랑_글에는_레시피가_보이지_않음(self):
        completion = self.make_completion(self.other)
        completion.recipe = self.hidden_recipe
        completion.save()
        post = self.make_post(self.other, completion=completion)

        url = reverse("post_detail", args=[post.post_id])
        self.assertIsNone(self.client.get(url).data["feed"]["recipe"])
        Follow.objects.create(follower=self.user, following=self.private, status="accepted")
        self.assertEqual(self.client.get(url).data["feed"]["recipe"]["recipe_name"], "비밀 조림")
