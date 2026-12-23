<!--
  레시피 화면 위쪽의 "이번 주 챌린지" 카드입니다. (SCR-02, 로그인한 사용자에게만)
  이번 주 요리한 날(N/4일)과 이번 주 점수를 보여 주고, 누르면 마이페이지로 이동합니다.
  레시피 목록이 이 화면의 중심이라, 불러오지 못하면 안내 없이 카드만 숨깁니다.
-->
<template>
  <RouterLink v-if="weekly" :to="{ name: 'mypage' }" class="challenge d-block text-body">
    <div>
      <div class="row g-4">
        <div class="col-md-6">
          <div class="d-flex align-items-baseline justify-content-between gap-2 mb-2">
            <span>
              <span class="small text-body-secondary d-block">{{ weekName }} 챌린지</span>
              <strong>요리한 날 {{ weekly.challenge.target_days }}일 채우기</strong>
            </span>
            <span class="small text-body-secondary">{{ challengeText }}</span>
          </div>
          <div
            class="progress"
            role="progressbar"
            :aria-label="`${weekName} 요리한 날`"
            :aria-valuenow="cookedDays"
            :aria-valuetext="challengeText"
            aria-valuemin="0"
            :aria-valuemax="weekly.challenge.target_days"
          >
            <div class="progress-bar" :style="{ width: `${challengePercent}%` }"></div>
          </div>
        </div>
        <ScoreGauge
          class="col-md-6 d-flex flex-column justify-content-end"
          :score="weekly.current_score"
          :gauge="weekly.gauge"
          :is-full="weekly.is_full"
          :label="`${weekName} 점수`"
        />
      </div>
    </div>
  </RouterLink>
</template>

<script setup>
import { computed, ref } from 'vue'

import { fetchWeeklyScore } from '@/api/scores'

import ScoreGauge from './ScoreGauge.vue'

const weekly = ref(null) // 서버 응답 (불러오는 중이거나 실패하면 null)

load()

async function load() {
  try {
    weekly.value = await fetchWeeklyScore()
  } catch {
    // 카드를 그리지 않음 (점수는 마이페이지에서 다시 볼 수 있음)
  }
}

// 월요일 0시~5시에는 서버가 지난주를 보내므로 이름도 맞춤
const weekName = computed(() => (weekly.value.is_settling ? '지난주' : '이번 주'))

// 요리한 날은 7일까지 나올 수 있어 목표에서 멈춤
const cookedDays = computed(() =>
  Math.min(weekly.value.challenge.cooked_days, weekly.value.challenge.target_days),
)

const challengePercent = computed(() =>
  Math.round((cookedDays.value / weekly.value.challenge.target_days) * 100),
)

const challengeText = computed(() => {
  const { cooked_days: days, target_days: target } = weekly.value.challenge
  if (days >= target) return `${days}일 완료, 목표 달성!`
  if (weekly.value.is_settling) return `${days}일 완료`
  return `${days}일 완료, ${target - days}일 남았어요`
})
</script>

<style scoped>
.progress {
  height: 10px;
}

.challenge {
  margin-bottom: 32px;
  padding: 20px 24px;
  border-radius: var(--radius-xl);
  background: var(--bs-tertiary-bg);
}

@media (hover: hover) {
  .challenge:hover {
    background: var(--color-surface-muted);
  }
}

@media (max-width: 767.98px) {
  .challenge {
    margin-bottom: 24px;
    padding: 16px 18px;
  }
}
</style>
