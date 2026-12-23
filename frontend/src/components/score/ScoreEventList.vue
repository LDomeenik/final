<!--
  점수 기록 목록입니다. (SCR-02)
  마이페이지의 최근 기록 5개와 점수 내역 화면에서 같이 사용합니다.
  사용: <ScoreEventList :events="weekly.recent_events" />
-->
<template>
  <ul class="list-unstyled mb-0">
    <li v-for="event in events" :key="event.score_event_id" class="event-row">
      <span class="flex-grow-1">
        <span class="d-block text-break">{{ event.reason }}</span>
        <time class="small text-body-secondary" :datetime="event.created_at">
          {{ formatDateTime(event.created_at) }}
        </time>
      </span>
      <strong :class="['text-nowrap', event.delta > 0 ? 'text-primary' : 'text-body-secondary']">
        {{ event.delta > 0 ? '+' : '' }}{{ event.delta }}점
      </strong>
    </li>
  </ul>
</template>

<script setup>
import { formatDateTime } from '@/utils/format'

defineProps({
  events: { type: Array, required: true }, // [{ score_event_id, delta, reason, created_at }]
})
</script>

<style scoped>
.event-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 0;
}

.event-row + .event-row {
  border-top: 1px solid var(--color-border);
}
</style>