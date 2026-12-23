<!--
  월~일 누적 점수 막대그래프입니다. (SCR-02)
  아직 오지 않은 날은 빈칸으로 두고, 오늘(값이 있는 마지막 날)은 진한 색으로 보여 줍니다.
  사용: <DailyScoreChart :daily="weekly.daily" />
-->
<template>
  <ol class="chart list-unstyled mb-0" aria-label="요일별 누적 점수">
    <li v-for="(day, index) in daily" :key="day.date" class="chart-day">
      <span class="chart-area">
        <template v-if="day.score !== null">
          <span class="small" :class="{ 'fw-bold': index === lastIndex }">{{ day.score }}</span>
          <span
            :class="['chart-bar', { 'is-last': index === lastIndex }]"
            :style="{ height: `${barHeight(day.score)}px` }"
          ></span>
        </template>
        <span v-else class="visually-hidden">아직 없음</span>
      </span>
      <span class="small text-body-secondary">{{ DAY_NAMES[index] }}</span>
    </li>
  </ol>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  daily: { type: Array, required: true }, // [{ date, score }] 월요일부터 7개
})

const DAY_NAMES = ['월', '화', '수', '목', '금', '토', '일']
const BAR_MAX = 88 // 가장 긴 막대 높이 (px)

// 막대 기준: 100점, 100점을 넘은 날이 있으면 그 점수 (막대가 칸을 넘지 않게)
const maxScore = computed(() => Math.max(100, ...props.daily.map((day) => day.score ?? 0)))

// 값이 있는 마지막 칸 (오늘, 집계 시간에는 일요일)
const lastIndex = computed(() => props.daily.findLastIndex((day) => day.score !== null))

function barHeight(score) {
  return Math.round((Math.max(score, 0) / maxScore.value) * BAR_MAX)
}
</script>

<style scoped>
.chart {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 8px;
}

.chart-day,
.chart-area {
  display: flex;
  flex-direction: column;
  align-items: center;
}

/* 숫자와 막대를 아래에 붙임 (막대 최대 높이 + 숫자 한 줄) */
.chart-area {
  justify-content: flex-end;
  width: 100%;
  height: 112px;
  margin-bottom: 4px;
  border-bottom: 1px solid var(--color-border);
}

.chart-bar {
  width: 100%;
  max-width: 32px;
  border-radius: var(--radius-sm) var(--radius-sm) 0 0;
  background: var(--color-avatar-bg);
}

.chart-bar.is-last {
  background: var(--color-primary);
}
</style>