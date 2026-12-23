<!--
  내 재료 칩 하나입니다. (칩 하나 = 재료 그룹 하나)
  재료 그림이 선반 위에 놓이고, 이름과 넣은 지 며칠째인지는 선반 아래에 보여 줍니다. 최근 다 쓴 재료는 흐리게 보입니다.
  누르면 click을 알리고, 메뉴·다시 추가는 쓰는 화면이 정합니다. (#52, #51)
-->
<template>
  <button
    type="button"
    :class="['chip', { 'is-empty': chip.isEmpty }]"
    @click="emit('click', chip)"
  >
    <IngredientIcon :name="chip.name" class="picture" />
    <span class="name">{{ chip.name }}</span>
    <span v-if="note" class="note">{{ note }}</span>
  </button>
</template>

<script setup>
import { computed } from 'vue'

import IngredientIcon from '@/components/common/IngredientIcon.vue'
import { chipNote } from '@/utils/chips'

const props = defineProps({
  // buildChips()·buildEmptyChips()가 만든 칩
  chip: {
    type: Object,
    required: true,
  },
})

const emit = defineEmits(['click'])

const note = computed(() => (props.chip.isEmpty ? '다 썼어요' : chipNote(props.chip)))
</script>

<style scoped>
/* 높이를 고정해 같은 줄의 그림이 모두 선반 위에 놓이게 함 (선반은 ChipSection이 그림) */
.chip {
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 92px;
  height: 154px;
  padding: 0;
  border: 0;
  background: none;
  color: var(--color-text);
  text-align: center;
}

/* 그림 아래쪽이 선반에 닿게 살짝 내림 */
.picture {
  position: relative;
  top: 5px;
  margin-bottom: 16px;
  transform-origin: 50% 90%;
  transition: transform 0.16s;
}

.name {
  width: 100%;
  overflow: hidden;
  font-size: 14px;
  font-weight: 700;
  line-height: 1.3;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.note {
  color: var(--color-text-muted);
  font-size: 12px;
  font-variant-numeric: tabular-nums; /* 숫자 너비를 같게 */
  line-height: 1.3;
}

@media (hover: hover) {
  .chip:hover .picture {
    transform: translateY(-4px);
  }
}

/* 최근 다 쓴 재료: 흐리게 */
.is-empty .picture {
  opacity: 0.32;
  filter: grayscale(1);
}

.is-empty .name {
  color: var(--color-text-muted);
  font-weight: 500;
}
</style>
