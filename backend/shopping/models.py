"""
장보기 메모 데이터 모델입니다. (REC-08)
"""

from django.conf import settings
from django.db import models


# 장보기 메모 (살 것 1개 = 행 1개)
class ShoppingMemo(models.Model):
    """
    사용자가 다음에 살 재료를 적어 둡니다. 산 것은 지우지 않고 is_done으로 표시합니다.

    - memo_id: 메모 식별자
    - user: 사용자 (DB 컬럼명: user_id)
    - group: 재료 그룹 (DB 컬럼명: group_id, 목록에 없는 물건을 직접 적었으면 NULL)
    - name: 화면에 보여 줄 이름 (그룹에 연결했으면 그룹명)
    - is_done: 샀는지 여부 (기본값: False)
    - done_at: 산 것으로 표시한 시각 (살 것이면 NULL)
    - created_at: 추가한 시각
    """

    # 필드 정의
    memo_id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="shopping_memos"
    )
    group = models.ForeignKey(
        "ingredients.IngredientGroup",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="shopping_memos",
    )
    name = models.CharField(max_length=50)
    is_done = models.BooleanField(default=False)
    done_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "shopping_memo"
        ordering = ["-memo_id"]
        constraints = [
            # 살 것에는 같은 이름이 하나만 (산 것은 여러 번 있을 수 있음)
            models.UniqueConstraint(
                fields=["user", "name"],
                condition=models.Q(is_done=False),
                name="uq_shopping_memo_todo_name",
            ),
        ]

    def __str__(self):
        return f"{self.user_id} · {self.name}"
