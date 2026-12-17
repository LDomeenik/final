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
        <dd>
          {{ storageText }}
          <!-- 옮길 다른 위치가 있을 때만 (예: 간장은 냉장·실온, 계란은 냉장만) -->
          <button
            v-if="canEdit && detail.available_storages.length > 1"
            type="button"
            class="info__action"
            :disabled="updating"
            @click="emit('move')"
          >
            옮기기
          </button>
        </dd>
      </div>
      <div class="info__row">
        <dt>구매일</dt>
        <dd>{{ formatDate(detail.purchase_date) }}</dd>
      </div>
      <div class="info__row">
        <dt>예상 소비기한</dt>
        <!-- 보기: 날짜 + 배지 + 수정 버튼 -->
        <dd v-if="editing !== 'expiry'">
          {{ formatDate(detail.expiry.expected_date) }}
          <ExpiryBadge :expiry="detail.expiry" size="sm" class="info__badge" />
          <span v-if="detail.expiry.source === 'manual'" class="info__sub">(직접 수정)</span>
          <button
            v-if="canEdit"
            type="button"
            class="info__action"
            :disabled="updating"
            @click="startEdit('expiry')"
          >
            수정
          </button>
        </dd>

        <!-- 수정: 오늘 이후 날짜만 -->
        <dd v-else class="edit">
          <input
            v-model="expiryDraft"
            type="date"
            :min="today"
            class="edit__input"
            aria-label="예상 소비기한"
          />
          <button
            type="button"
            class="info__action"
            :disabled="updating || !expiryDraft"
            @click="emit('update', { expected_expiry_date: expiryDraft })"
          >
            저장
          </button>
          <button type="button" class="edit__cancel" @click="cancelEdit">취소</button>
          <p class="edit__hint">직접 정한 날짜는 보관 위치를 바꿔도 그대로 유지돼요.</p>
        </dd>
      </div>
      <div class="info__row">
        <dt>남은 양</dt>
        <dd>{{ quantityText }}</dd>
      </div>
      <!-- 개봉 개념이 있는 재료만 (예: 우유, 두부) -->
      <div v-if="detail.has_opened_days" class="info__row">
        <dt>개봉</dt>
        <dd>
          {{ detail.is_opened ? `${formatDate(detail.opened_at)} 개봉` : '안 함' }}
        </dd>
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
import { computed, ref, watch } from 'vue'

import ExpiryBadge from '@/components/common/ExpiryBadge.vue'
import { getZoneLabel } from '@/utils/fridge'
import { formatDate, formatDateTime, formatPrice, todayString } from '@/utils/format'

const props = defineProps({
  // 재고 상세 (GET /inventory-items/{item_id}/ 응답)
  detail: {
    type: Object,
    required: true,
  },
  // 수정 요청 중 (버튼 잠금, 부모가 내려 줌)
  updating: {
    type: Boolean,
    default: false,
  },
})

// update: 수정할 내용 (예: { expected_expiry_date: '2026-12-20' }) / move: 옮기기 창 열기 요청
// API 호출과 창은 FridgeView에서
const emit = defineEmits(['update', 'move'])

// 수정 버튼을 보여 줄지: 아직 처리되지 않은(active) 재고만
const canEdit = computed(() => props.detail.status === 'active')

// 수정 중인 줄: 'expiry' | null
const editing = ref(null)
const expiryDraft = ref('') // 입력 중인 소비기한 'YYYY-MM-DD'
const today = todayString() // 날짜 선택칸의 최솟값 (지난 날짜 막기)

// 수정 시작: 입력칸을 지금 값으로 채움
function startEdit(field) {
  if (field === 'expiry') expiryDraft.value = props.detail.expiry.expected_date
  editing.value = field
}

// 수정 취소
function cancelEdit() {
  editing.value = null
}

// 새 상세가 오면(수정 성공, 다른 구매 건 선택) 수정 모드 닫기, 실패하면 입력칸을 그대로 둠
watch(
  () => props.detail,
  () => {
    editing.value = null
  },
)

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

// 보관 위치: '냉장 선반, 채소칸, 냉동'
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

/* 소비기한 배지와 날짜 사이 간격 (모양은 ExpiryBadge) */
.info__badge {
  margin-left: 6px; /* 날짜와 배지 사이 */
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

/* 정보 줄 안의 작은 글자 버튼 (개봉했어요, 수정) */
.info__action {
  margin-left: 8px;
  padding: 2px 8px;
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  font-size: 12px;
  font-weight: 600;
  color: var(--color-primary-dark);
  cursor: pointer;
}

.info__action:disabled {
  opacity: 0.5;
  cursor: default;
}

/* 수정 중인 줄: 입력·버튼을 오른쪽에 한 줄로, 안내는 아래 줄 */
.edit {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  align-items: center;
  gap: 6px;
}

.edit__input {
  padding: 4px 8px;
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-sm);
  font-size: 14px;
}

.edit__cancel {
  border: none;
  background: none;
  font-size: 12px;
  color: var(--color-text-muted);
  cursor: pointer;
}

.edit__hint {
  flex-basis: 100%;
  margin: 0;
  font-size: 12px;
  font-weight: 400;
  color: var(--color-text-muted);
}
</style>
