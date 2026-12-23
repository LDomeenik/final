<!--
  내 재료 칩 하나입니다. (칩 하나 = 재료 그룹 하나)
  냉장고 선반에서는 반찬통, 문 쪽(양념)에서는 양념병 모양이고, 최근 다 쓴 재료는 점선으로 보여 줍니다.
  누르면 click을 알리고, 메뉴·다시 추가는 쓰는 화면이 정합니다. (#52, #51)
-->
<template>
  <button
    type="button"
    :class="[chip.isSeasoning ? 'jar' : 'tub', { 'is-empty': chip.isEmpty }]"
    :style="{ '--lid': lidColor(chip.category, isFrozen) }"
    @click="emit('click', chip)"
  >
    <span class="body">
      <span class="name">{{ chip.name }}</span>
      <span v-if="note" class="note">{{ note }}</span>
    </span>
  </button>
</template>

<script setup>
import { computed } from 'vue'

import { chipNote, isAllFrozen, lidColor } from '@/utils/chips'

const props = defineProps({
  // buildChips()·buildEmptyChips()가 만든 칩
  chip: {
    type: Object,
    required: true,
  },
})

const emit = defineEmits(['click'])

const isFrozen = computed(() => !props.chip.isEmpty && isAllFrozen(props.chip))
const note = computed(() => (props.chip.isEmpty ? '다 썼어요' : chipNote(props.chip)))
</script>

<style scoped>
.tub,
.jar {
  padding: 0;
  border: 0;
  background: none;
  color: var(--color-text);
}

.body,
.name,
.note {
  display: block;
}

.name {
  font-size: 15px;
  font-weight: 700;
  line-height: 1.25;
}

.note {
  color: var(--color-text-muted);
  font-size: 13px;
  font-variant-numeric: tabular-nums; /* 숫자 너비를 같게 */
}

/* 반찬통: 뚜껑(분류 색) + 몸통 */
.tub {
  min-width: 88px;
  text-align: left;
}

.tub::before {
  display: block;
  height: 9px;
  margin: 0 -2px;
  border-radius: 5px 5px 2px 2px;
  background: var(--lid);
  content: '';
}

.tub .body {
  min-height: 56px;
  padding: 9px 12px 10px;
  border: 1px solid var(--color-border);
  border-top: 0;
  border-radius: 0 0 11px 11px;
  background: var(--color-surface);
  transition: background-color 0.16s;
}

/* 양념병: 뚜껑 + 둥근 몸통 */
.jar {
  width: 100%;
  text-align: center;
}

.jar::before {
  display: block;
  width: 44%;
  height: 13px;
  margin: 0 auto;
  border-radius: 4px 4px 0 0;
  background: var(--color-text-sub);
  content: '';
}

.jar .body {
  min-height: 88px;
  padding: 16px 4px 0;
  border: 1px solid #e8d9b0; /* 버터색 병의 옅은 테두리 */
  border-radius: 14px 14px 8px 8px;
  background: var(--color-butter);
  transition: background-color 0.16s;
}

.jar .name {
  font-size: 14px;
}

@media (hover: hover) {
  .tub:hover .body {
    background: var(--color-surface-muted);
  }

  .jar:hover .body {
    background: #ffecbd;
  }
}

/* 최근 다 쓴 재료: 점선 */
.is-empty::before {
  border: 1.5px dashed var(--color-border-strong);
  border-bottom: 0;
  background: none;
}

.is-empty .body {
  border: 1.5px dashed var(--color-border-strong);
  border-top: 0;
  background: none;
}

.is-empty .name {
  color: var(--color-text-muted);
  font-weight: 500;
}
</style>
