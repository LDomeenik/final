<!--
  내 재료 화면 위쪽의 탭입니다. (내 재료 / 장보기)
  장보기 옆에는 살 것의 개수를 보여 줍니다. (REC-08)
  누르면 메인 색 손잡이가 고른 쪽으로 미끄러집니다.
-->
<template>
  <nav class="tabs" aria-label="내 재료 메뉴">
    <span
      :class="['knob', { 'is-right': route.name === 'shopping', 'is-sliding': isSliding }]"
      aria-hidden="true"
    ></span>
    <RouterLink
      v-for="tab in tabs"
      :key="tab.name"
      :to="{ name: tab.name }"
      :class="['tab', { active: route.name === tab.name }]"
      :aria-current="route.name === tab.name ? 'page' : undefined"
      @click="isTabClicked = route.name !== tab.name"
    >
      {{ tab.label }}
    </RouterLink>
  </nav>
</template>

<script>
// 두 화면이 탭을 따로 그리므로, 탭을 눌러서 넘어왔는지를 화면 밖에 적어 둠
let isTabClicked = false
</script>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'

import { useShoppingStore } from '@/stores/shopping'

const route = useRoute()
const shopping = useShoppingStore()

// 탭을 눌러서 온 경우에만 반대쪽에서 미끄러져 옴 (다른 메뉴에서 오면 바로 제자리)
const isSliding = isTabClicked
isTabClicked = false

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
/* 흰 홈 안에서 메인 색 손잡이가 좌우로 움직임 */
.tabs {
  position: relative;
  display: inline-grid;
  grid-template-columns: 1fr 1fr;
  margin-bottom: 24px;
  padding: 4px;
  border-radius: 10px;
  background: var(--color-surface);
  box-shadow:
    inset 0 2px 4px rgb(37 34 30 / 18%),
    inset 0 0 0 1px var(--color-border);
}

.knob {
  position: absolute;
  top: 4px;
  bottom: 6px; /* 옆면 2px 자리 */
  left: 4px;
  width: calc(50% - 4px);
  border-radius: 7px;
  background: var(--color-primary);
  box-shadow: 0 2px 0 #9f2618; /* 메인 버튼의 옆면과 같은 색 */
}

.knob.is-right {
  transform: translateX(100%);
}

.knob.is-sliding {
  animation: slide-left 0.32s cubic-bezier(0.3, 0.9, 0.3, 1);
}

.knob.is-right.is-sliding {
  animation-name: slide-right;
}

@keyframes slide-left {
  from {
    transform: translateX(100%);
  }
}

@keyframes slide-right {
  from {
    transform: translateX(0);
  }
}

.tab {
  position: relative; /* 손잡이 위에 글자 */
  padding: 8px 18px;
  border-radius: 7px;
  color: var(--color-text-muted);
  font-weight: 600;
  text-align: center;
}

.tab.active {
  color: #fff;
}

@media (max-width: 767.98px) {
  .tabs {
    display: grid;
    margin-bottom: 20px;
  }

  .tab {
    padding: 10px 0;
  }
}
</style>
