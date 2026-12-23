"""
게시글 상세(COM-04)와 자랑 글 작성·수정·삭제(COM-02) 테스트입니다.
"""

from datetime import date, timedelta

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.urls import reverse
from django.utils import timezone

from common.test_uploads import PNG, MediaTestCase
from recipes.models import RecipeCompletion
from scores.models import Badge, UserBadge

from .models import FeedDetail, Post, PostImage
from .tests import CommunityTestBase


class PostDetailTests(CommunityTestBase):
    def get_post(self, post_id):
        return self.client.get(reverse("post_detail", args=[post_id]))

    def test_상세_응답_모양(self):
        completion = self.make_completion(self.other, use_first_used_cnt=2)
        content = "가" * 300 + "\n둘째 줄"
        post = self.make_post(self.other, content, completion=completion, images=2)

        response = self.get_post(post.post_id)

        self.assertEqual(response.status_code, 200)
        prefix = f"uploads/post/{self.other.id}/{post.post_id}"
        self.assertEqual(
            response.data,
            {
                "post_id": post.post_id,
                "board": "feed",
                "author": {"id": self.other.id, "nickname": "이웃", "profile_image_url": None},
                "content": content,
                "images": [
                    {
                        "image_path": f"{prefix}-1.png",
                        "url": f"http://testserver/media/{prefix}-1.png",
                    },
                    {
                        "image_path": f"{prefix}-2.png",
                        "url": f"http://testserver/media/{prefix}-2.png",
                    },
                ],
                "reaction_cnt": 0,
                "is_reacted": False,
                "comment_cnt": 0,
                "is_mine": False,
                "created_at": "2026-12-20T12:00:00+09:00",
                "feed": {
                    "feed_type": "brag",
                    "completion_badge": {"use_first_used_cnt": 2},
                    "badge_tags": [],
                    "recipe": {"recipe_id": self.recipe.recipe_id, "recipe_name": "두부조림"},
                    "recipe_form": None,
                },
                "share": None,
            },
        )

    def test_내_글이면_is_mine(self):
        post = self.make_post()
        self.assertTrue(self.get_post(post.post_id).data["is_mine"])

    def test_없는_글은_404(self):
        self.assertEqual(self.get_post(999999).status_code, 404)

    def test_삭제된_글은_작성자에게도_404와_안내_문구(self):
        post = self.make_post()
        Post.objects.filter(pk=post.pk).update(is_deleted=True)

        response = self.get_post(post.post_id)

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["error"]["code"], "not_found")
        self.assertEqual(response.data["error"]["message"], "삭제된 게시글이에요")

    def test_비공개_계정의_글은_본인만(self):
        post = self.make_post(self.private)

        response = self.get_post(post.post_id)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["error"]["message"], "비공개 계정의 게시글이에요")

        self.client.force_authenticate(user=self.private)
        self.assertEqual(self.get_post(post.post_id).status_code, 200)

    def test_비회원은_401(self):
        post = self.make_post()
        self.client.force_authenticate(user=None)
        self.assertEqual(self.get_post(post.post_id).status_code, 401)


# 사진 파일이 필요한 테스트 공통 준비
class BragTestBase(MediaTestCase, CommunityTestBase):
    # 업로드 API가 저장한 것과 같은 모양의 사진 (number가 다르면 다른 파일)
    def make_image(self, number=1, user=None, purpose="post"):
        user = user or self.user
        path = f"uploads/{purpose}/{user.id}/{number:032x}.png"
        if not default_storage.exists(path):
            default_storage.save(path, ContentFile(PNG))
        return path

    def make_images(self, count):
        paths = []
        for number in range(1, count + 1):
            paths.append(self.make_image(number))
        return paths

    def get_saved_paths(self, post_id):
        images = PostImage.objects.filter(post_id=post_id)
        return list(images.values_list("image_path", flat=True))


