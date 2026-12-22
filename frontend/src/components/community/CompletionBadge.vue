<!--
  요리 완료 기록을 연결한 글의 소진 배지입니다. (예: "먼저 쓸 재료 2개 소진")
  연결된 기록이 없거나 소진한 재료가 0개면 그리지 않습니다.
-->
<template>
  <span v-if="badge && badge.use_first_used_cnt > 0" class="completion-badge badge rounded-pill">
    먼저 쓸 재료 {{ badge.use_first_used_cnt }}개 소진
  </span>
</template>

<script setup>
defineProps({
  // API의 completion_badge ({ use_first_used_cnt } 또는 null)
  badge: { type: Object, default: null },
})
</script>

<style scoped>
.completion-badge {
  background: var(--color-primary-soft);
  color: var(--color-primary-dark);
}
</style>
