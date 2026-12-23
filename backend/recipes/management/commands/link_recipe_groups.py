from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q

from ingredients.models import SEASONING_CATEGORY
from recipes.models import Recipe, RecipeIngredient
from recipes.services import build_group_map, update_recommendable

# 그룹 이름 → 그 그룹에 연결할 레시피 재료명 (글자가 정확히 같은 것만, 그룹 이름과 같은 것은 자동)
MATCH_NAMES = {
    "래디시": ["래디쉬", "레디쉬"],
    "두릅": ["두릎"],
    "죽순": ["삶은 죽순", "죽순통조림"],
    "감": ["홍시", "단감", "얼린 홍시", "냉동홍시"],
    "귤": ["감귤", "귤통조림"],
    "복숭아": ["천도복숭아", "황도"],
    "애호박": ["다진 애호박", "호박", "돼지호박", "돼지호박갈은것", "주키니호박", "쥬키니호박"],
    "느타리버섯": ["백일송이", "백일송이버섯", "백만송이버섯", "만가닥버섯"],
    "어린잎채소": ["새싹", "새싹채소", "각종 새싹"],
    "건과일": ["곶감", "감말랭이"],
    "대구": ["대구살"],
    "도미": ["도미살"],
    "소라": ["소라살"],
    "톳": ["톳나물"],
    "매생이": ["말린 매생이"],
    "조개": ["데친 꼬막살", "데친꼬막살"],
    "동태": ["명태", "명태포"],
    "황태": ["북어"],
    "햄": ["슬라이스햄", "슬라이스 햄", "통조림 햄", "햄다진것", "스팸", "리치캔"],
    "어묵": ["찐 어묵", "찰어묵"],
    "맛살": ["게맛살", "크래미", "크레미", "크래비"],
    "빵": ["바게트", "바케트", "바케트빵", "치아바타", "미니,버거빵"],
    "또띠아": ["또띠아8인치", "토르티야"],
    "소면": ["3가지색 소면"],
    "쌀국수": ["쌀국수가는것"],
    "도토리묵": ["건도토리묵"],
    "콩": [
        "검은콩",
        "불린 검은콩",
        "검정콩",
        "서리태",
        "노란콩",
        "대두",
        "메주콩",
        "강낭콩",
        "흰강낭콩",
        "렌틸콩",
        "병아리콩",
        "삶은 병아리콩",
        "불린 병아리콩",
        "통조림콩",
    ],
    "보리": ["찰보리", "보리쌀"],
    "귀리": ["오트밀"],
    "잡곡": ["오곡", "조", "좁쌀", "수수", "볶은수수", "율무", "볶은율무", "퀴노아"],
    "전분": ["녹말가루", "전분가루"],
    "민트": ["애플민트", "애플민트잎", "민트잎"],
    "돌나물": ["돈나물"],
    "머위": ["머윗대", "머위대"],
    "루꼴라": ["루콜라"],
    "곤드레": ["곤드레나물", "건곤드레", "건곤드레나물", "불린 곤드레나물"],
    "시래기": ["시래기불린것"],
    "그린빈": ["그린빈스"],
    "토란": ["알토란"],
    "산딸기": ["라즈베리", "복분자"],
    "시금치": ["포항초"],
    "꽁치": ["꽁치살"],
    "청어": ["과메기"],
    "우렁이": ["우렁", "논우렁"],
    "다슬기": ["다슬기살"],
    "멍게": ["멍게살"],
    "명란": ["명란젓"],
    "파래": ["물파래"],
    "디포리": ["뒤포리"],
    "가다랑어포": ["가쓰오부시", "가쯔오부시", "가츠오부시"],
    "김": ["김가루"],
    "장아찌": ["매실장아찌"],
    "우동면": ["우동"],
    "스파게티면": ["펜네", "파스타면", "펜넬파스타"],
    "시리얼": ["그라놀라"],
    "누룽지": ["누룽지가루"],
    "젤라틴": ["판젤라틴"],
    "한천": ["한천가루"],
    "팥앙금": ["통조림단팥"],
    "초콜릿": ["다크초콜릿", "화이트 초콜릿", "블랙초콜릿"],
    "코코아가루": [
        "무가당 코코아가루",
        "코코아",
        "무가당 코코아 파우더",
        "무가당 코코아가루①",
        "무가당 코코아가루②",
    ],
    "녹차가루": ["가루녹차"],
    "코코넛밀크": ["코코넛 밀크", "코코넛우유"],
    "올리브": ["블랙올리브", "절임 올리브"],
    "피클": ["할라피뇨", "할라피뇨 피클"],
    "쫄면": ["쫄면 사리"],
    "치즈": ["치즈가루"],
    "파마산치즈": ["그라나파다노치즈", "파르메산 치즈가루"],
    "생크림": ["무가당 휘핑크림"],
    "쌀가루": ["현미쌀가루"],
    "옥수수가루": ["옥수수가루플렌타가루"],
    "아몬드가루": ["아몬드 분말"],
    "녹두": ["거피녹두"],
    "베이킹파우더": ["베이킹 파우더", "저나트륨 베이킹 파우더"],
    "이스트": [
        "드라이이스트",
        "드라이 이스트",
        "인스턴트 드라이 이스트",
        "인스턴트 이스트",
        "생이스트",
    ],
    "들깨가루": ["들깻가루"],
    "후춧가루": ["흰후추", "흰후춧가루", "통후추"],
    "깨": ["깨소금"],
    "파슬리": ["파슬리가루", "파슬리다진것", "파슬리 다진것", "다진 파슬리"],
    "로즈마리": ["로즈메리", "건로즈메리"],
    "타임": ["건타임"],
    "계피가루": ["계피", "통계피"],
    "강황가루": ["울금가루"],
    "굴소스": ["굴 소스"],
    "액젓": ["까나리액젓", "멸치액젓"],
    "머스터드": ["머스타드", "홀그레인 머스터드"],
    "겨자": ["연겨자", "겨자가루"],
    "와사비": ["고추냉이"],
    "발사믹식초": ["발사믹 식초", "발사믹소스"],
    "대체당": ["알룰로스", "스테비아"],
    "와인": ["화이트와인", "레드와인"],
    "바질": ["바질가루"],
    "올리고당": ["조청", "요리당"],
    "잼": ["딸기잼"],
    "라임즙": ["라임주스"],
    "견과류": ["땅콩버터", "피넷버터"],
}

