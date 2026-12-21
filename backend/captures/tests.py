"""
캡처 인식(INV-01) 테스트입니다.
"""

from django.test import SimpleTestCase

from .services import normalize_product_name


# 상품명 다듬기 (상품명 끝의 개수 떼기, 띄어쓰기 정리)
class NormalizeProductNameTests(SimpleTestCase):
    def check(self, cases):
        for raw, expected in cases:
            with self.subTest(raw=raw):
                self.assertEqual(normalize_product_name(raw), expected)

    def test_끝의_개수를_뗌(self):
        self.check(
            [
                ("곰곰 신선한 대란, 10구, 1개", "곰곰 신선한 대란, 10구"),
                ("상하목장 유기농인증 우유, 750ml, 2개", "상하목장 유기농인증 우유, 750ml"),
                ("못난이 한입 삼겹살 (냉동), 800g, 1팩", "못난이 한입 삼겹살 (냉동), 800g"),
                ("삼양 임꺽정 떡갈비 1.2kg - 2개", "삼양 임꺽정 떡갈비 1.2kg"),
            ]
        )

    def test_끝의_개수가_여러_번이면_모두_뗌(self):
        self.check(
            [
                ("국내산 세척 무, 1개입, 1개", "국내산 세척 무"),
                ("무연골 대패 삼겹살 (냉동), 1kg, 1개입", "무연골 대패 삼겹살 (냉동), 1kg"),
            ]
        )

    def test_개수가_아니거나_구분자가_없으면_그대로(self):
        names = [
            "[KF365] 무 1통",
            "[KF365] GAP 밀양 깻잎 3속",
            "[호정가] 왕찹쌀약과 (대) 10개입",  # 쉼표 없이 붙은 개수는 상품 구성
            "아이얌 알이 꽉찬 순찐밤, 2개, 밤, 50g",  # 끝이 개수가 아님
            "[쉬크] 인튜이션 (제모기+날 4개입)_민트",
        ]
        self.check([(name, name) for name in names])

    def test_띄어쓰기를_한_칸으로(self):
        self.check(
            [
                ("  [KF365]  흙대파   1단 1kg ", "[KF365] 흙대파 1단 1kg"),
                ("국내산 양파 ,  300g ,  3개", "국내산 양파 , 300g"),
            ]
        )

    def test_모두_개수면_원문을_남김(self):
        # 다 떼고 나면 비는 경우: 비교 값이 빈 글자가 되지 않게
        self.check([("1개", "1개")])
