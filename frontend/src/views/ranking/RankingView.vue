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

    <div v-else class="row g-3 align-items-start">
      <!-- 순위표 -->
      <div class="col-lg-8">
        <div class="card">
          <div class="card-body p-4">
            <div class="d-flex align-items-center justify-content-between gap-2 mb-3">
              <h2 class="h6 fw-bold mb-0">
                {{ regionName }}
                <span class="small fw-normal text-body-secondary ms-1">
                  {{ ranking.week_start }} ~ {{ ranking.week_end }}
                </span>
              </h2>
              <BaseButton variant="outline" size="sm" @click="toggleWeek">
                {{ isLastWeek ? '이번 주 보기' : '지난주 보기' }}
              </BaseButton>
            </div>

            <!-- 활동 지역이 없는 사용자: 볼 지역을 직접 고름 -->
            <div v-if="ranking.my_status === 'no_region'" class="mb-3">
              <p class="small text-body-secondary mb-2">
                활동 지역이 없어요. 보고 싶은 지역을 골라 보세요.
              </p>
              <RegionSelect v-model="regionCode" />
            </div>

            <ol v-if="ranking.results.length > 0" class="list-unstyled mb-0">
              <li
                v-for="row in ranking.results"
                :key="row.user.id"
                :class="['ranking-row', { 'is-me': row.is_me }]"
              >
                <span class="ranking-rank fw-bold">
                  {{ row.rank }}<span class="visually-hidden">위</span>
                </span>
                <UserAvatar :user="row.user" size="32px" />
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
            <p
              v-else-if="ranking.region"
              class="text-body-secondary text-center py-5 mb-0"
              role="status"
            >
              {{ weekName }} 점수 기록이 있는 회원이 아직 없어요
            </p>
          </div>
        </div>
      </div>

      <!-- 내 순위, 내 뱃지 -->
      <div class="col-lg-4">
        <div class="card mb-3">
          <div class="card-body p-4">
            <h2 class="small fw-normal text-body-secondary mb-2">내 순위</h2>
            <template v-if="ranking.my_rank">
              <p class="mb-1">
                <span class="fs-3 fw-bolder">{{ ranking.my_rank.rank }}위</span>
                <span class="small text-body-secondary ms-2">
                  / {{ ranking.participant_cnt }}명 · {{ ranking.my_rank.score }}점
                </span>
              </p>
              <p class="small text-body-secondary mb-0">{{ nextRankMessage }}</p>
            </template>
            <p v-else class="mb-0">{{ notRankedMessage }}</p>
          </div>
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
/* 순위 한 줄: 순위 · 프로필 원 · 닉네임 · 점수 */
.ranking-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 8px;
  border-top: 1px solid var(--color-border);
}

/* 내 줄 강조 */
.is-me {
  background: var(--color-primary-soft);
  border-radius: var(--radius-md);
}

.ranking-rank {
  flex-shrink: 0;
  width: 28px;
}
</style>
