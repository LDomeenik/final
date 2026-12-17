<!--
상세 서랍 아래의 처리 영역입니다. 개봉, 사용할 양 입력, 사용·버림 버튼을 보여 줍니다.
남은 양은 참고로만 보여 주고, 아래 두 버튼은 모두 차감(사용·버림)에만 씁니다.
무엇을 할지만 이벤트로 알리고, API 호출과 확인 창은 FridgeView에서 처리합니다.
-->

<template>
  <div class="item-actions">
    <!-- 개봉: 개봉 개념이 있고 아직 안 한 재료만 (차감 버튼과 떨어진 줄) -->
    <div v-if="canOpen" class="item-actions__open">
      <span class="item-actions__muted">아직 개봉 안 함</span>
      <BaseButton
        variant="outline"
        size="sm"
        :disabled="busy"
        @click="emit('update', { is_opened: true })"
      >
        개봉했어요
      </BaseButton>
    </div>

    <!-- 지금 남은 양 (참고 값) -->
    <p class="item-actions__remaining">
      <span class="item-actions__muted">지금 남은 양</span>
      <strong>{{ remainingText }}</strong>
    </p>

    <!-- 사용할 양: count는 -/+, amount는 직접 입력 + 4단계 빠른 선택 (presence는 수량이 없어 전부만) -->
    <div v-if="mode !== 'presence'" class="item-actions__use">
      <span class="item-actions__muted">사용할 양</span>

      <!-- count: 1개 ~ 남은 개수 -->
      <div v-if="mode === 'count'" class="stepper">
        <button
          type="button"
          class="stepper__button"
          aria-label="1개 줄이기"
          :disabled="busy || usedAmount <= 1"
          @click="usedDraft = usedAmount - 1"
        >
          −
        </button>
        <span class="stepper__value">{{ usedAmount }}{{ unit }}</span>
        <button
          type="button"
          class="stepper__button"
          aria-label="1개 늘리기"
          :disabled="busy || usedAmount >= remaining"
          @click="usedDraft = usedAmount + 1"
        >
          +
        </button>
        <button type="button" class="chip" :disabled="busy" @click="usedDraft = remaining">
          전부
        </button>
      </div>

      <!-- amount: 저울로 잰 값 등을 직접 입력 -->
      <div v-else class="amount">
        <input
          v-model.number="usedDraft"
          type="number"
          min="0"
          :max="remaining"
          step="any"
          placeholder="0"
          class="amount__input"
          aria-label="사용할 양"
        />
        <span>{{ unit }}</span>
      </div>
    </div>

    <!-- amount: 남은 양의 1/4 · 절반 · 3/4 · 전부를 입력칸에 채움 -->
    <div v-if="mode === 'amount'" class="segments">
      <button
        v-for="part in PARTS"
        :key="part.label"
        type="button"
        :class="['segments__item', { 'is-current': usedAmount === partAmount(part.ratio) }]"
        :disabled="busy"
        @click="usedDraft = partAmount(part.ratio)"
      >
        {{ part.label }}
      </button>
    </div>
    <p v-if="isOver" class="item-actions__error">남은 양({{ remainingText }})보다 많아요.</p>

    <!-- 차감 버튼: 사용(입력한 만큼, 전부면 다 씀) / 버림(남은 것 전부) -->
    <div class="item-actions__row">
      <BaseButton block :disabled="busy || !canUse" @click="use">{{ useLabel }}</BaseButton>
      <!-- TODO(INV-05): 옮기기 버튼 -->
      <BaseButton variant="danger" block :disabled="busy" @click="emit('discard')">
        {{ mode === 'presence' ? '버림' : '버림 (남은 것 전부)' }}
      </BaseButton>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'

import BaseButton from '@/components/common/BaseButton.vue'

const props = defineProps({
  // 재고 상세 (GET /inventory-items/{item_id}/ 응답, active인 재고만)
  detail: {
    type: Object,
    required: true,
  },
  // 수정·처리 요청 중 (버튼 잠금)
  busy: {
    type: Boolean,
    default: false,
  },
})

// update: 수정할 내용 { remaining_quantity } | { is_opened: true }
// use-up, discard: 확인 창 열기 요청 (전부 사용 = 다 씀, 버림은 항상 남은 것 전부)
const emit = defineEmits(['update', 'use-up', 'discard'])

// 수량 관리 방식: count | amount | presence
const mode = computed(() => props.detail.quantity.mode)
const unit = computed(() => props.detail.quantity.unit ?? '')

// 남은 수량 (presence는 null)
const remaining = computed(() => Number(props.detail.quantity.remaining))

// 지금 남은 양 문구: '10개', '500g', '있음'
const remainingText = computed(() =>
  mode.value === 'presence' ? props.detail.quantity.text : `${remaining.value}${unit.value}`,
)

// 개봉 버튼: 개봉 개념이 있는 재료이고 아직 개봉하지 않았을 때만
const canOpen = computed(() => props.detail.has_opened_days && !props.detail.is_opened)

