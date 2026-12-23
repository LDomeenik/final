<!--
  내 재료를 담은 냉장고 그림입니다. (INV-04)
  위는 냉동실(모두 얼린 재료), 가운데는 분류별 선반, 아래는 채소 서랍, 오른쪽 문에는 양념을 둡니다.
  휴대폰 너비에서는 문을 아래로 내립니다. 칩을 누르면 select로 알립니다.
-->
<template>
  <div class="fridge">
    <div class="cabinet">
      <ChipSection class="room freezer" :section="freezer" @select="emit('select', $event)" />

      <div class="room cold">
        <ChipSection
          v-for="section in shelves"
          :key="section.category"
          class="shelf"
          :section="section"
          @select="emit('select', $event)"
        />
        <ChipSection class="drawer" :section="drawer" @select="emit('select', $event)" />
      </div>
    </div>

    <div class="door">
      <ChipSection class="room door-inside" :section="seasoning" @select="emit('select', $event)" />
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

import ChipSection from './ChipSection.vue'

const props = defineProps({
  // 모두 얼린 재료 칩
  frozenChips: { type: Array, required: true },
  // 나머지 재료: buildSections()가 만든 분류 묶음
  sections: { type: Array, required: true },
})

const emit = defineEmits(['select'])

const DRAWER_CATEGORY = '채소·과일'

const freezer = computed(() => ({ title: '냉동실', chips: props.frozenChips, emptyChips: [] }))

// 서랍과 문은 재료가 없어도 자리를 보여 줌
const drawer = computed(() => {
  for (const section of props.sections) {
    if (section.category === DRAWER_CATEGORY) return section
  }
  return { title: DRAWER_CATEGORY, chips: [], emptyChips: [] }
})

const seasoning = computed(() => {
  for (const section of props.sections) {
    if (section.isSeasoning) return section
  }
  return { title: '소스·양념', chips: [], emptyChips: [] }
})

const shelves = computed(() => {
  const list = []
  for (const section of props.sections) {
    if (section.category !== DRAWER_CATEGORY && !section.isSeasoning) list.push(section)
  }
  return list
})
</script>

<style scoped>
.fridge {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 304px;
  gap: 5px; /* 본체와 열린 문 사이 */
}

/* 냉장고 겉면: 윗면은 밝게, 아랫면은 어둡게 */
.cabinet,
.door {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 14px;
  background: var(--color-fridge);
  box-shadow:
    inset 0 3px 1px var(--color-fridge-light),
    inset 0 -5px 2px var(--color-fridge-dark),
    0 18px 30px -18px rgb(122 42 28 / 35%);
}

.cabinet {
  border-radius: 32px 6px 6px 32px;
}

.door {
  border-radius: 6px 32px 32px 6px;
}

/* 냉장고 안쪽 */
.room {
  background: #faf7f2; /* 흰 재료도 잘 보이게 바탕보다 조금 진하게 */
  box-shadow: inset 0 5px 9px -4px rgb(37 34 30 / 20%);
}

.freezer {
  padding: 14px 20px 18px;
  border-radius: 20px 4px 4px 4px;
  background: var(--color-ice);
}

.cold {
  display: grid;
  flex: 1;
  grid-template-columns: 1fr 1fr;
  align-content: start;
  border-radius: 4px 4px 4px 20px;
}

/* 분류 한 칸 */
.shelf {
  padding: 14px 20px 6px;
}

/* 선반이 홀수 개면 마지막 선반이 한 줄을 다 씀 */
.shelf:nth-last-child(2):nth-child(odd) {
  grid-column: 1 / -1;
}

.drawer {
  position: relative;
  grid-column: 1 / -1;
  margin: 14px;
  padding: 14px 18px 18px;
  border: 1px solid #d5e6dd; /* 채소 칸의 옅은 테두리 */
  border-radius: 16px;
  background: var(--color-mint);

  --shelf-color: #cfe3d9; /* 채소 칸 바닥 */
}

/* 서랍 손잡이 */
.drawer::before {
  position: absolute;
  top: 10px;
  left: 50%;
  width: 72px;
  height: 6px;
  margin-left: -36px;
  border-radius: 6px;
  background: #cfe0d7;
  content: '';
}

.door-inside {
  flex: 1;
  padding: 18px 16px;
  border-radius: 4px 20px 20px 4px;
}

/* 문 선반: 양념을 세 개씩 놓고, 남는 자리에도 빈 선반이 이어짐 */
.door-inside {
  display: flex;
  flex-direction: column;
}

.door-inside :deep(.chips) {
  position: relative;
  display: grid;
  flex: 1;
  grid-template-columns: repeat(3, 1fr);
  align-content: start;
}

.door-inside :deep(.chip) {
  width: 100%;
}

/* 병이 떨어지지 않게 막는 투명한 칸막이 (선반과 같은 간격으로 반복) */
.door-inside :deep(.chips)::after {
  position: absolute;
  inset: 0;
  background: repeating-linear-gradient(
    transparent 0 66px,
    #c6dbd1 66px 67px,
    rgb(214 232 224 / 45%) 67px 88px,
    transparent 88px 164px
  );
  content: '';
  pointer-events: none;
}

/* 휴대폰 너비: 문을 본체 아래로 */
@media (max-width: 767.98px) {
  .fridge {
    display: block;
    margin: 0 -8px;
  }

  .cabinet {
    gap: 10px;
    padding: 10px;
    border-radius: 28px 28px 6px 6px;
  }

  .door {
    margin-top: 4px;
    padding: 10px;
    border-radius: 6px 6px 28px 28px;
  }

  .freezer {
    padding: 12px 14px 14px;
    border-radius: 18px 18px 4px 4px;
  }

  .cold {
    grid-template-columns: 1fr;
    border-radius: 4px;
  }

  .shelf {
    padding: 12px 14px 0;
  }

  .drawer {
    margin: 10px;
    padding: 14px 12px;
  }

  .door-inside {
    padding: 14px 12px;
    border-radius: 4px 4px 18px 18px;
  }
}
</style>