# 자랑 글에 연결할 완료 기록 고르기 (GET /posts/feed/completions/)
class LinkableCompletionTests(CommunityTestBase):
    def get_list(self):
        return self.client.get(reverse("linkable_completion_list"))

    def test_최근_7일의_내_기록만_최신순으로(self):
        old = self.make_completion()
        RecipeCompletion.objects.filter(pk=old.pk).update(
            created_at=timezone.now() - timedelta(days=7, minutes=1)
        )
        self.make_completion(self.other)
        first = self.make_completion(use_first_used_cnt=0)
        RecipeCompletion.objects.filter(pk=first.pk).update(
            created_at=timezone.now() - timedelta(days=6)
        )
        second = self.make_completion(use_first_used_cnt=2)

        response = self.get_list()

        self.assertEqual(response.status_code, 200)
        results = response.data["results"]
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["completion_id"], second.completion_id)
        self.assertEqual(results[0]["recipe_id"], self.recipe.recipe_id)
        self.assertEqual(results[0]["recipe_name"], "두부조림")
        self.assertEqual(results[0]["use_first_used_cnt"], 2)
        self.assertEqual(results[1]["completion_id"], first.completion_id)

    def test_기록이_없으면_빈_목록(self):
        self.assertEqual(self.get_list().data, {"results": []})

    def test_기록이_늘어도_쿼리_수는_같음(self):
        for _ in range(3):
            self.make_completion()
        with self.assertNumQueries(2):
            self.get_list()

    def test_비회원은_401(self):
        self.client.force_authenticate(user=None)
        self.assertEqual(self.get_list().status_code, 401)


class BragCreateTests(BragTestBase):
    def create(self, **changes):
        data = {"content": "두부조림 완성", "image_paths": [self.make_image()]}
        data.update(changes)
        return self.client.post(reverse("brag_create"), data, format="json")

    def assert_field_error(self, response, field):
        self.assertEqual(response.status_code, 400)
        self.assertIn(field, response.data["error"]["fields"])
        self.assertEqual(Post.objects.count(), 0)

    def test_작성하면_글과_사진을_저장하고_상세를_응답(self):
        paths = [self.make_image(2), self.make_image(1)]

        response = self.create(content="  두부조림 완성  ", image_paths=paths)

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["content"], "두부조림 완성")
        self.assertTrue(response.data["is_mine"])
        self.assertEqual(response.data["feed"]["feed_type"], "brag")
        self.assertIsNone(response.data["feed"]["completion_badge"])
        self.assertEqual(self.get_saved_paths(response.data["post_id"]), paths)

    def test_완료_기록을_연결하면_배지와_레시피가_붙음(self):
        completion = self.make_completion(use_first_used_cnt=2)

        response = self.create(completion_id=completion.completion_id)

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["feed"]["completion_badge"], {"use_first_used_cnt": 2})
        self.assertEqual(response.data["feed"]["recipe"]["recipe_id"], self.recipe.recipe_id)

    def test_완료_기록은_최근_7일까지만(self):
        completion = self.make_completion()
        completions = RecipeCompletion.objects.filter(pk=completion.pk)

        completions.update(created_at=timezone.now() - timedelta(days=7, minutes=1))
        self.assert_field_error(self.create(completion_id=completion.pk), "completion_id")

        completions.update(created_at=timezone.now() - timedelta(days=7) + timedelta(minutes=1))
        self.assertEqual(self.create(completion_id=completion.pk).status_code, 201)

    def test_남의_완료_기록과_없는_번호는_400(self):
        completion = self.make_completion(self.other)
        self.assert_field_error(self.create(completion_id=completion.pk), "completion_id")
        self.assert_field_error(self.create(completion_id=999999), "completion_id")

    def test_사진은_1장에서_5장(self):
        self.assert_field_error(self.create(image_paths=[]), "image_paths")
        self.assert_field_error(self.create(image_paths=self.make_images(6)), "image_paths")
        self.assertEqual(self.create(image_paths=self.make_images(5)).status_code, 201)

    def test_본문은_1자에서_2000자(self):
        for content in ["", "   \n ", "가" * 2001]:
            with self.subTest(length=len(content)):
                self.assert_field_error(self.create(content=content), "content")
        self.assertEqual(self.create(content="가" * 2000).status_code, 201)

    def test_필수_값이_없으면_400(self):
        response = self.client.post(reverse("brag_create"), {}, format="json")
        self.assertEqual(set(response.data["error"]["fields"]), {"content", "image_paths"})

    def test_내가_올린_게시글_사진이_아니면_400(self):
        default_storage.save("captures/secret.png", ContentFile(PNG))
        cases = {
            "남의 사진": self.make_image(1, user=self.other),
            "프로필 사진": self.make_image(1, purpose="profile"),
            "없는 파일": f"uploads/post/{self.user.id}/{'f' * 32}.png",
            "캡처 원본": "captures/secret.png",
            "바깥 주소": "https://example.com/a.png",
        }
        for name, path in cases.items():
            with self.subTest(name=name):
                self.assert_field_error(self.create(image_paths=[path]), "image_paths")

    def test_같은_사진을_두_번_보내면_400(self):
        path = self.make_image()
        self.assert_field_error(self.create(image_paths=[path, path]), "image_paths")

    def test_비회원은_401(self):
        self.client.force_authenticate(user=None)
        self.assertEqual(self.create().status_code, 401)


