<!--
  분류 하나의 칩 묶음 카드입니다. (예: 채소·과일)
  있음 칩 다음에 빈 칩을 보여 주고, 칩을 누르면 select로 알립니다.
-->
<template>
  <div class="card">
    <div class="card-body">
      <h2 class="h6 fw-bold mb-3">
        {{ section.title }}
        <span v-if="section.isSeasoning" class="fw-normal small text-body-secondary ms-1">
          날짜 없이 계속 있음
        </span>
      </h2>

      <div class="d-flex flex-wrap gap-2">
        <IngredientChip
          v-for="chip in section.chips"
          :key="chip.groupId"
          :chip="chip"
          @click="emit('select', chip)"
        />
        <IngredientChip
          v-for="chip in section.emptyChips"
          :key="`empty-${chip.groupId}`"
          :chip="chip"
          @click="emit('select', chip)"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import IngredientChip from './IngredientChip.vue'

defineProps({
  // buildSections()가 만든 분류 묶음 { title, isSeasoning, chips, emptyChips }
  section: {
    type: Object,
    required: true,
  },
})

const emit = defineEmits(['select'])
</script>