<!--
  월~일 누적 점수 막대그래프입니다. (SCR-02)
  요일마다 놓인 관에 점수만큼 액체가 차오르고, 수면은 몇 번 출렁이다 멈춥니다.
  아직 오지 않은 날은 빈 관으로 두고, 오늘(값이 있는 마지막 날)은 진한 색으로 보여 줍니다.
  사용: <DailyScoreChart :daily="weekly.daily" />
-->
<template>
  <ol class="chart list-unstyled mb-0" aria-label="요일별 누적 점수">
    <li v-for="(day, index) in daily" :key="day.date" class="chart-day">
      <span class="chart-area">
        <template v-if="day.score !== null">
          <span class="small" :class="{ 'fw-bold': index === lastIndex }">{{ day.score }}</span>
        </template>
        <span v-else class="visually-hidden">아직 없음</span>
        <span class="chart-tube">
          <span
            v-if="day.score > 0"
            :class="['chart-liquid', { 'is-last': index === lastIndex }]"
            :style="{ height: `${barHeight(day.score)}%`, animationDelay: `${index * 70}ms` }"
          ></span>
        </span>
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
const LIQUID_MAX = 92 // 가장 많이 찼을 때의 높이 (%, 나머지는 물결 자리)

// 기준: 100점, 100점을 넘은 날이 있으면 그 점수 (액체가 관을 넘지 않게)
const maxScore = computed(() => Math.max(100, ...props.daily.map((day) => day.score ?? 0)))

// 값이 있는 마지막 칸 (오늘, 집계 시간에는 일요일)
const lastIndex = computed(() => props.daily.findLastIndex((day) => day.score !== null))

function barHeight(score) {
  return Math.round((Math.max(score, 0) / maxScore.value) * LIQUID_MAX)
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

/* 숫자는 관 위에, 관은 아래에 붙임 */
.chart-area {
  justify-content: flex-end;
  gap: 4px;
  width: 100%;
  height: 132px;
  margin-bottom: 6px;
}

/* 액체가 담기는 관 */
.chart-tube {
  position: relative;
  overflow: hidden;
  width: 100%;
  max-width: 32px;
  height: 104px;
  border-radius: 16px;
  background: var(--color-tube);
}

/* 관 안쪽 그림자와 유리 빛: 액체 위에 겹침 */
.chart-tube::after {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  box-shadow:
    var(--groove),
    inset 5px 0 4px -3px rgb(255 255 255 / 55%);
  content: '';
}

.chart-liquid {
  position: absolute;
  right: 0;
  bottom: 0;
  left: 0;
  background: var(--color-liquid);
  animation: liquid-up 1s var(--ease-spring) backwards;
}

/* 수면: 물결 한 칸(32px)을 옆으로 흘려 출렁이게 함 */
.chart-liquid::before {
  position: absolute;
  bottom: calc(100% - 1px);
  left: 0;
  width: 96px;
  height: 6px;
  background: inherit;
  mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 6'%3E%3Cpath d='M0 3Q8-2 16 3T32 3V6H0Z'/%3E%3C/svg%3E")
    0 0 / 32px 6px repeat-x;
  content: '';
  animation: liquid-wave 1s linear 3;
}

/* 오늘 */
.chart-liquid.is-last {
  background: var(--color-primary);
}

/* 튀어 오를 때 바닥이 뜨지 않게 아래를 같은 색으로 메움 */
.chart-liquid::after {
  position: absolute;
  top: calc(100% - 1px);
  right: 0;
  left: 0;
  height: 20px;
  background: inherit;
  content: '';
}

@keyframes liquid-up {
  from {
    transform: translateY(calc(100% + 6px));
  }
}

@keyframes liquid-wave {
  to {
    transform: translateX(-32px);
  }
}
</style>