class PostUpdateTests(BragTestBase):
    def setUp(self):
        super().setUp()
        self.completion = self.make_completion()
        self.post = self.make_post(content="처음 글", completion=self.completion, images=0)
        self.old_paths = self.make_images(2)
        for order, path in enumerate(self.old_paths, start=1):
            PostImage.objects.create(post=self.post, image_path=path, sort_order=order)

    def update(self, data, post=None):
        post = post or self.post
        return self.client.patch(reverse("post_detail", args=[post.post_id]), data, format="json")

    def test_본문만_바꾸면_사진은_그대로(self):
        response = self.update({"content": "고친 글"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["content"], "고친 글")
        self.assertEqual(self.get_saved_paths(self.post.post_id), self.old_paths)

    def test_사진을_빼고_더하고_순서를_바꿈(self):
        paths = [self.make_image(3), self.old_paths[1]]
        response = self.update({"image_paths": paths})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["content"], "처음 글")
        self.assertEqual(self.get_saved_paths(self.post.post_id), paths)

    def test_이미_붙어_있는_사진은_파일이_없어도_남길_수_있음(self):
        default_storage.delete(self.old_paths[0])
        response = self.update({"image_paths": [self.old_paths[0]]})
        self.assertEqual(response.status_code, 200)

    def test_사진을_모두_빼거나_남의_사진을_넣으면_400이고_그대로(self):
        other_path = self.make_image(1, user=self.other)
        for paths in [[], [other_path], self.make_images(6)]:
            with self.subTest(count=len(paths)):
                response = self.update({"content": "고친 글", "image_paths": paths})
                self.assertEqual(response.status_code, 400)
        self.post.refresh_from_db()
        self.assertEqual(self.post.content, "처음 글")
        self.assertEqual(self.get_saved_paths(self.post.post_id), self.old_paths)

    def test_완료_기록은_바꿀_수_없음(self):
        other_completion = self.make_completion()
        self.update({"content": "고친 글", "completion_id": other_completion.pk})
        self.assertEqual(FeedDetail.objects.get(post=self.post).completion_id, self.completion.pk)

    def test_남의_글은_403(self):
        post = self.make_post(self.other, "이웃 글")
        self.assertEqual(self.update({"content": "바꿈"}, post).status_code, 403)
        post.refresh_from_db()
        self.assertEqual(post.content, "이웃 글")

    def test_삭제된_글은_404(self):
        Post.objects.filter(pk=self.post.pk).update(is_deleted=True)
        self.assertEqual(self.update({"content": "바꿈"}).status_code, 404)


