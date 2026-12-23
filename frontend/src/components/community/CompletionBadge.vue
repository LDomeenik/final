<!--
  요리 완료 기록을 연결한 글에 붙는 표시입니다.
  - 소진 표시: "먼저 쓸 재료 2개 소진" (소진한 재료가 0개면 그리지 않음)
  - 그 요리로 받은 레시피 뱃지: 그림과 이름 (SCR-03)
  연결된 기록이 없으면 아무것도 그리지 않습니다.
-->
<template>
  <div v-if="hasContent" class="d-flex flex-wrap align-items-center gap-1">
    <span v-if="badge.use_first_used_cnt > 0" class="completion-badge badge rounded-pill">
      먼저 쓸 재료 {{ badge.use_first_used_cnt }}개 소진
    </span>
    <span
      v-for="earned in badge.badges"
      :key="earned.code"
      class="earned-badge badge rounded-pill d-inline-flex align-items-center gap-1"
    >
      <BadgeIcon :icon="earned.icon" size="18px" />
      <span class="visually-hidden">받은 뱃지:</span>
      {{ earned.name }}
    </span>
  </div>
</template>

<script setup>
import { computed } from 'vue'

import BadgeIcon from '@/components/badge/BadgeIcon.vue'

const props = defineProps({
  // API의 completion_badge ({ use_first_used_cnt, badges: [{ code, name, icon }] } 또는 null)
  badge: { type: Object, default: null },
})

const hasContent = computed(
  () => props.badge && (props.badge.use_first_used_cnt > 0 || props.badge.badges.length > 0),
)
</script>

<style scoped>
.completion-badge {
  background: var(--color-primary-soft);
  color: var(--color-primary-dark);
}

.earned-badge {
  padding: 3px 9px 3px 4px;
  background: var(--color-surface-muted);
  color: var(--color-text);
}
</style>
