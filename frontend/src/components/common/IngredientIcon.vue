<!-- 
재료 그림입니다. 재료 그룹 이름으로 그림을 고릅니다. (utils/ingredientPictures.js)
size로 크기(md: 냉장고 그림, sm: 목록)를 고릅니다.
-->

<template>
  <!-- 재료 이름은 옆에 글자로 따로 보여 주므로 화면 읽기 프로그램에서는 건너뜀 -->
  <span
    :class="['ingredient-icon', `ingredient-icon--${size}`]"
    :style="{ backgroundPosition: picturePosition(name) }"
    aria-hidden="true"
  ></span>
</template>

<script setup>
import { picturePosition } from '@/utils/ingredientPictures'

defineProps({
  // 재료 그룹 이름
  name: {
    type: String,
    required: true,
  },
  // 크기: md(기본, 88px) | sm(작게, 40px)
  size: {
    type: String,
    default: 'md',
  },
})
</script>

<style scoped>
/* 큰 그림(가로 10칸, 세로 12칸)에서 한 칸만 보여 줌 */
.ingredient-icon {
  display: inline-block;
  flex-shrink: 0; /* 좁은 칸에서도 찌그러지지 않게 */
  background-image: url('@/assets/images/ingredients.webp');
  background-size: 1000% 1200%;
}

/* 크기 */
.ingredient-icon--md {
  width: 88px;
  height: 88px;
}

.ingredient-icon--sm {
  width: 40px;
  height: 40px;
}
</style>
