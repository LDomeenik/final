<!--
  소비기한 배지입니다. (예: D-2, 8일, 지남, 확인)
  expiry 객체를 받아 글자와 색을 정합니다. 규칙은 utils/expiry.js, 모양과 색은 이 파일에서 정합니다.
  size로 크기(sm: 냉장고 그림·상세 정보, md: 목록)를 고릅니다.
-->
<template>
  <span :class="['expiry-badge', `expiry-badge--${size}`, `expiry-badge--${badge.type}`]">
    {{ badge.text }}
  </span>
</template>

<script setup>
import { computed } from 'vue'

import { getExpiryBadge } from '@/utils/expiry'

const props = defineProps({
  // 소비기한 객체 { days_left, status, ... } (재고 응답의 expiry)
  expiry: {
    type: Object,
    required: true,
  },
  // 크기: sm(작게, 11px) | md(보통, 12px)
  size: {
    type: String,
    default: 'md',
  },
})

// 배지 글자와 종류 { text, type }
const badge = computed(() => getExpiryBadge(props.expiry))
</script>

<style scoped>
/* 공통 모양 */
.expiry-badge {
  display: inline-block;
  border-radius: var(--radius-sm);
  font-weight: 700;
  white-space: nowrap;
}

/* 크기 */
.expiry-badge--sm {
  padding: 1px 6px;
  font-size: 11px;
}

.expiry-badge--md {
  padding: 3px 8px;
  font-size: 12px;
}

/* 색: getExpiryBadge의 type 값과 이름을 맞춤 */
.expiry-badge--ok {
  background: var(--color-surface-muted); /* 여유 (4일 이상) */
  color: var(--color-text-muted);
}

.expiry-badge--expiring {
  background: var(--color-warning-bg); /* 임박 (0~3일) */
  color: var(--color-warning-text);
}

.expiry-badge--expired {
  background: var(--color-warning); /* 지남·확인 필요 */
  color: var(--color-surface); /* 흰 글자 */
}
</style>
