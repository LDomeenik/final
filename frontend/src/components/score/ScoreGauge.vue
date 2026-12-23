<!--
  이번 주 점수와 게이지 막대입니다. (SCR-02)
  레시피 화면의 챌린지 카드와 마이페이지의 점수 카드에서 같이 사용합니다.
  사용: <ScoreGauge :score="72" :gauge="72" :is-full="false" />
-->
<template>
  <div>
    <div class="d-flex align-items-baseline justify-content-between gap-2 mb-2">
      <span class="small text-body-secondary">{{ label }}</span>
      <span>
        <span v-if="isFull" class="small fw-bold text-primary me-2">목표 달성!</span>
        <strong class="fs-5">{{ score }}점</strong>
      </span>
    </div>
    <div
      class="progress"
      role="progressbar"
      :aria-label="label"
      :aria-valuenow="gauge"
      :aria-valuetext="`${score}점`"
      aria-valuemin="0"
      aria-valuemax="100"
    >
      <div class="progress-bar" :style="{ width: `${gauge}%` }"></div>
    </div>
  </div>
</template>

<script setup>
defineProps({
  score: { type: Number, required: true }, // 실제 점수 (100을 넘을 수 있음)
  gauge: { type: Number, required: true }, // 막대 길이 (0~100, 100점을 넘으면 꽉 찬 채로 점수만 오름)
  label: { type: String, default: '이번 주 점수' }, // 막대 위에 보이는 이름
  isFull: { type: Boolean, default: false },
})
</script>

<style scoped>
.progress {
  height: 10px;
}
</style>