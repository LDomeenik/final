"""
게시글 상세(COM-04) 테스트입니다.
"""

from django.urls import reverse

from .models import Post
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
                    "recipe": {"recipe_id": self.recipe.recipe_id, "recipe_name": "두부조림"},
                },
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