# 이미 다른 그룹에 연결된 재료 중, 따로 만든 그룹으로 옮길 것 (재료명 → 예전 그룹 이름)
MOVED_NAMES = {
    "물엿": "올리고당",
}


class Command(BaseCommand):
    """
    그룹이 비어 있거나 따로 만든 그룹으로 옮길 레시피 재료를 재료 그룹에 연결합니다. (LLM 호출 없음)

    - seed_reference로 그룹을 넣은 다음에 실행, 여러 번 실행해도 결과가 같음
    - 이미 연결된 재료(MOVED_NAMES 제외), 관리자가 고친 재료, 사용자가 쓴 레시피는 바꾸지 않음
    """

    help = "그룹이 비어 있는 공공 레시피 재료를 재료 그룹에 연결합니다."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="저장하지 않고 개수만 보여 줌")

    @transaction.atomic
    def handle(self, *args, **options):
        group_map = build_group_map()
        name_map = dict(group_map)
        for group_name, names in MATCH_NAMES.items():
            if group_name not in group_map:
                raise CommandError(
                    f"재료 그룹 {group_name}이(가) 없습니다. seed_reference를 먼저 실행하세요."
                )
            for name in names:
                name_map[name] = group_map[group_name]

        targets = Q(group__isnull=True)
        for name, old_group_name in MOVED_NAMES.items():
            targets |= Q(ingredient_name=name, group__group_name=old_group_name)

        items = RecipeIngredient.objects.filter(
            targets,
            match_source=RecipeIngredient.MatchSource.LLM,
            recipe__source=Recipe.Source.PUBLIC,
            ingredient_name__in=name_map,
        )
        counts = {}
        recipe_ids = set()
        for item in items:
            group = name_map[item.ingredient_name]
            item.group = group
            item.is_seasoning = group.category == SEASONING_CATEGORY
            item.save(update_fields=["group", "is_seasoning"])
            counts[group.group_name] = counts.get(group.group_name, 0) + 1
            recipe_ids.add(item.recipe_id)

        # 연결된 재료가 늘면 추천 후보로 돌아오는 레시피가 있음
        restored = 0
        for recipe in Recipe.objects.filter(pk__in=recipe_ids):
            before = recipe.is_recommendable
            if update_recommendable(recipe) and not before:
                restored += 1

        for group_name in sorted(counts):
            self.stdout.write(f"{group_name}: {counts[group_name]}줄")
        self.stdout.write(
            self.style.SUCCESS(
                f"재료 {sum(counts.values())}줄 연결 (레시피 {len(recipe_ids)}건), "
                f"추천 후보로 돌아온 레시피 {restored}건"
            )
        )
        if options["dry_run"]:
            transaction.set_rollback(True)
            self.stdout.write("--dry-run: 저장하지 않았습니다.")
