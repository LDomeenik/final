<!--
냉장고 화면의 "재료 넣기" 창입니다 (INV-03).
재료를 검색해 고르면 아래 표에 한 줄씩 추가되고, 저장하면 한 번의 요청으로 모두 넣습니다.
저장에 성공하면 saved 이벤트로 만든 재고 목록을 부모에 보내고, 실패하면 줄마다 에러를 보여 줍니다.
-->

<template>
  <BaseModal
    :open="open"
    title="재료 넣기"
    width="960px"
    :closable="!isSaving"
    @close="emit('close')"
  >
    <!-- 재료 검색: 20개를 다 채우면 숨김 -->
    <IngredientSearch v-if="rows.length < MAX_ROWS" @select="addRow" />
    <p v-else class="add-items__notice">재료는 한 번에 {{ MAX_ROWS }}개까지 넣을 수 있어요.</p>

    <!-- 넣을 재료 표 -->
    <div v-if="rows.length" class="add-items__table">
      <!-- 칸 제목 (AddItemRow의 칸 너비 비율과 같게) -->
      <div class="add-items__head">
        <span>재료</span>
        <span>수량</span>
        <span>보관 위치</span>
        <span>구매일</span>
        <span>가격 (선택)</span>
        <span />
      </div>

      <AddItemRow
        v-for="(row, index) in rows"
        :key="row.key"
        v-model="rows[index]"
        :errors="errorsByKey[row.key]"
        @remove="removeRow(index)"
      />
    </div>
    <p v-else class="add-items__empty">위에서 재료를 검색해 골라 주세요.</p>

    <!-- 줄에 속하지 않는 에러 (건수 초과, 연결 오류 등) -->
    <p v-if="generalError" class="add-items__error">{{ generalError }}</p>

    <template #footer>
      <BaseButton variant="outline" :disabled="isSaving" @click="emit('close')">취소</BaseButton>
      <BaseButton :disabled="!rows.length || isSaving" @click="save">
        {{
          isSaving ? '넣는 중...' : rows.length ? `냉장고에 ${rows.length}개 넣기` : '냉장고에 넣기'
        }}
      </BaseButton>
    </template>
  </BaseModal>
</template>

<script setup>
import { ref, watch } from 'vue'

import { createInventoryItems } from '@/api/inventory'
import { todayString } from '@/utils/format'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseModal from '@/components/common/BaseModal.vue'
import AddItemRow from '@/components/fridge/AddItemRow.vue'
import IngredientSearch from '@/components/fridge/IngredientSearch.vue'

const props = defineProps({
  // 창 열림 여부
  open: { type: Boolean, default: false },
})

const emit = defineEmits(['close', 'saved'])

// 한 번에 넣을 수 있는 최대 건수 (API 명세: 1~20건)
const MAX_ROWS = 20

// 상태
const rows = ref([]) // 넣을 재료 줄 목록
const errorsByKey = ref({}) // 줄별 에러 { 줄 key: { quantity: '...' } }
const generalError = ref('') // 줄에 속하지 않는 에러
const isSaving = ref(false) // 저장 요청 중

// 줄마다 붙이는 고유 번호 (v-for의 key, 줄을 지워도 번호가 겹치지 않게 계속 증가)
let nextKey = 1

// 창이 열릴 때마다 처음 상태로 (닫을 때 지우면 닫히는 동안 내용이 사라져 보임)
watch(
  () => props.open,
  (isOpen) => {
    if (!isOpen) return
    rows.value = []
    errorsByKey.value = {}
    generalError.value = ''
  },
)

// 검색에서 고른 재료로 새 줄 만들기 (기본값: 수량 1, 기본 보관 위치, 오늘)
function addRow(ingredient) {
  rows.value.push({
    key: nextKey++,
    ingredient,
    quantity: 1,
    storage: ingredient.default_storage,
    purchase_date: todayString(),
    price: '',
  })
}

// 줄 지우기
function removeRow(index) {
  const [removed] = rows.value.splice(index, 1)
  delete errorsByKey.value[removed.key] // 지운 줄의 에러도 함께 지움
}

// 화면의 줄 → API 요청 형식
function toPayload(row) {
  const payload = {
    ingredient_id: row.ingredient.ingredient_id,
    storage: row.storage,
    price: row.price === '' ? null : row.price, // 비워 두면 가격 미입력(null)
  }
  // 구매일을 지웠으면 보내지 않음 (서버가 오늘로 채움, 빈 글자를 보내면 날짜 형식 에러)
  if (row.purchase_date) payload.purchase_date = row.purchase_date
  // presence 재료는 수량을 보내지 않음, 비운 수량은 null로 보내 서버가 "수량을 입력해 주세요."로 알려 줌
  if (row.ingredient.quantity_mode !== 'presence') {
    payload.quantity = row.quantity === '' ? null : row.quantity
  }
  return payload
}

// 서버 에러 fields → 줄별 에러로 나누기
// fields 예: { "items.1.quantity": ["수량은 0보다 커야 해요."], "items": ["재료는 1~20개까지..."] }
function applyFieldErrors(fields) {
  const byKey = {}
  const others = []

  for (const [path, messages] of Object.entries(fields)) {
    const [top, index, field] = path.split('.') // "items.1.quantity" -> ["items", "1", "quantity"]
    const row = rows.value[Number(index)]

    // 줄의 칸 에러: 그 줄의 key 아래에 칸 이름으로 저장
    if (top === 'items' && row && field) {
      byKey[row.key] = { ...byKey[row.key], [field]: messages[0] }
    } else {
      others.push(messages[0])
    }
  }

  errorsByKey.value = byKey
  generalError.value = others.join(' ')
}

// 저장
async function save() {
  if (isSaving.value) return // 두 번 눌러도 요청은 한 번만
  isSaving.value = true
  errorsByKey.value = {}
  generalError.value = ''

  try {
    const data = await createInventoryItems(rows.value.map(toPayload))
    emit('saved', data.created_items)
  } catch (error) {
    if (error.fields) {
      applyFieldErrors(error.fields)
      if (!generalError.value) generalError.value = '표시된 칸을 확인해 주세요.'
    } else {
      generalError.value = error.message
    }
  } finally {
    isSaving.value = false
  }
}
</script>

<style scoped>
.add-items__table {
  margin-top: 16px;
  max-height: 50vh; /* 줄이 많으면 표 안에서 스크롤 */
  overflow-y: auto;
}

/* 칸 제목: AddItemRow의 grid-template-columns와 같은 비율 */
.add-items__head {
  display: grid;
  grid-template-columns:
    minmax(0, 1.6fr) minmax(0, 0.9fr) minmax(0, 0.9fr) minmax(0, 1.2fr) minmax(0, 1fr)
    36px; /* AddItemRow와 같은 비율, minmax(0, ...)은 내용이 길어도 비율을 지키게 함 */
  gap: 12px;
  padding-bottom: 8px;
  border-bottom: 1px solid var(--color-border);
  font-size: 13px;
  color: var(--color-text-muted);
}

.add-items__empty,
.add-items__notice {
  margin: 24px 0 8px;
  text-align: center;
  color: var(--color-text-muted);
}

.add-items__error {
  margin: 12px 0 0;
  font-size: 14px;
  color: var(--color-warning);
}
</style>
