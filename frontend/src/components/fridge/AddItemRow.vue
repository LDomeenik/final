<!--
재료 넣기 창의 한 줄입니다. 재료 그룹 하나와 넣은 날짜를 입력받습니다. (INV-03 v2)
줄 값은 v-model(row)로 부모와 함께 쓰고, X 버튼은 remove 이벤트로 알립니다.
양념은 날짜를 보여 주지 않음 (내 재료 칩에서도 "계속 있음", 서버에는 오늘 날짜로 저장)
-->

<template>
  <div class="add-item-row">
    <!-- 재료: 아이콘 + 그룹 이름 + 분류 -->
    <div class="add-item-row__ingredient">
      <IngredientIcon :name="row.group.group_name" :icon="row.group.icon" size="sm" />
      <div>
        <p class="add-item-row__name">{{ row.group.group_name }}</p>
        <p class="add-item-row__group">{{ row.group.category }}</p>
      </div>
    </div>

    <!-- 넣은 날짜: 양념은 날짜 대신 안내 -->
    <div class="add-item-row__field">
      <span v-if="isSeasoningRow" class="add-item-row__note">양념은 계속 있어요</span>
      <input
        v-else
        v-model="row.purchase_date"
        type="date"
        :max="today"
        class="add-item-row__input"
        aria-label="넣은 날짜"
      />
      <p v-if="errors.purchase_date" class="add-item-row__error">{{ errors.purchase_date }}</p>
      <p v-if="errors.group_id" class="add-item-row__error">{{ errors.group_id }}</p>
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
import { isSeasoning } from '@/utils/chips'
import { todayString } from '@/utils/format'

// 줄 값 (부모의 rows[index]와 연결): { key, group, purchase_date }
const row = defineModel({ type: Object, required: true })

defineProps({
  // 이 줄의 에러 문구 (예: { purchase_date: '넣은 날짜는 오늘 이후로 정할 수 없어요.' })
  errors: {
    type: Object,
    default: () => ({}),
  },
})

const emit = defineEmits(['remove'])

// 날짜 선택칸의 최댓값 (미래 날짜 막기)
const today = todayString()

const isSeasoningRow = computed(() => isSeasoning(row.value.group.category))
</script>

<style scoped>
/* 한 줄: 재료 | 넣은 날짜 | X */
.add-item-row {
  display: grid;
  grid-template-columns:
    minmax(0, 1.4fr) minmax(0, 1fr)
    44px; /* AddItemsModal 칸 제목과 같은 비율 */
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

/* 입력칸, 에러 문구는 그 아래 */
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
  font-size: 16px; /* 이보다 작으면 아이폰이 입력할 때 화면을 확대함 */
}

/* 양념 안내를 입력칸 높이에 맞춤 */
.add-item-row__note {
  padding: 10px 0;
  font-size: 14px;
  color: var(--color-text-sub);
}

.add-item-row__error {
  flex-basis: 100%; /* 항상 입력칸 아래 줄로 */
  margin: 0;
  font-size: 13px;
  color: var(--color-warning);
  word-break: keep-all; /* 한글을 단어 중간에서 끊지 않음 */
}

.add-item-row__remove {
  width: 44px;
  height: 44px;
  border: none;
  border-radius: 50%;
  background: var(--color-surface-muted);
  cursor: pointer;
}

/* 휴대폰 너비: 날짜를 재료 이름 아래 줄로 */
@media (max-width: 767.98px) {
  .add-item-row {
    grid-template-columns: minmax(0, 1fr) 44px;
    gap: 8px 12px;
  }

  .add-item-row__field {
    grid-row: 2;
    grid-column: 1 / -1;
  }
}
</style>
