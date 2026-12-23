<!--
  랭킹 화면입니다. (SCR-04, 로그인 필요)
  같은 시·군·구 회원의 주간 점수 순위와 내 순위를 보여 줍니다.
  보는 주와 지역은 주소(?week=last&region_code=30200)에 두어 새로고침해도 남습니다.
  오른쪽 "내 순위" 아래에는 내 뱃지와 진행을 보여 줍니다. (SCR-03)
-->
<template>
  <section>
    <h1 class="h4 fw-bolder mb-1">우리 동네 {{ weekName }} 랭킹</h1>
    <p class="small text-body-secondary mb-4">
      활동 지역이 같은 사용자끼리 {{ weekName }} 점수로 순위를 매겨요. 비공개 계정은 순위에 나오지
      않아요.
    </p>
    <p v-if="ranking?.is_settling" class="alert alert-warning" role="status">
      점수를 집계하는 중이에요. 월요일 오전 5시에 새 랭킹이 시작되고, 그때까지는 점수가 바뀌지
      않아요.
    </p>

    <div v-if="errorMessage" class="alert alert-danger" role="alert">
      <p class="mb-2">{{ errorMessage }}</p>
      <BaseButton variant="outline" size="sm" @click="load">다시 불러오기</BaseButton>
    </div>
    <p v-else-if="!ranking" class="text-body-secondary text-center py-5" role="status">
      랭킹을 불러오는 중이에요.
    </p>

    <div v-else class="layout">
      <!-- 순위표 -->
      <div>
        <!-- 활동 지역이 없는 사용자: 볼 지역을 직접 고름 -->
        <div v-if="ranking.my_status === 'no_region'" class="mb-3">
          <p class="small text-body-secondary mb-2">
            활동 지역이 없어요. 보고 싶은 지역을 골라 보세요.
          </p>
          <RegionSelect v-model="regionCode" />
        </div>

        <div class="door-head">
          <h2 class="mb-0">
            {{ regionName }}
            <span class="week">{{ ranking.week_start }} ~ {{ ranking.week_end }}</span>
          </h2>
          <BaseButton variant="outline" size="sm" @click="toggleWeek">
            {{ isLastWeek ? '이번 주 보기' : '지난주 보기' }}
          </BaseButton>
        </div>

        <!-- 냉장고 문: 앞의 세 명을 자석으로 붙인 메모로 보여 줌 -->
        <div class="door">
          <ol v-if="topRows.length > 0" class="memos list-unstyled mb-0">
            <li v-for="row in topRows" :key="row.user.id" class="memo">
              <span class="magnet">{{ row.rank }}<span class="visually-hidden">위</span></span>
              <UserAvatar :user="row.user" size="48px" />
              <RouterLink
                :to="{ name: 'user-profile', params: { id: row.user.id } }"
                class="memo-name text-body"
              >
                {{ row.user.nickname }}
              </RouterLink>
              <strong class="memo-score">{{ row.score }}점</strong>
              <span v-if="row.is_me" class="small">나예요</span>
            </li>
          </ol>
          <p v-else-if="ranking.region" class="memo memo-empty" role="status">
            <span class="magnet" aria-hidden="true"></span>
            {{ weekName }} 점수 기록이 있는 회원이 아직 없어요
          </p>
        </div>

        <!-- 나머지 순위 -->
        <ol v-if="otherRows.length > 0" class="list-unstyled mt-3 mb-0">
          <li
            v-for="row in otherRows"
            :key="row.user.id"
            :class="['ranking-row', { 'is-me': row.is_me }]"
          >
            <span class="ranking-rank fw-bold">
              {{ row.rank }}<span class="visually-hidden">위</span>
            </span>
            <UserAvatar :user="row.user" size="36px" />
            <span class="text-truncate">
              <RouterLink
                :to="{ name: 'user-profile', params: { id: row.user.id } }"
                class="text-body"
              >
                {{ row.user.nickname }}
              </RouterLink>
              <span v-if="row.is_me" class="small text-primary fw-bold ms-1">나</span>
            </span>
            <span class="fw-bold ms-auto text-nowrap">{{ row.score }}점</span>
          </li>
        </ol>
      </div>

      <!-- 내 순위, 내 뱃지 -->
      <div>
        <div class="my-rank">
          <h2 class="small fw-normal text-body-secondary mb-1">내 순위</h2>
          <template v-if="ranking.my_rank">
            <p class="mb-1">
              <span class="my-rank-number">{{ ranking.my_rank.rank }}위</span>
              <span class="small text-body-secondary ms-2">
                {{ ranking.participant_cnt }}명 중, {{ ranking.my_rank.score }}점
              </span>
            </p>
            <p class="small text-body-secondary mb-0">{{ nextRankMessage }}</p>
          </template>
          <p v-else class="mb-0">{{ notRankedMessage }}</p>
        </div>
        <MyBadges />
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { fetchRegionRanking } from '@/api/scores'
import MyBadges from '@/components/badge/MyBadges.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import RegionSelect from '@/components/common/RegionSelect.vue'
import UserAvatar from '@/components/profile/UserAvatar.vue'

