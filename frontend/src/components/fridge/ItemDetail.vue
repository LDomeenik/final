<!--
  상세 서랍 안의 구매 건 한 건 상세입니다.
  재고 상세 API(GET /inventory-items/{item_id}/) 응답을 받아 정보와 변경 이력을 보여 줍니다.
-->
<template>
  <div class="item-detail">
    <!-- 이미 처리된 재고 (다 씀·버림 등): 정보만 보여 줌 -->
    <p v-if="detail.status !== 'active'" class="item-detail__notice">{{ statusNotice }}</p>

    <!-- 정보 -->
    <dl class="info">
      <div class="info__row">
        <dt>보관 위치</dt>
        <dd>{{ storageText }}</dd>
      </div>
      <div class="info__row">
        <dt>구매일</dt>
        <dd>{{ formatDate(detail.purchase_date) }}</dd>
      </div>
      <div class="info__row">
        <dt>예상 소비기한</dt>
        <dd>
          {{ formatDate(detail.expiry.expected_date) }}
          <span :class="['info__badge', `info__badge--${badge.type}`]">{{ badge.text }}</span>
          <span v-if="detail.expiry.source === 'manual'" class="info__sub">(직접 수정)</span>
        </dd>
      </div>
      <div class="info__row">
        <dt>남은 양</dt>
        <dd>{{ quantityText }}</dd>
      </div>
      <!-- 개봉 개념이 있는 재료만 (예: 우유, 두부) -->
      <div v-if="detail.has_opened_days" class="info__row">
        <dt>개봉</dt>
        <dd>{{ detail.is_opened ? `${formatDate(detail.opened_at)} 개봉` : '안 함' }}</dd>
      </div>
      <div class="info__row">
        <dt>구매 가격</dt>
        <dd>{{ formatPrice(detail.purchase_price) || '가격 미입력' }}</dd>
      </div>
      <div class="info__row">
        <dt>남은 가치</dt>
        <dd>{{ formatPrice(detail.remaining_value) || '가격 미입력' }}</dd>
      </div>
    </dl>

    <!-- 변경 이력 (최신순) -->
    <section class="history">
      <h3 class="history__title">이력</h3>
      <ul class="history__list">
        <li v-for="event in detail.events" :key="event.event_id" class="history__row">
          <span class="history__time">{{ formatDateTime(event.created_at) }}</span>
          <span class="history__label">{{ getEventLabel(event.event_type) }}</span>
          <span class="history__delta">{{ formatQuantityDelta(event.quantity_delta) }}</span>
        </li>
      </ul>
    </section>
  </div>
</template>

<script setup>
import { computed } from 'vue'

import { getExpiryBadge } from '@/utils/expiry'
import { getZoneLabel } from '@/utils/fridge'
import { formatDate, formatDateTime, formatPrice } from '@/utils/format'

const props = defineProps({
  // 재고 상세 (GET /inventory-items/{item_id}/ 응답)
  detail: {
    type: Object,
    required: true,
  },
})

// 이력의 이벤트 종류 -> 화면 이름 (데이터 명세서 inventory_event.event_type)
const EVENT_LABELS = {
  created: '등록',
  opened: '개봉',
  adjusted: '남은 양 수정',
  storage_changed: '보관 위치 변경',
  split: '나눠 옮김',
  used_up: '다 씀',
  discarded: '버림',
  consumed: '요리에 사용',
  shared: '나눔',
  reverted: '취소',
}

// 처리된 재고의 안내 문구 (status -> 문구)
const STATUS_NOTICES = {
  used_up: '다 쓴 재료예요.',
  discarded: '버린 재료예요.',
  shared: '나눔한 재료예요.',
  cancelled: '등록을 취소한 재료예요.',
}

// 소비기한 배지 (목록과 같은 규칙)
const badge = computed(() => getExpiryBadge(props.detail.expiry))

// 보관 위치: '냉장 · 냉장 선반'
const storageText = computed(() => getZoneLabel(props.detail.zone))

// 남은 양: '2개 (처음 2개)', 있음/없음 재료는 '있음'
const quantityText = computed(() => {
  const { mode, remaining, initial, unit, text } = props.detail.quantity
  if (mode === 'presence') return text
  return `${remaining}${unit} (처음 ${initial}${unit})`
})

// 처리된 재고 안내
const statusNotice = computed(() => STATUS_NOTICES[props.detail.status] ?? '')

// 이벤트 종류 -> 화면 이름 (모르는 값이면 그대로)
function getEventLabel(eventType) {
  return EVENT_LABELS[eventType] ?? eventType
}

// 수량 변화: 2 -> '+2개', -150 -> '-150g', 있음/없음 재료(null) -> ''
function formatQuantityDelta(delta) {
  if (delta === null || delta === undefined) return ''
  const sign = delta > 0 ? '+' : ''
  return `${sign}${delta}${props.detail.quantity.unit ?? ''}`
}
</script>

<style scoped>
/* 처리된 재고 안내 */
.item-detail__notice {
  margin: 0 0 16px;
  padding: 10px 12px;
  border-radius: var(--radius-md);
  background: var(--color-surface-muted);
  font-size: 13px;
  color: var(--color-text-muted);
}

/* 정보: 왼쪽 항목 이름, 오른쪽 값 */
.info {
  margin: 0;
}

.info__row {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 0;
  border-bottom: 1px solid var(--color-border);
  font-size: 14px;
}

.info__row dt {
  color: var(--color-text-muted);
}

.info__row dd {
  margin: 0;
  font-weight: 600;
  text-align: right;
}

.info__sub {
  margin-left: 4px;
  font-size: 12px;
  font-weight: 400;
  color: var(--color-text-muted);
}

/* 소비기한 배지 (색 규칙은 FridgeZone 등과 같음) */
.info__badge {
  margin-left: 6px;
  padding: 2px 6px;
  border-radius: var(--radius-sm);
  font-size: 11px;
  font-weight: 700;
}

.info__badge--ok {
  background: var(--color-surface-muted);
  color: var(--color-text-muted);
}

.info__badge--expiring {
  background: var(--color-warning-bg);
  color: var(--color-warning-text);
}

.info__badge--expired {
  background: var(--color-warning);
  color: var(--color-surface); /* 흰 글자 */
}

/* 이력 */
.history {
  margin-top: 24px;
}

.history__title {
  margin: 0 0 10px;
  font-size: 13px;
  font-weight: 700;
  color: var(--color-text-muted);
}

.history__list {
  margin: 0;
  padding: 0;
  list-style: none;
}

/* 이력 한 줄: 시각 | 종류 | 수량 변화 */
.history__row {
  display: flex;
  gap: 10px;
  padding: 6px 0;
  font-size: 13px;
}

.history__time {
  color: var(--color-text-muted);
}

.history__label {
  flex: 1; /* 수량 변화를 오른쪽 끝으로 */
  font-weight: 600;
}
</style>
