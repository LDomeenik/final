<!--
  휴대폰 너비에서 화면 아래에 붙는 주요 메뉴입니다. 넓은 화면에서는 상단 메뉴(AppHeader)를 씁니다.
-->
<template>
  <nav class="tabs" aria-label="주요 메뉴">
    <RouterLink
      v-for="menu in MENUS"
      :key="menu.to"
      :to="menu.to"
      :class="['tab', { active: isMenuActive(route.path, menu.to) }]"
      :aria-current="isMenuActive(route.path, menu.to) ? 'page' : undefined"
    >
      <svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true">
        <path :d="ICON_PATHS[menu.to]" />
      </svg>
      {{ menu.label }}
    </RouterLink>
  </nav>
</template>

<script setup>
import { useRoute } from 'vue-router'

import { isMenuActive, MENUS } from '@/utils/menus'

const route = useRoute()

// 메뉴 그림 (책, 냉장고, 말풍선, 순위 단상)
const ICON_PATHS = {
  '/recipes': 'M4 5a2 2 0 0 1 2-2h13v15H6a2 2 0 0 0-2 2zM4 20a2 2 0 0 0 2 2h13v-4',
  '/fridge':
    'M8 2h8a3 3 0 0 1 3 3v14a3 3 0 0 1-3 3H8a3 3 0 0 1-3-3V5a3 3 0 0 1 3-3zM5 9h14M15 5v1.500M15 12v4',
  '/community': 'M21 12a8 8 0 0 1-8 8H4l2-3.500A8 8 0 1 1 21 12z',
  '/ranking': 'M3 21V12h6v9M9 21V4h6v17M15 21v-6h6v6z',
}
</script>

<style scoped>
.tabs {
  display: none;
}

@media (max-width: 767.98px) {
  .tabs {
    position: fixed;
    right: 0;
    bottom: 0;
    left: 0;
    z-index: 100;
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    height: var(--tabbar-height);
    padding-bottom: env(safe-area-inset-bottom);
    border-top: 1px solid var(--color-border);
    background: var(--color-surface);
  }
}

.tab {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  color: var(--color-text-muted);
  font-size: 12px;
  font-weight: 600;
}

.tab svg {
  fill: none;
  stroke: currentColor;
  stroke-linecap: round;
  stroke-linejoin: round;
  stroke-width: 1.7;
}

/* 지금 보는 메뉴: 진한 글자 + 채운 그림 */
.tab.active {
  color: var(--color-text);
}

.tab.active svg {
  fill: currentColor;
  stroke: var(--color-surface);
}
</style>
