"""
댓글·답글(COM-07) 테스트입니다.
"""

from django.urls import reverse

from .models import Comment, Post, PostReaction
from .tests import CommunityTestBase


class CommentTestBase(CommunityTestBase):
    def setUp(self):
        super().setUp()
        self.post = self.make_post(self.other)

    def make_comment(self, author=None, content="댓글", parent=None, post=None, is_deleted=False):
        return Comment.objects.create(
            post=post or self.post,
            author=author or self.user,
            parent=parent,
            content=content,
            is_deleted=is_deleted,
        )

    def get_list_url(self, post=None):
        post = post or self.post
        return reverse("comment_list", args=[post.post_id])

    def get_detail_url(self, comment):
        return reverse("comment_detail", args=[comment.comment_id])


class CommentListTests(CommentTestBase):
    def test_댓글_아래에_답글이_오래된_순으로(self):
        first = self.make_comment(self.other, "첫 댓글")
        second = self.make_comment(content="둘째 댓글")
        reply = self.make_comment(content="첫 댓글의 답글", parent=first)
        later_reply = self.make_comment(self.other, "나중 답글", parent=first)

        response = self.client.get(self.get_list_url())

        self.assertEqual(response.status_code, 200)
        results = response.data["results"]
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["comment_id"], first.comment_id)
        self.assertEqual(results[0]["author"]["nickname"], "이웃")
        self.assertFalse(results[0]["is_mine"])
        self.assertEqual(results[0]["replies"][0]["comment_id"], reply.comment_id)
        self.assertEqual(results[0]["replies"][0]["parent_id"], first.comment_id)
        self.assertTrue(results[0]["replies"][0]["is_mine"])
        self.assertEqual(results[0]["replies"][1]["comment_id"], later_reply.comment_id)
        self.assertEqual(results[1]["comment_id"], second.comment_id)
        self.assertEqual(results[1]["replies"], [])

    def test_삭제된_댓글은_내용과_작성자를_숨기고_답글은_남김(self):
        parent = self.make_comment(content="비밀 내용", is_deleted=True)
        self.make_comment(self.other, "남은 답글", parent=parent)

        response = self.client.get(self.get_list_url())

        comment = response.data["results"][0]
        self.assertTrue(comment["is_deleted"])
        self.assertEqual(comment["content"], "삭제된 댓글입니다")
        self.assertIsNone(comment["author"])
        self.assertFalse(comment["is_mine"])
        self.assertEqual(comment["replies"][0]["content"], "남은 답글")
        self.assertNotContains(response, "비밀 내용")

    def test_댓글_수가_늘어도_쿼리_수는_같음(self):
        parent = self.make_comment()
        for _ in range(5):
            self.make_comment(self.other)
            self.make_comment(self.other, parent=parent)
        # 글, 사진, 뱃지 태그, 댓글
        with self.assertNumQueries(4):
            self.client.get(self.get_list_url())

    def test_삭제된_글은_404_비공개_글은_403(self):
        Post.objects.filter(pk=self.post.pk).update(is_deleted=True)
        self.assertEqual(self.client.get(self.get_list_url()).status_code, 404)
        private = self.make_post(self.private)
        self.assertEqual(self.client.get(self.get_list_url(private)).status_code, 403)

    def test_댓글_수는_답글까지_세고_삭제된_댓글은_뺌(self):
        parent = self.make_comment()
        self.make_comment(self.other, parent=parent)
        self.make_comment(is_deleted=True)
        # 반응과 함께 있어도 서로 곱해지지 않아야 함
        for user in [self.user, self.other, self.private]:
            PostReaction.objects.create(post=self.post, user=user)

        card = self.client.get(reverse("feed_list")).data["results"][0]
        self.assertEqual((card["comment_cnt"], card["like_cnt"]), (2, 3))
        detail = self.client.get(reverse("post_detail", args=[self.post.post_id])).data
        self.assertEqual((detail["comment_cnt"], detail["reaction_cnt"]), (2, 3))


