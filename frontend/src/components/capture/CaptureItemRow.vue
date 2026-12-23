<!--
  캡처 확인 화면의 품목 한 줄입니다. (INV-02)
  체크를 끄면 재고에 넣지 않고, 냉장·냉동 중 넣을 곳을 고르며, "바꾸기"를 누르면 재료 그룹을 검색해 고칩니다.
  이미 등록된 품목(isRegistered)은 체크된 채로 잠깁니다.
  줄 값은 v-model(row)로 부모와 함께 씁니다: { id, productName, isIncluded, isRegistered, isFrozen, isOverlap, isUnmatched, choice }
  - isFrozen: 얼린 재료인지 (캡처에 냉동 표시가 있으면 켜진 채로 시작)
  - isOverlap: 함께 올린 앞 캡처에서 이미 넣은 상품인지 (제외로 시작하고 이유를 보여 줌)
  - isUnmatched: 식품이지만 맞는 재료를 찾지 못한 품목인지 (제외로 시작하고 이유를 보여 줌)
  - choice: 고른 재료 { ingredientId 또는 groupId, name }, 아직 없으면 null
-->
<template>
  <li :class="['item', { 'is-off': !row.isIncluded }]">
    <!-- 넣기 체크 + 고른 재료 + 상품명 -->
    <input
      :id="`capture-item-${row.id}`"
      v-model="row.isIncluded"
      type="checkbox"
      class="item-check form-check-input"
      :disabled="disabled || row.isRegistered"
    />
    <label :for="`capture-item-${row.id}`" class="item-label">
      <span class="item-name">{{ row.choice ? row.choice.name : row.productName }}</span>
      <span v-if="row.choice" class="item-product">{{ row.productName }}</span>
      <span v-if="row.isRegistered" class="item-product">이미 넣은 재료예요</span>
      <span v-if="!row.isIncluded && row.isOverlap" class="item-product">
        앞 캡처에서 넣은 상품이에요. 따로 산 것이면 체크해 주세요.
      </span>
      <!-- 맞는 재료를 찾지 못해 제외로 시작한 품목: 넣는 방법 안내 -->
      <span v-if="!row.isIncluded && row.isUnmatched && !row.choice" class="item-product">
        맞는 재료를 찾지 못했어요. 넣으려면 체크하고 재료를 골라 주세요.
      </span>
    </label>

    <template v-if="row.isIncluded && !row.isRegistered">
      <!-- 넣을 곳: AI가 읽은 값에서 시작해 직접 고칠 수 있음 -->
      <div class="item-place" role="group" :aria-label="`${itemName} 넣을 곳`">
        <button
          type="button"
          :class="{ active: !row.isFrozen }"
          :aria-pressed="!row.isFrozen"
          :disabled="disabled"
          @click="row.isFrozen = false"
        >
          냉장
        </button>
        <button
          type="button"
          :class="{ active: row.isFrozen }"
          :aria-pressed="row.isFrozen"
          :disabled="disabled"
          @click="row.isFrozen = true"
        >
          냉동
        </button>
      </div>
      <button
        v-if="row.choice"
        type="button"
        class="item-change"
        :aria-label="`${itemName} ${isEditing ? '바꾸기 닫기' : '다른 재료로 바꾸기'}`"
        :aria-expanded="isEditing"
        :disabled="disabled"
        @click="isEditing = !isEditing"
      >
        {{ isEditing ? '닫기' : '바꾸기' }}
      </button>
    </template>

    <!-- 재료 검색: 아직 고르지 않았으면 항상, 골랐으면 "바꾸기"를 눌렀을 때 -->
    <div v-if="isSearching" class="item-wide">
      <p v-if="!row.choice" class="small text-danger mb-1">재료를 선택해 주세요.</p>
      <IngredientSearch @select="choose" />
    </div>
    <p v-if="error" class="item-wide small text-danger mb-0" role="alert">{{ error }}</p>
  </li>
</template>

<script setup>
import { computed, ref } from 'vue'

import IngredientSearch from '@/components/fridge/IngredientSearch.vue'

const row = defineModel({ type: Object, required: true })

defineProps({
  // 서버가 돌려준 이 줄의 에러 문구
  error: { type: String, default: '' },
  // 저장 중에는 고칠 수 없게
  disabled: { type: Boolean, default: false },
})

// 버튼 설명에 쓰는 이름 (어느 품목의 버튼인지)
const itemName = computed(() => row.value.choice?.name ?? row.value.productName)

const isEditing = ref(false) // "바꾸기"를 눌러 검색칸을 연 상태

const isSearching = computed(() => row.value.isIncluded && (!row.value.choice || isEditing.value))

// 검색에서 고른 그룹으로 바꾸기 (서버가 그룹의 대표 재료로 저장)
function choose(group) {
  row.value.choice = { groupId: group.group_id, name: group.group_name }
  isEditing.value = false
}
</script>

<style scoped>
/* 한 줄: 체크 | 재료 | 냉장·냉동 | 바꾸기 */
.item {
  display: grid;
  grid-template-columns: 26px minmax(0, 1fr) auto auto;
  align-items: center;
  gap: 8px 14px;
  min-height: 70px;
  padding: 13px 0;
  border-bottom: 1px solid var(--color-surface-muted);
}

.item-check {
  width: 26px;
  height: 26px;
  margin: 0;
  border-color: #949089; /* 흰 바탕에서 잘 보이는 테두리 */
  border-radius: 8px;
}

.item-label {
  cursor: pointer;
}

.item-name,
.item-product {
  display: block;
}

.item-name {
  font-size: 17px;
  font-weight: 700;
  line-height: 1.35;
}

.item-product {
  color: var(--color-text-muted);
  font-size: 13px;
  overflow-wrap: anywhere; /* 긴 상품명이 칸을 넘지 않게 */
}

.is-off .item-name {
  color: var(--color-text-muted);
  font-weight: 500;
  text-decoration: line-through;
}

/* 냉장·냉동 */
.item-place {
  display: flex;
  padding: 3px;
  border-radius: 10px;
  background: var(--color-surface-muted);
}

.item-place button {
  height: 38px;
  padding: 0 13px;
  border: 0;
  border-radius: 8px;
  background: none;
  color: var(--color-text-muted);
  font-size: 14px;
  font-weight: 600;
}

.item-place button.active {
  background: var(--color-surface);
  box-shadow: 0 1px 2px rgb(37 34 30 / 14%);
  color: var(--color-text);
}

.item-change {
  height: 44px;
  padding: 0 4px;
  border: 0;
  background: none;
  color: var(--color-text-sub);
  font-size: 14px;
  font-weight: 600;
  text-decoration: underline;
  text-underline-offset: 3px;
}

.item-change:hover {
  color: var(--color-primary);
}

/* 검색칸·오류 문구: 재료 이름 아래로 한 줄 전체 */
.item-wide {
  grid-column: 2 / -1;
}

/* 휴대폰 너비: 냉장·냉동을 이름 아래로 */
@media (max-width: 767.98px) {
  .item {
    grid-template-columns: 26px minmax(0, 1fr) auto;
    column-gap: 12px;
  }

  .item-place {
    grid-row: 2;
    grid-column: 2;
    justify-self: start;
  }

  .item-place button {
    height: 42px;
    padding: 0 16px;
  }

  .item-change {
    grid-row: 1;
    grid-column: 3;
  }
}
</style>
