<!-- 
재료 그림 자리입니다. 지금은 재료 이름 첫 글자를 동그라미 안에 보여 줍니다.
size로 크기(md: 냉장고 그림, sm: 목록)를 고릅니다.
TODO(공통): 재료 그림이 생기면 icon 값으로 그림을 보여 주도록 교체 
-->

<template>
  <!-- 재료 이름은 옆에 글자로 따로 보여 주므로 화면 읽기 프로그램에서는 건너뜀 -->
  <span :class="['ingredient-icon', `ingredient-icon--${size}`]" aria-hidden="true">
    {{ firstLetter }}
  </span>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  // 재료 이름 (첫 글자를 보여 줌)
  name: {
    type: String,
    required: true,
  },
  // 재료 그림 키 (지금은 사용하지 않음, 그림 교체 시 사용)
  icon: {
    type: String,
    default: null,
  },
  // 크기: md(기본, 44px) | sm(작게, 32px)
  size: {
    type: String,
    default: 'md',
  },
})

// 동그라미 안에 보여 줄 첫 글자
const firstLetter = computed(() => props.name.charAt(0))
</script>

<style scoped>
/* 공통 모양: 동그라미 안 가운데 글자 */
.ingredient-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0; /* 좁은 칸에서도 찌그러지지 않게 */
  border-radius: 50%; /* 동그라미 */
  background: var(--color-primary-soft); /* 동그라미 색 */
  color: var(--color-primary-dark); /* 글자 색 */
  font-weight: 700;
}

/* 크기 */
.ingredient-icon--md {
  width: 44px;
  height: 44px;
  font-size: 18px;
}

.ingredient-icon--sm {
  width: 32px;
  height: 32px;
  font-size: 14px;
}
</style>
