"""
장보기 메모(REC-08) 조회·저장 로직입니다.
"""

from django.db import IntegrityError, transaction
from django.utils import timezone

from common.exceptions import ConflictError
from ingredients.models import IngredientGroup
from inventory.services import get_recently_used_groups

from .models import ShoppingMemo

# "샀어요"에 보여 줄 최근 개수 (살 것은 전부)
DONE_LIMIT = 20


# 살 것 (나중에 추가한 것이 위)
def get_todo_memos(user):
    return ShoppingMemo.objects.filter(user=user, is_done=False)


# 산 것 (최근에 산 것이 위)
def get_done_memos(user):
    return ShoppingMemo.objects.filter(user=user, is_done=True).order_by("-done_at", "-memo_id")


# 다시 살 만한 재료 (최근 14일 안에 다 쓴 재료)
def get_rebuy_groups(user):
    """
    내 재료 화면의 빈 칩과 같은 목록에서, 아래 두 가지를 뺍니다.
    - 이미 살 것에 있는 재료
    - 다 쓴 뒤에 이미 산 재료 (아직 내 재료에 넣지 않았어도 다시 권하지 않게)

    - 반환: 최근에 다 쓴 순서의 재료 그룹 목록 (list[IngredientGroup])
    """

    memos = ShoppingMemo.objects.filter(user=user, group__isnull=False)
    todo_group_ids = set(memos.filter(is_done=False).values_list("group_id", flat=True))

    # 그룹마다 마지막으로 산 시각 (오래된 순으로 담아 마지막 값이 남음)
    last_done_at = dict(
        memos.filter(is_done=True).order_by("done_at").values_list("group_id", "done_at")
    )

    groups = []
    for group in get_recently_used_groups(user):
        if group.group_id in todo_group_ids:
            continue
        done_at = last_done_at.get(group.group_id)
        if done_at is not None and done_at > group.last_used_at:
            continue
        groups.append(group)
    return groups


# 살 것에 추가
def add_memo(user, group=None, name=""):
    """
    같은 이름이 이미 살 것에 있으면 새로 만들지 않고 그 메모를 돌려줍니다.
    직접 입력한 이름이 재료 그룹 이름과 같으면 그 그룹에 연결합니다. (검색으로 고른 것과 같아짐)

    - group: 재료 그룹 (직접 입력이면 None)
    - name: 직접 입력한 이름 (그룹을 골랐으면 사용하지 않음)
    - 반환: (메모, 새로 만들었는지 bool)
    """

    if group is None:
        group = IngredientGroup.objects.filter(group_name=name).first()
    if group is not None:
        name = group.group_name

    # 동시에 두 번 누르면 하나는 유니크 제약에서 막히고, get_or_create가 먼저 만든 행을 돌려줌
    return ShoppingMemo.objects.get_or_create(
        user=user, name=name, is_done=False, defaults={"group": group}
    )


# 샀음 표시·해제
def set_memo_done(memo, is_done):
    """
    이미 그 상태면 그대로 둡니다. (산 시각이 바뀌지 않게)
    해제할 때 같은 이름이 살 것에 있으면 409입니다.
    """

    if memo.is_done == is_done:
        return memo

    memo.is_done = is_done
    memo.done_at = timezone.now() if is_done else None
    try:
        # 제약에 걸려도 바깥 트랜잭션은 계속 쓸 수 있게 따로 묶음
        with transaction.atomic():
            memo.save(update_fields=["is_done", "done_at"])
    except IntegrityError:
        raise ConflictError("같은 재료가 이미 살 것에 있어요.") from None
    return memo
