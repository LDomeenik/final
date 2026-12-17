<!--
재료 넣기 창의 한 줄입니다. 재료 하나의 수량·보관 위치·구매일·가격을 입력받습니다.
줄 값은 v-model(row)로 부모와 함께 쓰고, X 버튼은 remove 이벤트로 알립니다.
-->

<template>
  <div class="add-item-row">
    <!-- 재료: 아이콘 + 이름 + 그룹 -->
    <div class="add-item-row__ingredient">
      <IngredientIcon
        :name="row.ingredient.ingredient_name"
        :icon="row.ingredient.group.icon"
        size="sm"
      />
      <div>
        <p class="add-item-row__name">{{ row.ingredient.ingredient_name }}</p>
        <p class="add-item-row__group">{{ row.ingredient.group.group_name }}</p>
      </div>
    </div>

    <!-- 수량: presence 재료는 "있음", 나머지는 입력칸 + 단위 -->
    <div class="add-item-row__field">
      <span v-if="isPresence" class="add-item-row__presence">있음</span>
      <template v-else>
        <input
          v-model.number="row.quantity"
          type="number"
          min="0"
          :step="quantityStep"
          class="add-item-row__input"
          aria-label="수량"
        />
        <span class="add-item-row__unit">{{ row.ingredient.default_unit }}</span>
      </template>
      <p v-if="errors.quantity" class="add-item-row__error">{{ errors.quantity }}</p>
    </div>

    <!-- 보관 위치: 보관할 수 있는 위치만 -->
    <div class="add-item-row__field">
      <select v-model="row.storage" class="add-item-row__input" aria-label="보관 위치">
        <option
          v-for="storage in row.ingredient.available_storages"
          :key="storage"
          :value="storage"
        >
          {{ getStorageLabel(storage) }}
        </option>
      </select>
      <p v-if="errors.storage" class="add-item-row__error">{{ errors.storage }}</p>
    </div>

    <!-- 구매일: 가입 직후 화면에서는 숨김 -->
    <div v-if="showDate" class="add-item-row__field">
      <input
        v-model="row.purchase_date"
        type="date"
        :max="today"
        class="add-item-row__input"
        aria-label="구매일"
      />
      <p v-if="errors.purchase_date" class="add-item-row__error">{{ errors.purchase_date }}</p>
    </div>

    <!-- 가격 (선택) -->
    <div class="add-item-row__field">
      <input
        v-model.number="row.price"
        type="number"
        min="0"
        step="1"
        placeholder="가격 (선택)"
        class="add-item-row__input"
        aria-label="가격"
      />
      <span class="add-item-row__unit">원</span>
      <p v-if="errors.price" class="add-item-row__error">{{ errors.price }}</p>
    </div>

    <!-- 줄 삭제 -->
    <button
      type="button"
      class="add-item-row__remove"
      aria-label="이 재료 빼기"
      @click="emit('remove')"
    >
      ✕
    </button>
  </div>
</template>

<script setup>
import { computed } from 'vue'

import IngredientIcon from '@/components/common/IngredientIcon.vue'
import { todayString } from '@/utils/format'
import { getStorageLabel } from '@/utils/fridge'

// 줄 값 (부모의 rows[index]와 연결): { key, ingredient, quantity, purchase_date, storage, price }
const row = defineModel({ type: Object, required: true })

defineProps({
  // 이 줄의 에러 문구 (예: { quantity: '수량은 0보다 커야 해요.' })
  errors: {
    type: Object,
    default: () => ({}),
  },
  // 구매일 칸 표시 여부 (가입 직후 화면은 false)
  showDate: {
    type: Boolean,
    default: true,
  },
})

const emit = defineEmits(['remove'])

// 구매일 선택칸의 최댓값 (미래 날짜 막기)
const today = todayString()

// presence 재료(양념 등)는 수량 없이 "있음"으로 등록
const isPresence = computed(() => row.value.ingredient.quantity_mode === 'presence')

// count 재료는 정수만, amount 재료는 소수 허용
const quantityStep = computed(() => (row.value.ingredient.quantity_mode === 'count' ? '1' : 'any'))
</script>

<style scoped>
/* 한 줄: 재료 | 수량 | 보관 위치 | 구매일 | 가격 | X */
.add-item-row {
  display: grid;
  grid-template-columns:
    minmax(0, 1.6fr) minmax(0, 0.9fr) minmax(0, 0.9fr) minmax(0, 1.2fr) minmax(0, 1fr)
    36px; /* 칸 너비 비율, minmax(0, ...)은 내용이 길어도 비율을 지키게 함 (줄끼리 칸 맞춤) */
  align-items: start;
  gap: 12px;
  padding: 12px 0;
  border-bottom: 1px solid var(--color-border);
}

.add-item-row__ingredient {
  display: flex;
  align-items: center;
  gap: 10px;
}

.add-item-row__name {
  margin: 0;
  font-weight: 600;
  word-break: keep-all; /* 한글을 단어 중간에서 끊지 않음 */
}

.add-item-row__group {
  margin: 2px 0 0;
  font-size: 13px;
  color: var(--color-text-muted);
}

/* 입력칸과 단위를 한 줄에, 에러 문구는 그 아래 */
.add-item-row__field {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.add-item-row__input {
  flex: 1;
  min-width: 0; /* 좁은 칸에서 입력칸이 넘치지 않게 */
  padding: 10px 12px;
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-md);
  font-size: 15px;
}

.add-item-row__unit,
.add-item-row__presence {
  font-size: 14px;
  color: var(--color-text-sub);
}

/* presence 재료의 "있음"을 입력칸 높이에 맞춤 */
.add-item-row__presence {
  padding: 10px 0;
}

.add-item-row__error {
  flex-basis: 100%; /* 항상 입력칸 아래 줄로 */
  margin: 0;
  font-size: 13px;
  color: var(--color-warning);
  word-break: keep-all; /* 한글을 단어 중간에서 끊지 않음 */
}

.add-item-row__remove {
  width: 36px;
  height: 36px;
  border: none;
  border-radius: 50%;
  background: var(--color-surface-muted);
  cursor: pointer;
}
</style>
