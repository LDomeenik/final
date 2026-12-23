<!--
  마이페이지의 "이번 주 점수" 카드입니다. (SCR-02)
  점수 게이지, 요일별 누적 점수, 최근 점수 기록 5개를 보여 줍니다. 전체 기록은 점수 내역 화면에 있습니다.
-->
<template>
  <div class="card mb-4">
    <div class="card-body p-4">
      <div class="d-flex align-items-center justify-content-between gap-2 mb-3">
        <h2 class="h5 fw-bolder mb-0">
          {{ title }}
        </h2>
        <BaseButton variant="outline" size="sm" :to="{ name: 'score-history' }">
          점수 내역
        </BaseButton>
      </div>

      <div v-if="errorMessage" role="alert">
        <p class="small mb-2">{{ errorMessage }}</p>
        <BaseButton variant="outline" size="sm" @click="load">다시 불러오기</BaseButton>
      </div>
      <p v-else-if="!weekly" class="small text-body-secondary mb-0" role="status">
        점수를 불러오는 중이에요.
      </p>

      <template v-else>
        <p v-if="weekly.is_settling" class="small text-body-secondary" role="status">
          점수를 집계하는 중이에요. 월요일 오전 5시에 새 주가 시작돼요.
        </p>
        <ScoreGauge
          class="mb-4"
          :score="weekly.current_score"
          :gauge="weekly.gauge"
          :is-full="weekly.is_full"
          label="점수"
        />

        <h3 class="small fw-normal text-body-secondary mb-2">요일별 누적 점수</h3>
        <DailyScoreChart class="mb-4" :daily="weekly.daily" />

        <h3 class="small fw-normal text-body-secondary mb-1">최근 점수</h3>
        <ScoreEventList v-if="weekly.recent_events.length > 0" :events="weekly.recent_events" />
        <p v-else class="small mb-0">
          아직 점수 기록이 없어요. 요리를 완료하고 다 쓴 재료를 체크하면 점수를 받아요.
        </p>
      </template>
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'

import { fetchWeeklyScore } from '@/api/scores'
import BaseButton from '@/components/common/BaseButton.vue'

import DailyScoreChart from './DailyScoreChart.vue'
import ScoreEventList from './ScoreEventList.vue'
import ScoreGauge from './ScoreGauge.vue'

const weekly = ref(null) // 서버 응답 (불러오는 중이면 null)
const errorMessage = ref('')

// 월요일 0시~5시에는 서버가 지난주를 보내므로 이름도 맞춤
const title = computed(() => (weekly.value?.is_settling ? '지난주 점수' : '이번 주 점수'))

load()

async function load() {
  errorMessage.value = ''
  try {
    weekly.value = await fetchWeeklyScore()
  } catch (error) {
    errorMessage.value = error.message
  }
}
</script>