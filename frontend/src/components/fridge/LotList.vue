<!--
  상세 서랍 위쪽의 구매 건 목록입니다. (같은 재료를 여러 번 샀을 때)
  구매일·남은 양·소비기한 배지를 보여 주고, 누르면 그 건을 선택합니다.
-->
<template>
  <ul class="lot-list">
    <li v-for="row in rows" :key="row.itemId">
      <button
        type="button"
        :class="['lot', { 'lot--selected': row.itemId === selectedId }]"
        :aria-pressed="row.itemId === selectedId"
        @click="$emit('select', row.itemId)"
      >
        <span class="lot__text">
          <span class="lot__date">{{ row.purchaseDate }} 구매</span>
          <span class="lot__quantity">{{ row.quantityText }}</span>
        </span>
        <span :class="['lot__badge', `lot__badge--${row.badge.type}`]">{{ row.badge.text }}</span>
      </button>
    </li>
  </ul>
</template>

<script setup>
import { computed } from 'vue'

import { getExpiryBadge } from '@/utils/expiry'

const props = defineProps({
  // 같은 재료의 구매 건들 (냉장고 목록 API의 재고 형식, 소비기한 빠른 순)
  items: {
    type: Array,
    required: true,
  },
  // 지금 선택한 구매 건의 item_id
  selectedId: {
    type: Number,
    default: null,
  },
})

// 부모에게 보내는 이벤트: select(item_id) - 구매 건을 눌렀을 때
defineEmits(['select'])

// 한 줄에 보여 줄 값을 구매 건마다 미리 계산
const rows = computed(() =>
  props.items.map((item) => ({
    itemId: item.item_id,
    purchaseDate: item.purchase_date,
    quantityText: item.quantity.text,
    badge: getExpiryBadge(item.expiry),
  })),
)
</script>

<style scoped>
/* 목록 */
.lot-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

/* 구매 건 하나: 왼쪽 구매일·남은 양, 오른쪽 배지 */
.lot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  width: 100%;
  padding: 12px 14px;
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  text-align: left;
  cursor: pointer;
}

.lot:hover {
  background: var(--color-surface-muted);
}

/* 선택한 구매 건: 초록 테두리 */
.lot--selected {
  border-color: var(--color-primary);
  box-shadow: 0 0 0 1px var(--color-primary); /* 테두리를 2px처럼 보이게 */
}

.lot__text {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.lot__date {
  font-size: 14px;
  font-weight: 700;
}

.lot__quantity {
  font-size: 12px;
  color: var(--color-text-muted);
}

/* 소비기한 배지 (색 규칙은 FridgeZone·ExpiringList와 같음) */
.lot__badge {
  padding: 3px 8px;
  border-radius: var(--radius-sm);
  font-size: 12px;
  font-weight: 700;
  white-space: nowrap;
}

.lot__badge--ok {
  background: var(--color-surface-muted);
  color: var(--color-text-muted);
}

.lot__badge--expiring {
  background: var(--color-warning-bg);
  color: var(--color-warning-text);
}

.lot__badge--expired {
  background: var(--color-warning);
  color: var(--color-surface); /* 흰 글자 */
}
</style>