// 순위에 없는 이유별 안내 (API의 my_status)
const NOT_RANKED_MESSAGE = {
  no_region: '활동 지역이 없어서 순위에 나오지 않아요.',
  other_region: '다른 지역을 보고 있어요.',
  private: '비공개 계정은 순위에 나오지 않아요.',
  no_score: '아직 이번 주 점수가 없어요. 요리를 완료하고 점수를 받으면 순위에 올라가요.',
}

const route = useRoute()
const router = useRouter()

const ranking = ref(null) // 서버 응답 (불러오는 중이면 null)
const errorMessage = ref('')

let requestId = 0 // 주·지역을 바꾸면 늘려서, 이전 요청의 늦은 응답을 버림

const isLastWeek = computed(() => route.query.week === 'last')
const weekName = computed(() => (isLastWeek.value ? '지난주' : '이번 주'))

// 활동 지역이 없는 사용자가 고른 지역 (시·도만 바꿔 값이 빈 동안은 보던 순위표를 그대로 둠)
const regionCode = computed({
  get: () => route.query.region_code ?? '',
  set: (value) => {
    if (value) router.push({ query: { ...route.query, region_code: value } })
  },
})

const regionName = computed(() => {
  const region = ranking.value.region
  return region ? `${region.sido_name} ${region.sigungu_name}` : '지역을 골라 주세요'
})

// 냉장고 문에 붙일 세 명과 그 아래 목록
const topRows = computed(() => ranking.value.results.slice(0, 3))
const otherRows = computed(() => ranking.value.results.slice(3))

const nextRankMessage = computed(() => {
  const { next_rank: nextRank, points_to_next: points } = ranking.value.my_rank
  if (nextRank === null) return isLastWeek.value ? '1위였어요!' : '지금 1위예요!'
  if (isLastWeek.value) return `${nextRank}위와 ${points}점 차이였어요`
  return `${nextRank}위까지 ${points}점 남았어요`
})

const notRankedMessage = computed(() => {
  const status = ranking.value.my_status
  if (status === 'no_score' && isLastWeek.value) return '지난주에는 점수 기록이 없었어요.'
  return NOT_RANKED_MESSAGE[status]
})

// 주소의 주·지역이 바뀔 때마다 다시 불러옴 (처음 열 때 포함)
watch(() => [route.query.week, route.query.region_code], load, { immediate: true })

async function load() {
  // 다른 화면으로 나갈 때도 주소가 바뀌므로 그때는 요청하지 않음
  if (route.name !== 'ranking') return

  requestId += 1
  const id = requestId
  ranking.value = null
  errorMessage.value = ''
  try {
    const data = await fetchRegionRanking({
      week: isLastWeek.value ? 'last' : 'this',
      region_code: route.query.region_code,
    })
    if (id === requestId) ranking.value = data
  } catch (error) {
    if (id === requestId) errorMessage.value = error.message
  }
}

function toggleWeek() {
  router.push({ query: { ...route.query, week: isLastWeek.value ? undefined : 'last' } })
}
</script>

<style scoped>
.layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 340px;
  align-items: start;
  gap: 48px;
}

/* 냉장고 문: 내 재료 화면의 냉장고와 같은 빨강 */
.door {
  position: relative;
  padding: 48px 28px;
  border-radius: 28px;
  /* 왼쪽 위에서 빛을 받는 문 */
  background:
    linear-gradient(135deg, rgb(255 255 255 / 16%), transparent 45%, rgb(90 10 0 / 16%)),
    var(--color-fridge);
  box-shadow:
    inset 0 2px 0 rgb(255 255 255 / 30%),
    inset 0 -5px 0 rgb(0 0 0 / 16%);
}

/* 손잡이 */
.door::after {
  position: absolute;
  top: 50%;
  right: 14px;
  width: 10px;
  height: 110px;
  border-radius: 5px;
  background: linear-gradient(90deg, #fff, #efe8e0 55%, #cfc4b8);
  box-shadow: 4px 6px 8px rgb(90 20 10 / 40%);
  content: '';
  transform: translateY(-50%);
}

.door-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
}