class PostDeleteTests(CommunityTestBase):
    def delete(self, post):
        return self.client.delete(reverse("post_detail", args=[post.post_id]))

    def test_삭제하면_표시만_바꾸고_목록과_상세에서_빠짐(self):
        post = self.make_post()

        self.assertEqual(self.delete(post).status_code, 204)

        post.refresh_from_db()
        self.assertTrue(post.is_deleted)
        self.assertIsNotNone(post.deleted_at)
        self.assertEqual(post.images.count(), 1)
        self.assertEqual(self.client.get(reverse("feed_list")).data["results"], [])
        self.assertEqual(self.delete(post).status_code, 404)

    def test_남의_글은_403(self):
        post = self.make_post(self.other)
        self.assertEqual(self.delete(post).status_code, 403)
        post.refresh_from_db()
        self.assertFalse(post.is_deleted)


# 글에 붙이는 뱃지 태그 (SCR-03)
class BadgeTagTests(BragTestBase):
    def earn(self, code, user=None, **fields):
        return UserBadge.objects.create(
            user=user or self.user, badge=Badge.objects.get(code=code), **fields
        )

    def create(self, **changes):
        data = {"content": "두부조림 완성", "image_paths": [self.make_image()], **changes}
        return self.client.post(reverse("brag_create"), data, format="json")

    def tags(self, response):
        return [tag["code"] for tag in response.data["feed"]["badge_tags"]]

    def test_고른_뱃지와_글을_쓰며_받은_뱃지가_도감_순서로_붙음(self):
        self.earn("cook_10")
        self.earn("first_capture")
        response = self.create(badge_codes=["cook_10", "first_capture"])
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.tags(response), ["first_capture", "first_brag", "cook_10"])

        # 두 번째 글에는 자동으로 붙는 뱃지가 없음, 피드에도 같은 모양
        response = self.create(badge_codes=["cook_10"])
        self.assertEqual(self.tags(response), ["cook_10"])
        card = self.client.get("/api/v1/posts/feed/").data["results"][0]
        self.assertEqual(card["badge_tags"], [{"code": "cook_10", "name": "요리 10회"}])

    def test_받지_않은_뱃지나_남의_뱃지나_5개_초과는_400(self):
        self.earn("cook_10", self.other)
        codes = ["cook_30", "cook_50", "share_5", "first_capture", "first_cook", "use_first_10"]
        for code in codes:
            self.earn(code)
        for bad in (["cook_10"], ["없는뱃지"], codes):
            with self.subTest(bad=bad):
                response = self.create(badge_codes=bad)
                self.assertEqual(response.status_code, 400)
                self.assertIn("badge_codes", response.json()["error"]["fields"])

    def test_수정은_보냈을_때만_바뀜(self):
        self.earn("cook_10")
        self.earn("first_brag")
        post_id = self.create(badge_codes=["cook_10"]).data["post_id"]
        url = f"/api/v1/posts/{post_id}/"
        response = self.client.patch(url, {"content": "바꿈"}, format="json")
        self.assertEqual(self.tags(response), ["cook_10"])
        response = self.client.patch(url, {"badge_codes": ["first_brag"]}, format="json")
        self.assertEqual(self.tags(response), ["first_brag"])
        response = self.client.patch(url, {"badge_codes": []}, format="json")
        self.assertEqual(self.tags(response), [])

    # 여러 번 받은 뱃지는 최근 기록에 연결, 받은 기록이 지워지면(회수) 태그도 사라짐
    def test_회수하면_글에서도_사라짐(self):
        self.earn("first_brag")
        self.earn("weekly_use_first", week_start=date(2026, 12, 14))
        latest = self.earn("weekly_use_first", week_start=date(2026, 12, 21))
        post_id = self.create(badge_codes=["weekly_use_first"]).data["post_id"]
        latest.delete()
        self.assertEqual(self.tags(self.client.get(f"/api/v1/posts/{post_id}/")), [])

    def test_완료_기록_목록에_그_요리로_받은_뱃지(self):
        completion = self.make_completion()
        self.earn("use_many_at_once", completion=completion)
        [row] = self.client.get(reverse("linkable_completion_list")).data["results"]
        self.assertEqual(row["badge_codes"], ["use_many_at_once"])
