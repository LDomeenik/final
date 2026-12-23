<!--
  냉장고 그림의 한 칸에 들어가는 칩 묶음입니다. (예: 채소·과일)
  있음 칩 다음에 빈 칩을 보여 주고, 칩을 누르면 select로 알립니다.
  칸의 모양(선반·서랍·문)은 쓰는 쪽(FridgeCabinet)에서 정합니다.
-->
<template>
  <section>
    <h2 class="title">{{ section.title }}</h2>
    <div class="chips">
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
    <p v-if="section.chips.length + section.emptyChips.length === 0" class="empty">비어 있어요</p>
  </section>
</template>

<script setup>
import IngredientChip from './IngredientChip.vue'

defineProps({
  // buildSections()가 만든 분류 묶음 { title, chips, emptyChips }
  section: {
    type: Object,
    required: true,
  },
})

const emit = defineEmits(['select'])
</script>

<style scoped>
.title {
  margin-bottom: 4px;
  color: var(--color-text-muted);
  font-size: 13px;
  font-weight: 600;
  letter-spacing: 0;
}

.chips {
  display: flex;
  flex-wrap: wrap;
  row-gap: 10px;

  /* 줄마다 재료 그림 바로 아래에 유리 선반 (88px 그림 + 6px 선반, 한 줄은 칩 154px + 간격 10px) */
  background: repeating-linear-gradient(
    transparent 0 88px,
    var(--shelf-color, var(--color-glass)) 88px 94px,
    transparent 94px 164px
  );
}

.empty {
  margin: 0;
  color: var(--color-text-muted);
  font-size: 14px;
}
</style>
