<!--
  내 재료 화면 위쪽의 탭입니다. (내 재료 / 장보기)
  장보기 옆에는 살 것의 개수를 보여 줍니다. (REC-08)
-->
<template>
  <ul class="nav nav-underline mb-4" aria-label="내 재료 메뉴">
    <li v-for="tab in tabs" :key="tab.name" class="nav-item">
      <RouterLink
        :to="{ name: tab.name }"
        :class="['nav-link', { active: route.name === tab.name }]"
        :aria-current="route.name === tab.name ? 'page' : undefined"
      >
        {{ tab.label }}
      </RouterLink>
    </li>
  </ul>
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
