<!--
  내 재료 화면 위쪽의 탭입니다. (내 재료 / 장보기)
  장보기 옆에는 살 것의 개수를 보여 줍니다. (REC-08)
-->
<template>
  <nav class="tabs" aria-label="내 재료 메뉴">
    <RouterLink
      v-for="tab in tabs"
      :key="tab.name"
      :to="{ name: tab.name }"
      :class="['tab', { active: route.name === tab.name }]"
      :aria-current="route.name === tab.name ? 'page' : undefined"
    >
      {{ tab.label }}
    </RouterLink>
  </nav>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'

import { useShoppingStore } from '@/stores/shopping'

const route = useRoute()
const shopping = useShoppingStore()

// 장보기 화면은 스스로 불러오므로, 내 재료 화면에서만 개수를 받음 (실패하면 개수 없이 보여 줌)
if (route.name === 'fridge') shopping.load().catch(() => {})

const tabs = computed(() => {
  const count = shopping.data?.todo.length ?? 0
  return [
    { name: 'fridge', label: '내 재료' },
    { name: 'shopping', label: count > 0 ? `장보기 ${count}` : '장보기' },
  ]
})
</script>

<style scoped>
/* 회색 바탕 안에서 고른 탭만 흰색 */
.tabs {
  display: inline-flex;
  margin-bottom: 24px;
  padding: 4px;
  border-radius: 12px;
  background: var(--color-surface-muted);
}

.tab {
  padding: 8px 18px;
  border-radius: 9px;
  color: var(--color-text-muted);
  font-weight: 600;
  text-align: center;
}

.tab.active {
  background: var(--color-surface);
  box-shadow: 0 1px 2px rgb(37 34 30 / 12%);
  color: var(--color-text);
}

@media (max-width: 767.98px) {
  .tabs {
    display: flex;
    margin-bottom: 20px;
  }

  .tab {
    flex: 1;
    padding: 10px 0;
  }
}
</style>