// 입력 중인 사용할 양 (count는 기본 1개, amount는 빈칸)
const usedDraft = ref('')
const usedAmount = computed(() => Number(usedDraft.value) || 0)

// amount 재료의 빠른 선택 (남은 양 기준 비율)
const PARTS = [
  { label: '1/4', ratio: 0.25 },
  { label: '절반', ratio: 0.5 },
  { label: '3/4', ratio: 0.75 },
  { label: '전부', ratio: 1 },
]

// 남은 양 × 비율 (소수 첫째 자리까지, 전부는 남은 양 그대로)
function partAmount(ratio) {
  if (ratio === 1) return remaining.value
  return Math.round(remaining.value * ratio * 10) / 10
}

// 입력값 상태
const isOver = computed(() => mode.value !== 'presence' && usedAmount.value > remaining.value)
const isAll = computed(() => mode.value === 'presence' || usedAmount.value === remaining.value)
const canUse = computed(() => mode.value === 'presence' || (usedAmount.value > 0 && !isOver.value))

// 사용 버튼 글자: '사용', '200g 사용', '전부 사용', presence는 '다 씀'
const useLabel = computed(() => {
  if (mode.value === 'presence') return '다 씀'
  if (!canUse.value) return '사용'
  if (isAll.value) return '전부 사용'
  return `${usedAmount.value}${unit.value} 사용`
})

// 다른 구매 건을 고르거나 사용이 반영되면 입력값 초기화
watch(
  () => props.detail,
  () => {
    usedDraft.value = mode.value === 'count' ? 1 : ''
  },
  { immediate: true },
)

// 사용: 전부면 다 씀(확인 창, 점수), 일부면 남은 수량을 줄여 바로 저장
function use() {
  if (isAll.value) {
    emit('use-up')
    return
  }
  // 소수 계산 오차 방지 (예: 300 - 179.5), 서버는 소수 둘째 자리까지 저장
  const after = Math.round((remaining.value - usedAmount.value) * 100) / 100
  emit('update', { remaining_quantity: after })
}
</script>

<style scoped>
/* 위에서부터: 개봉 → 남은 양 → 사용할 양 → 차감 버튼 */
.item-actions {
  display: flex;
  flex-direction: column;
  gap: 12px;
  width: 100%; /* 서랍 footer(flex) 안에서 가로를 꽉 채움 */
}

.item-actions__muted {
  font-size: 13px;
  color: var(--color-text-muted);
}

/* 개봉 줄: 차감 버튼과 구분되게 아래 선 */
.item-actions__open {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--color-border);
}

.item-actions__remaining {
  display: flex;
  justify-content: space-between;
  margin: 0;
  font-size: 15px;
}

.item-actions__use {
  display: flex;
  align-items: center;
  gap: 8px;
}

/* "사용할 양" 글자 뒤 입력 영역은 오른쪽으로 */
.item-actions__use > .item-actions__muted {
  margin-right: auto;
}

.item-actions__error {
  margin: -4px 0 0;
  font-size: 13px;
  color: var(--color-warning);
  text-align: right;
}

.item-actions__row {
  display: flex;
  gap: 8px;
}

/* count 재료의 -/+ */
.stepper {
  display: flex;
  align-items: center;
  gap: 8px;
}

.stepper__button {
  width: 34px;
  height: 34px;
  border: 1px solid var(--color-border-strong);
  border-radius: 50%;
  background: var(--color-surface);
  font-size: 18px;
  cursor: pointer;
}

.stepper__button:disabled {
  opacity: 0.4;
  cursor: default;
}

.stepper__value {
  min-width: 44px; /* 숫자가 바뀌어도 버튼이 움직이지 않게 */
  font-size: 16px;
  font-weight: 700;
  text-align: center;
}

/* amount 재료의 직접 입력 */
.amount {
  display: flex;
  align-items: center;
  gap: 6px;
}

.amount__input {
  width: 96px;
  padding: 8px 10px;
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-md);
  font-size: 15px;
  text-align: right;
}

/* 절반·전부: 작은 글자 버튼 */
.chip {
  padding: 6px 10px;
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  font-size: 12px;
  font-weight: 600;
  color: var(--color-text-sub);
  cursor: pointer;
}

.chip:disabled {
  opacity: 0.4;
  cursor: default;
}

/* amount 재료의 4단계 빠른 선택: 네 칸을 한 줄로 붙여서 */
.segments {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-md);
  overflow: hidden; /* 양 끝 칸의 모서리를 둥글게 */
}

.segments__item {
  height: 36px;
  border: none;
  border-left: 1px solid var(--color-border-strong);
  background: var(--color-surface);
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}

.segments__item:first-child {
  border-left: none;
}

/* 입력값과 같은 칸은 초록 */
.segments__item.is-current {
  background: var(--color-primary-soft);
  color: var(--color-primary-dark);
}

.segments__item:disabled {
  opacity: 0.5;
  cursor: default;
}
</style>