class CommentCreateTests(CommentTestBase):
    def create(self, post=None, **data):
        return self.client.post(self.get_list_url(post), data, format="json")

    def test_댓글과_답글을_작성(self):
        response = self.create(content="  맛있겠어요  ")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["content"], "맛있겠어요")
        self.assertIsNone(response.data["parent_id"])
        self.assertTrue(response.data["is_mine"])

        parent_id = response.data["comment_id"]
        response = self.create(content="답글", parent_id=parent_id)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["parent_id"], parent_id)

    def test_내용은_1자에서_500자(self):
        for content in ["", "  ", "가" * 501]:
            with self.subTest(length=len(content)):
                response = self.create(content=content)
                self.assertEqual(response.status_code, 400)
                self.assertIn("content", response.data["error"]["fields"])
        self.assertEqual(self.create(content="가" * 500).status_code, 201)
        self.assertEqual(self.create(content="가").status_code, 201)

    def test_답글을_달_수_없는_댓글이면_400(self):
        parent = self.make_comment()
        reply = self.make_comment(parent=parent)
        deleted = self.make_comment(is_deleted=True)
        other_post_comment = self.make_comment(post=self.make_post())
        cases = {
            "답글의 답글": reply.comment_id,
            "삭제된 댓글": deleted.comment_id,
            "다른 글의 댓글": other_post_comment.comment_id,
            "없는 댓글": 999999,
        }
        before = Comment.objects.count()
        for name, parent_id in cases.items():
            with self.subTest(name=name):
                response = self.create(content="답글", parent_id=parent_id)
                self.assertEqual(response.status_code, 400)
                self.assertIn("parent_id", response.data["error"]["fields"])
        self.assertEqual(Comment.objects.count(), before)

    def test_삭제된_글은_409(self):
        Post.objects.filter(pk=self.post.pk).update(is_deleted=True)
        response = self.create(content="댓글")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["error"]["code"], "conflict")

    def test_비공개_글은_403_없는_글은_404(self):
        self.assertEqual(self.create(self.make_post(self.private), content="댓글").status_code, 403)
        url = reverse("comment_list", args=[999999])
        self.assertEqual(self.client.post(url, {"content": "댓글"}).status_code, 404)

    def test_비회원은_401(self):
        self.client.force_authenticate(user=None)
        self.assertEqual(self.create(content="댓글").status_code, 401)


class CommentUpdateDeleteTests(CommentTestBase):
    def update(self, comment, content="고친 댓글"):
        return self.client.patch(self.get_detail_url(comment), {"content": content}, format="json")

    def test_내_댓글을_수정(self):
        comment = self.make_comment()
        response = self.update(comment)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["content"], "고친 댓글")
        comment.refresh_from_db()
        self.assertEqual(comment.content, "고친 댓글")

    def test_수정도_1자에서_500자(self):
        comment = self.make_comment()
        self.assertEqual(self.update(comment, "").status_code, 400)
        self.assertEqual(self.update(comment, "가" * 501).status_code, 400)
        self.assertEqual(self.client.patch(self.get_detail_url(comment), {}).status_code, 400)

    def test_삭제하면_표시만_바꾸고_답글은_남김(self):
        comment = self.make_comment()
        reply = self.make_comment(self.other, parent=comment)

        self.assertEqual(self.client.delete(self.get_detail_url(comment)).status_code, 204)

        comment.refresh_from_db()
        self.assertTrue(comment.is_deleted)
        self.assertEqual(comment.content, "댓글")
        self.assertTrue(Comment.objects.filter(pk=reply.pk, is_deleted=False).exists())

    def test_남의_댓글은_403_글_작성자도_마찬가지(self):
        comment = self.make_comment()
        self.client.force_authenticate(user=self.other)
        self.assertEqual(self.update(comment).status_code, 403)
        self.assertEqual(self.client.delete(self.get_detail_url(comment)).status_code, 403)
        comment.refresh_from_db()
        self.assertEqual((comment.content, comment.is_deleted), ("댓글", False))

    def test_삭제된_댓글은_404(self):
        comment = self.make_comment(is_deleted=True)
        self.assertEqual(self.update(comment).status_code, 404)
        self.assertEqual(self.client.delete(self.get_detail_url(comment)).status_code, 404)

    def test_삭제된_글의_댓글은_수정은_409_삭제는_가능(self):
        comment = self.make_comment()
        Post.objects.filter(pk=self.post.pk).update(is_deleted=True)
        self.assertEqual(self.update(comment).status_code, 409)
        self.assertEqual(self.client.delete(self.get_detail_url(comment)).status_code, 204)
