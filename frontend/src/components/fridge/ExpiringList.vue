<!--
  냉장고 화면 오른쪽의 "먼저 챙길 재료" 목록입니다.
  임박·지남·확인 필요인 재고를 구매 건 단위로, 소비기한 빠른 순서 그대로 보여 줍니다.
-->
<template>
  <section class="expiring-list">
    <h2 class="expiring-list__title">먼저 챙길 재료</h2>

    <!-- 챙길 재료가 없을 때 -->
    <p v-if="rows.length === 0" class="expiring-list__empty">
      임박한 재료가 없어요. 냉장고를 잘 관리하고 있어요.
    </p>

    <!-- 재료 목록 (한 줄 = 구매 건 하나) -->
    <ul v-else class="expiring-list__items">
      <li v-for="row in rows" :key="row.itemId">
        <!-- 누르면 부모에게 이 구매 건을 알림 (상세 서랍 열기) -->
        <button type="button" class="expiring-row" @click="$emit('select', row.item)">
          <IngredientIcon :name="row.name" :icon="row.icon" size="sm" />
          <span class="expiring-row__text">
            <span class="expiring-row__name">{{ row.name }}</span>
            <span class="expiring-row__meta">{{ row.zoneLabel }} · {{ row.quantityText }}</span>
          </span>
          <span :class="['expiring-row__badge', `expiring-row__badge--${row.badge.type}`]">
            {{ row.badge.text }}
          </span>
        </button>
      </li>
    </ul>
  </section>
</template>

<script setup>
import { computed } from 'vue'

import IngredientIcon from '@/components/common/IngredientIcon.vue'
import { getExpiryBadge } from '@/utils/expiry'
import { getZoneLabel } from '@/utils/fridge'

const props = defineProps({
  // 먼저 챙길 재고 목록 (냉장고 목록 API의 재고 형식, 소비기한 빠른 순)
  items: {
    type: Array,
    required: true,
  },
})

// 부모에게 보내는 이벤트: select(재고) - 줄을 눌렀을 때
defineEmits(['select'])

// 한 줄에 보여 줄 값을 재고마다 미리 계산
const rows = computed(() =>
  props.items.map((item) => ({
    item, // 누르면 부모에게 그대로 보냄
    itemId: item.item_id,
    name: item.ingredient.ingredient_name,
    icon: item.ingredient.icon,
    zoneLabel: getZoneLabel(item.zone),
    quantityText: item.quantity.text,
    badge: getExpiryBadge(item.expiry),
  })),
)
</script>

<style scoped>
/* 카드 */
.expiring-list {
  padding: 24px;
  border-radius: var(--radius-xl);
  background: var(--color-surface);
}

.expiring-list__title {
  margin: 0 0 16px;
  font-size: 18px;
  font-weight: 800;
}

.expiring-list__empty {
  margin: 0;
  font-size: 14px;
  color: var(--color-text-muted);
}

/* 목록 */
.expiring-list__items {
  display: flex;
  flex-direction: column;
  gap: 14px; /* 줄 사이 간격 */
  margin: 0;
  padding: 0;
  list-style: none;
}

/* 한 줄: 아이콘 | 이름·설명 | 배지 (누를 수 있는 버튼) */
.expiring-row {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  padding: 6px;
  border: 0;
  border-radius: var(--radius-md);
  background: none; /* 버튼 기본 배경 지우기 */
  text-align: left;
  cursor: pointer;
}

.expiring-row:hover {
  background: var(--color-surface-muted);
}

.expiring-row__text {
  display: flex; /* span을 세로로 쌓기 */
  flex-direction: column;
  flex: 1; /* 배지를 오른쪽 끝으로 밀기 */
  min-width: 0; /* 긴 이름이 줄을 넘치지 않게 */
}

.expiring-row__name {
  margin: 0;
  font-size: 15px;
  font-weight: 700;
}

.expiring-row__meta {
  margin: 2px 0 0;
  font-size: 12px;
  color: var(--color-text-muted);
}

/* 소비기한 배지 (색 규칙은 FridgeZone과 같음) */
.expiring-row__badge {
  padding: 3px 8px;
  border-radius: var(--radius-sm);
  font-size: 12px;
  font-weight: 700;
  white-space: nowrap;
}

.expiring-row__badge--ok {
  background: var(--color-surface-muted);
  color: var(--color-text-muted);
}

.expiring-row__badge--expiring {
  background: var(--color-warning-bg);
  color: var(--color-warning-text);
}

.expiring-row__badge--expired {
  background: var(--color-warning);
  color: var(--color-surface); /* 흰 글자 */
}
</style>
