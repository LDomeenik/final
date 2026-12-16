<!--
  냉장고 그림의 칸 하나입니다. (냉동, 냉장, 채소칸, 도어, 실온 선반)
  칸 이름과 그 칸의 재료 묶음을 받아 배지·동그라미·이름으로 보여 줍니다.
  칸마다 다른 배경·테두리는 FridgeBoard에서 정합니다.
-->
<template>
  <div class="fridge-zone">
    <h2 class="fridge-zone__label">{{ label }}</h2>

    <!-- 재료가 없는 칸 -->
    <p v-if="rows.length === 0" class="fridge-zone__empty">비어 있어요</p>

    <!-- 재료가 있는 칸: 같은 재료는 하나로 묶음 -->
    <ul v-else class="fridge-zone__list">
      <li v-for="row in rows" :key="row.ingredient.ingredient_id">
        <!-- 누르면 부모에게 이 묶음을 알림 (상세 서랍 열기) -->
        <button type="button" class="fridge-item" @click="$emit('select', row.group)">
          <span :class="['fridge-item__badge', `fridge-item__badge--${row.badge.type}`]">
            {{ row.badge.text }}
          </span>
          <IngredientIcon :name="row.ingredient.ingredient_name" :icon="row.ingredient.icon" />
          <span class="fridge-item__name">
            {{ row.ingredient.ingredient_name }}
            <template v-if="row.count > 1"> {{ row.count }}건</template>
          </span>
        </button>
      </li>
    </ul>
  </div>
</template>

<script setup>
import { computed } from 'vue'

import IngredientIcon from '@/components/common/IngredientIcon.vue'
import { getExpiryBadge } from '@/utils/expiry'

const props = defineProps({
  // 칸 이름 (예: 냉장)
  label: {
    type: String,
    required: true,
  },
  // 이 칸의 재료 묶음 [{ ingredient, items: [...] }, ...] (items[0]이 가장 빠른 건)
  groups: {
    type: Array,
    required: true,
  },
})

// 부메에게 보내는 이벤트: select(묶음) - 재료를 눌렀을 때
defineEmits(['select'])

// 화면에 보여 줄 값을 묶음마다 미리 계산 (배지는 가장 빠른 건 기준)
const rows = computed(() =>
  props.groups.map((group) => ({
    group,
    ingredient: group.ingredient,
    count: group.items.length,
    badge: getExpiryBadge(group.items[0].expiry),
  })),
)
</script>

<style scoped>
/* 칸 */
.fridge-zone {
  padding: 10px 14px 14px;
}

/* 칸 이름 (작은 회색 글자) */
.fridge-zone__label {
  margin: 0 0 8px;
  font-size: 12px;
  font-weight: 700;
  color: var(--color-text-muted);
}

/* 빈 칸 안내 */
.fridge-zone__empty {
  margin: 0;
  font-size: 12px;
  color: var(--color-text-muted);
}

/* 재료들을 가로로 나란히, 넘치면 다음 줄로 */
.fridge-zone__list {
  display: flex;
  flex-wrap: wrap;
  gap: 12px 18px; /* 세로 간격, 가로 간격 */
  margin: 0;
  padding: 0;
  list-style: none; /* 점(•) 없애기 */
}

/* 재료 하나: 배지 → 동그라미 → 이름을 세로로 */
.fridge-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  width: 64px; /* 재료 한 칸 너비 (이름이 길면 줄바꿈) */
  padding: 4px;
  border: 0; /* 버튼 기본 테두리 지우기 */
  border-radius: var(--radius-md);
  background: none; /* 버튼 기본 배경 지우기 */
  cursor: pointer; /* 마우스를 올리면 손가락 모양 */
}

/* 마우스를 올렸을 때 */
.fridge-item:hover {
  background: var(--color-surface-muted);
}

.fridge-item__name {
  font-size: 12px;
  font-weight: 600;
  text-align: center;
  line-height: 1.3;
  word-break: keep-all; /* 한글 단어 중간에서 줄바꿈하지 않기 */
}

/* 소비기한 배지 */
.fridge-item__badge {
  padding: 1px 6px;
  border-radius: var(--radius-sm);
  font-size: 11px;
  font-weight: 700;
  white-space: nowrap;
}

/* 배지 색: getExpiryBadge의 type 값과 이름을 맞춤 */
.fridge-item__badge--ok {
  background: var(--color-surface-muted);
  color: var(--color-text-muted);
}

.fridge-item__badge--expiring {
  background: var(--color-warning-bg);
  color: var(--color-warning-text);
}

.fridge-item__badge--expired {
  background: var(--color-warning);
  color: var(--color-surface); /* 흰 글자 */
}
</style>