.week {
  display: block;
  margin-top: 2px;
  color: var(--color-text-muted);
  font-size: 14px;
  font-weight: 500;
  letter-spacing: 0;
}

.memos {
  display: flex;
  align-items: flex-start;
  justify-content: center;
  gap: 20px;
  padding-right: 20px; /* 손잡이 자리 */
}

/* 메모지: 순위마다 색과 기울기가 조금씩 다름 */
.memo {
  --paper: #ffe9a8;

  position: relative;
  display: flex;
  flex: 0 1 190px;
  flex-direction: column;
  align-items: center;
  min-width: 0;
  padding: 36px 12px 30px;
  text-align: center;
  transform: rotate(-2deg);
}

/* 종이: 위쪽은 자석에 눌려 붙고, 아래쪽은 문에서 들떠 오른쪽 모서리가 말려 올라감 */
.memo::before {
  position: absolute;
  z-index: -1;
  inset: 0;
  border-radius: 2px 2px 100% 3px / 2px 2px 22px 3px;
  background:
    radial-gradient(ellipse 44px 26px at 50% 6px, rgb(70 40 0 / 22%), transparent),
    linear-gradient(
      172deg,
      rgb(70 40 0 / 10%),
      transparent 26%,
      rgb(255 255 255 / 50%) 58%,
      transparent 78%,
      rgb(70 40 0 / 20%)
    ),
    var(--paper);
  box-shadow: 0 1px 2px rgb(70 10 0 / 35%);
  content: '';
}

/* 들뜬 아래쪽이 문에 떨어뜨리는 그림자 */
.memo::after {
  position: absolute;
  z-index: -2;
  right: -4px;
  bottom: -6px;
  left: 14px;
  height: 70%;
  background: rgb(70 10 0 / 55%);
  content: '';
  filter: blur(9px);
  transform: skewX(-4deg) rotate(2deg);
}

.memo:nth-child(2) {
  --paper: #fff;

  margin-top: 24px;
  transform: rotate(1.5deg);
}

.memo:nth-child(3) {
  --paper: #cfe6db;

  margin-top: 36px;
  transform: rotate(-1deg);
}

/* 순위 숫자가 적힌 동그란 자석 */
.magnet {
  position: absolute;
  top: -16px;
  left: 50%;
  display: grid;
  width: 36px;
  height: 36px;
  margin-left: -18px;
  border-radius: 50%;
  /* 볼록한 자석: 왼쪽 위가 밝고, 아래로 두께와 그림자가 보임 */
  background: radial-gradient(circle at 34% 26%, #8a837c, #3a3531 38%, #1d1a18 78%);
  box-shadow:
    inset 0 -2px 3px rgb(0 0 0 / 50%),
    0 2px 0 #0f0d0c,
    2px 7px 7px rgb(60 20 0 / 50%);
  color: #fff;
  font-weight: 700;
  place-items: center;
}

.memo-name {
  max-width: 100%;
  margin-top: 10px;
  font-weight: 600;
  line-height: 1.35;
  overflow-wrap: anywhere;
}

.memo-score {
  font-size: 24px;
}

.memo:first-child .memo-score {
  font-size: 32px;
}

.memo-empty {
  max-width: 260px;
  margin: 0 auto;
}

/* 순위 한 줄: 순위, 프로필 원, 닉네임, 점수 */
.ranking-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 12px;
  border-radius: var(--radius-md);
}

/* 내 줄 강조 */
.is-me {
  background: var(--color-primary-soft);
}

.ranking-rank {
  flex-shrink: 0;
  width: 28px;
}

.my-rank {
  margin-bottom: 40px;
}

.my-rank-number {
  font-size: 40px;
  font-weight: 700;
  letter-spacing: -0.02em;
  line-height: 1.2;
}

@media (max-width: 991.98px) {
  .layout {
    grid-template-columns: minmax(0, 1fr);
    gap: 40px;
  }
}

/* 휴대폰 너비: 1위는 위에 크게, 2위와 3위는 그 아래에 나란히 */
@media (max-width: 767.98px) {
  .door {
    padding: 36px 16px 32px;
    border-radius: 22px;
  }

  .door::after {
    display: none;
  }

  .memos {
    flex-wrap: wrap;
    gap: 32px 14px;
    padding-right: 0;
  }

  .memo {
    flex: 0 1 calc(50% - 7px);
  }

  .memo:first-child {
    flex: 0 0 72%;
    margin: 0 14%;
  }

  .memo:nth-child(2),
  .memo:nth-child(3) {
    margin-top: 0;
  }
}
</style>
