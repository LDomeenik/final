<!--
  내 재료 칩 하나입니다. (칩 하나 = 재료 그룹 하나)
  있음 칩은 채운 초록, 빈 칩(최근 다 쓴 재료)은 흰 바탕 + 테두리로 보여 줍니다.
  누르면 click을 알리고, 메뉴·다시 추가는 쓰는 화면이 정합니다. (#52, #51)
-->
<template>
  <button
    type="button"
    :class="['btn btn-sm rounded-pill ingredient-chip', chip.isEmpty ? 'btn-white' : 'btn-primary']"
    @click="emit('click', chip)"
  >
    {{ label }}
  </button>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  // buildChips()·buildEmptyChips()가 만든 칩
  chip: {
    type: Object,
    required: true,
  },
})

const emit = defineEmits(['click'])

// 칩 글자: "대파 · 6일째 ×2" / 양념 "간장" / 빈 칩 "당근"
const label = computed(() => {
  const { name, days, count, isSeasoning, isEmpty } = props.chip
  if (isEmpty || isSeasoning) return count > 1 ? `${name} ×${count}` : name
  return count > 1 ? `${name} · ${days}일째 ×${count}` : `${name} · ${days}일째`
})
</script>

<style scoped>
/* 칩: 버튼보다 낮게 (높이 약 32px) */
.ingredient-chip {
  padding: 0.375rem 0.875rem;
  font-size: 0.8125rem; /* 13px */
}
</style>