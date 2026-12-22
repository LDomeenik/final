from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken


# 모든 기기에서 로그아웃 (발급된 refresh를 전부 블랙리스트에 등록)
# 이미 받은 access는 만료될 때까지(최대 30분) 쓸 수 있음
def blacklist_all_tokens(user):
    blacklisted = []
    for token in OutstandingToken.objects.filter(user=user):
        blacklisted.append(BlacklistedToken(token=token))
    BlacklistedToken.objects.bulk_create(blacklisted, ignore_conflicts=True)
