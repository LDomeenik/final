<!--
  캡처 확인 화면입니다. (INV-01·02, 로그인 필요)
  AI가 읽은 품목을 확인·수정한 뒤 저장하면 내 재료에 들어갑니다.
  - 구매일 수정, 품목마다 넣기/제외, 냉동 여부, 재료 바꾸기 → "재료 N개 넣기"로 한 번에 저장 (confirm)
  - 같은 주문으로 보이면(possible_duplicate_order) 방금 넣은 재료를 취소할지 물어봄
  - 이미 저장한 캡처는 등록된 품목을 잠그고, 빠뜨린 품목만 골라 추가 (add-items)
  - 넣기로 한 재료는 옆의 작은 냉장고(MiniFridge)에 바로 들어가 보임
  - 여러 장을 올렸으면 주소의 batch 순서대로 한 장씩 확인 (/captures/12?batch=12,13,14)
    앞 캡처에서 이미 넣은 상품은 체크를 끈 채로 시작 (긴 주문을 나눠 찍으면 겹치기 때문)
  - 새로고침해도 GET /captures/{id}/로 다시 그림
-->
<template>
  <section class="capture-page mx-auto" :class="{ 'has-items': hasItems }">
    <p v-if="isLoading" class="text-body-secondary text-center py-5" role="status">
      불러오는 중이에요.
    </p>
    <div v-else-if="loadError" class="text-center py-5">
      <p class="alert alert-danger" role="alert">{{ loadError }}</p>
      <BaseButton variant="outline" :to="{ name: 'fridge' }">내 재료로</BaseButton>
    </div>

    <template v-else>
      <p v-if="batchIds.length > 1" class="fw-bold text-primary mb-1" role="status">
        캡처 {{ batchIds.length }}장 중 {{ batchIndex + 1 }}번째
      </p>
      <h1 class="mb-1">
        {{ canEdit && hasItems ? '냉장고에 넣을 재료를 확인해 주세요' : '캡처에서 읽은 재료' }}
      </h1>
      <p v-if="canEdit && hasItems" class="text-body-secondary mb-0">
        캡처를 AI가 읽은 결과예요. 틀린 재료는 바꾸고, 안 넣을 재료는 체크를 꺼 주세요.
      </p>

      <div class="columns">
        <div class="receipt">
          <div class="receipt-head">
            <h2 class="mb-0">{{ platformLabel }}</h2>
            <!-- 구매일: 저장한 캡처는 처음 저장한 날짜 그대로 -->
            <p v-if="isConfirmed" class="text-body-secondary mb-0">
              구매일 {{ capture.purchase_date }}
            </p>
            <div v-else-if="hasItems" class="receipt-date">
              <label for="purchase-date">구매일</label>
              <input
                id="purchase-date"
                v-model="purchaseDate"
                type="date"
                :max="today"
                :class="['form-control', { 'is-invalid': dateError }]"
                :disabled="isSaving"
              />
            </div>
          </div>
          <p v-if="dateError" class="small text-danger mt-2 mb-0" role="alert">{{ dateError }}</p>
          <p
            v-else-if="canEdit && hasItems && !capture.purchase_date"
            class="small text-body-secondary mt-2 mb-0"
          >
            주문일을 찾지 못해 {{ isDateFromEarlier ? '앞 캡처의 구매일로' : '오늘로' }} 넣었어요.
            다르면 바꿔 주세요.
          </p>

          <!-- 인식 실패: 다시 시도 -->
          <div v-if="capture.status === 'failed'" class="py-4">
            <p class="mb-3">{{ capture.error_message }}</p>
            <BaseButton size="sm" :disabled="isRetrying" @click="retry">
              {{ isRetrying ? '다시 읽는 중…' : '다시 시도' }}
            </BaseButton>
          </div>

          <!-- 품목 없음 -->
          <p v-else-if="!hasItems" class="py-4 mb-0">
            캡처에서 상품을 찾지 못했어요. 상품 목록이 보이게 다시 캡처하거나, 내 재료 화면에서 직접
            넣어 주세요.
          </p>

          <!-- 확인·수정 (저장한 캡처는 등록된 품목이 잠김) -->
          <template v-else>
            <p v-if="isConfirmed" class="receipt-notice">
              {{
                isAllRegistered
                  ? '모든 품목이 이미 내 재료에 등록되어 있어요.'
                  : '이미 저장한 캡처예요. 빠뜨린 재료가 있으면 골라서 추가해 주세요.'
              }}
            </p>
            <ul class="list-unstyled mb-0">
              <CaptureItemRow
                v-for="(row, index) in rows"
                :key="row.id"
                v-model="rows[index]"
                :error="rowErrors[row.id]"
                :disabled="isSaving"
              />
            </ul>
          </template>

          <!-- 원본 캡처 -->
          <details v-if="capture.image_url" class="receipt-original">
            <summary>올린 캡처 보기</summary>
            <img :src="capture.image_url" alt="올린 캡처" class="img-fluid rounded-3 mt-2" />
          </details>
        </div>

        <div class="side">
          <!-- 이번에 넣을 재료가 들어갈 자리를 바로 보여 줌 -->
          <MiniFridge
            v-if="showSave"
            :freezer="fridgeItems.freezer"
            :cold="fridgeItems.cold"
            empty-text="넣을 재료가 없어요"
          />

          <p v-if="saveError" class="alert alert-danger mt-3 mb-0" role="alert">{{ saveError }}</p>

          <div class="action-panel mt-md-4">
            <template v-if="showSave">
              <p v-if="unselectedCount > 0" class="small text-center mb-0" role="status">
                재료를 고르지 않은 품목이 {{ unselectedCount }}개 있어요. 고르거나 체크를 꺼 주세요.
              </p>
              <BaseButton size="lg" class="save-button" :disabled="!canSave" @click="save">
                {{ saveLabel }}
              </BaseButton>
            </template>
            <BaseButton
              :class="{ 'back-button': showSave }"
              variant="outline"
              size="lg"
              :to="nextLink ?? { name: 'fridge' }"
              :replace="nextLink !== null"
              :disabled="isSaving"
            >
              {{ backLabel }}
            </BaseButton>
          </div>
        </div>
      </div>
    </template>

    <!-- 같은 주문 확인 창 (이미 저장된 뒤라서, 취소하면 방금 넣은 재료를 되돌림) -->
    <BaseModal
      :open="duplicateEventIds.length > 0"
      title="같은 주문을 또 넣은 것 같아요"
      :closable="!isReverting"
      @close="keepDuplicate"
    >
      <p class="mb-0">
        구매일과 품목이 같은 캡처를 전에 저장했어요. 방금 넣은 재료
        {{ duplicateEventIds.length }}개를 취소할까요?
      </p>
      <template #footer>
        <BaseButton variant="outline" :disabled="isReverting" @click="keepDuplicate">
          그대로 두기
        </BaseButton>
        <BaseButton :disabled="isReverting" @click="revertDuplicate">
          {{ isReverting ? '취소하는 중…' : '방금 넣은 재료 취소' }}
        </BaseButton>
      </template>
    </BaseModal>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { addCaptureItems, confirmCapture, fetchCapture, retryCapture } from '@/api/captures'
import { searchIngredientGroups } from '@/api/ingredients'
import { revertEvents } from '@/api/inventory'
import CaptureItemRow from '@/components/capture/CaptureItemRow.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseModal from '@/components/common/BaseModal.vue'
import MiniFridge from '@/components/fridge/MiniFridge.vue'
import { useToastStore } from '@/stores/toast'
import { earnedBadgeText } from '@/utils/badge'
import { lidColor } from '@/utils/chips'
import { todayString } from '@/utils/format'

const PLATFORM_LABELS = {
  coupang: '쿠팡',
  kurly: '컬리',
  emart: '이마트',
  naver: '네이버',
  other: '기타 구매처',
}

const route = useRoute()
const router = useRouter()
const toast = useToastStore()
const captureId = computed(() => Number(route.params.id))
const today = todayString()

// 함께 올린 캡처 번호 (한 장이면 빈 배열)
const batchIds = computed(() => {
  const ids = String(route.query.batch ?? '')
    .split(',')
    .map(Number)
    .filter((id) => Number.isInteger(id) && id > 0)
  return ids.includes(captureId.value) ? ids : []
})
const batchIndex = computed(() => batchIds.value.indexOf(captureId.value))

// 다음에 확인할 캡처의 주소 (마지막이거나 한 장이면 null)
const nextLink = computed(() => {
  const id = batchIds.value[batchIndex.value + 1]
  return id ? { name: 'capture-review', params: { id }, query: route.query } : null
})

// 서버 응답
const capture = ref(null)
const earlierCaptures = ref([]) // 함께 올린 캡처 중 앞에서 저장한 것

// 사용자가 고치는 값 (저장할 때 한 번에 보냄)
const purchaseDate = ref('')
const rows = ref([]) // [{ id, productName, isIncluded, isRegistered, isFrozen, isOverlap, isUnmatched, choice }]

// 화면 상태
const isLoading = ref(true)
const isRetrying = ref(false)
const isSaving = ref(false)
const isReverting = ref(false)
const loadError = ref('')
const saveError = ref('') // 칸에 속하지 않는 저장 에러
const dateError = ref('')
const rowErrors = ref({}) // { 품목 id: 문구 }
const earnedBadges = ref([]) // 저장하고 받은 뱃지 (토스트에 함께 표시)
const duplicateEventIds = ref([]) // 같은 주문 경고가 왔을 때 방금 넣은 이벤트 (비어 있으면 창 닫힘)

const hasItems = computed(() => rows.value.length > 0)
const canEdit = computed(() => capture.value?.status === 'recognized')
const isConfirmed = computed(() => capture.value?.status === 'confirmed')
const platformLabel = computed(() => PLATFORM_LABELS[capture.value?.platform] ?? '구매처 모름')

// 이번에 넣을 품목 (이미 등록된 품목은 체크되어 있어도 빼고 셈)
const newRows = computed(() => rows.value.filter((row) => row.isIncluded && !row.isRegistered))
const unselectedCount = computed(() => newRows.value.filter((row) => !row.choice).length)
const isAllRegistered = computed(() => rows.value.every((row) => row.isRegistered))

// 저장 버튼: 처음 확인할 때, 또는 저장한 캡처에 넣을 수 있는 품목이 남아 있을 때
const showSave = computed(
  () => rows.value.length > 0 && (canEdit.value || (isConfirmed.value && !isAllRegistered.value)),
)
const canSave = computed(() => {
  if (isSaving.value || unselectedCount.value > 0) return false
  return isConfirmed.value ? newRows.value.length > 0 : Boolean(purchaseDate.value)
})
const saveLabel = computed(() => {
  const count = newRows.value.length
  if (isSaving.value) return '저장하는 중…'
  if (nextLink.value && !isConfirmed.value) {
    return count > 0 ? `재료 ${count}개 넣고 다음 캡처로` : '넣을 재료 없이 다음 캡처로'
  }
  if (isConfirmed.value)
    return count > 0 ? `재료 ${count}개 추가로 넣기` : '추가할 재료를 골라 주세요'
  return count > 0 ? `재료 ${count}개 넣기` : '넣을 재료 없이 마치기'
})

const backLabel = computed(() => {
  if (nextLink.value) return showSave.value ? '건너뛰기' : '다음 캡처로'
  return canEdit.value && showSave.value ? '나중에 하기' : '내 재료로'
})

// 구매일을 못 읽어서 앞 캡처의 구매일로 시작했는지 (한 주문을 나눠 찍은 경우)
const isDateFromEarlier = computed(
  () => !capture.value.purchase_date && earlierCaptures.value.length > 0,
)

// 작은 냉장고에 보여 줄 재료 (같은 재료를 여러 개 사도 통은 하나)
const categoryByName = ref({}) // { 재료 그룹 이름: 분류 } (뚜껑 색)
const fridgeItems = computed(() => {
  const freezer = new Map()
  const cold = new Map()
  for (const row of newRows.value) {
    if (!row.choice) continue
    const { name } = row.choice
    const room = row.isFrozen ? freezer : cold
    room.set(name, { key: name, name, lid: lidColor(categoryByName.value[name], row.isFrozen) })
  }
  return { freezer: [...freezer.values()], cold: [...cold.values()] }
})

// 캡처 응답에는 재료 분류가 없어서 재료 그룹 목록에서 찾음 (실패하면 뚜껑이 모두 회색)
async function loadCategories() {
  try {
    for (const group of await searchIngredientGroups()) {
      categoryByName.value[group.group_name] = group.category
    }
  } catch {
    // 뚜껑 색은 꾸밈이라 안내하지 않음
  }
}

loadCategories()

// 다음 캡처로 넘어가면 같은 화면에서 번호만 바뀌므로, 번호가 바뀔 때마다 처음부터 불러옴
watch(captureId, load, { immediate: true })

async function load() {
  const id = captureId.value
  if (!id) return // 다른 화면으로 떠나는 중 (주소에 번호가 없음)

  isLoading.value = true
  loadError.value = ''
  saveError.value = ''
  dateError.value = ''
  rowErrors.value = {}
  try {
    const [data, earlier] = await Promise.all([fetchCapture(id), fetchEarlier()])
    if (id !== captureId.value) return
    earlierCaptures.value = earlier
    setCapture(data)
  } catch (error) {
    if (id !== captureId.value) return
    loadError.value =
      error.status === 404 ? '캡처를 찾을 수 없어요.' : error.message || '불러오지 못했어요.'
  } finally {
    if (id === captureId.value) isLoading.value = false
  }
}

// 앞에서 저장한 캡처 (겹치는 상품과 구매일을 맞춰 보는 용도라, 못 불러온 것은 빼고 진행)
async function fetchEarlier() {
  const ids = batchIds.value.slice(0, Math.max(batchIndex.value, 0))
  const results = await Promise.allSettled(ids.map((id) => fetchCapture(id)))
  return results
    .filter(({ status, value }) => status === 'fulfilled' && value.status === 'confirmed')
    .map(({ value }) => value)
}

// 앞 캡처에서 이미 넣은 상품인지 (같은 구매일에 같은 상품명)
function isInEarlier(productName) {
  return earlierCaptures.value.some(
    (earlier) =>
      earlier.purchase_date === purchaseDate.value &&
      earlier.items.some((item) => item.is_registered && item.raw_product_name === productName),
  )
}

// 서버 응답 → 고칠 수 있는 값
// - 처음 확인: 식재료가 아니거나 맞는 재료를 찾지 못한 품목(과자·즉석식품 등)은 체크를 끈 채로 시작
//   앞 캡처에서 이미 넣은 상품도 체크를 끈 채로 시작 (두 번 넣지 않게)
// - 저장한 캡처: 등록된 품목만 체크(잠김), 빠뜨린 품목은 체크를 끈 채로 시작
function setCapture(data) {
  capture.value = data
  purchaseDate.value = data.purchase_date ?? earlierCaptures.value.at(-1)?.purchase_date ?? today
  rows.value = data.items.map((item) => {
    const ingredient = item.confirmed_ingredient ?? item.predicted_ingredient
    const isOverlap = data.status !== 'confirmed' && isInEarlier(item.raw_product_name)
    const isStartIncluded = item.is_food && ingredient !== null && !isOverlap
    return {
      id: item.capture_item_id,
      productName: item.raw_product_name,
      isIncluded: data.status === 'confirmed' ? item.is_registered : isStartIncluded,
      isRegistered: item.is_registered,
      isFrozen: item.is_frozen,
      isOverlap,
      isUnmatched: item.is_food && ingredient === null,
      choice: ingredient && {
        ingredientId: ingredient.ingredient_id,
        name: ingredient.group_name,
      },
    }
  })
}

async function retry() {
  isRetrying.value = true
  try {
    setCapture(await retryCapture(captureId.value))
  } catch (error) {
    capture.value = { ...capture.value, error_message: error.message }
  } finally {
    isRetrying.value = false
  }
}

// 화면의 줄 → API 요청 형식 (예측 그대로면 ingredient_id, 검색으로 골랐으면 group_id)
function toPayload(row) {
  const { ingredientId, groupId } = row.choice
  return {
    capture_item_id: row.id,
    is_frozen: row.isFrozen,
    ...(groupId ? { group_id: groupId } : { ingredient_id: ingredientId }),
  }
}

// 처음 저장: 제외한 품목까지 모두 보냄
function confirmAll() {
  const items = rows.value.map((row) =>
    row.isIncluded
      ? { ...toPayload(row), is_excluded: false }
      : { capture_item_id: row.id, is_excluded: true },
  )
  return confirmCapture(captureId.value, purchaseDate.value, items)
}

async function save() {
  if (!canSave.value) return
  isSaving.value = true
  saveError.value = ''
  dateError.value = ''
  rowErrors.value = {}

  try {
    // 저장한 캡처면 새로 고른 품목만 추가
    if (isConfirmed.value) {
      const added = await addCaptureItems(captureId.value, newRows.value.map(toPayload))
      finish(added.created_items.length, added.badges_earned)
      return
    }

    const data = await confirmAll()
    earnedBadges.value = data.badges_earned
    if (data.warnings.includes('possible_duplicate_order')) {
      duplicateEventIds.value = data.created_items.map((item) => item.event_id)
      return
    }
    finish(data.created_items.length, earnedBadges.value)
  } catch (error) {
    await showSaveError(error)
  } finally {
    isSaving.value = false
  }
}

// 저장 실패: 400은 칸 아래에, 409(다른 탭에서 이미 저장)는 최신 상태로 다시 그림
async function showSaveError(error) {
  if (error.status === 409) {
    toast.show(error.message, { type: 'warning' })
    try {
      setCapture(await fetchCapture(captureId.value))
    } catch {
      saveError.value = error.message
    }
    return
  }

  // fields 예: { "purchase_date": [...], "items.1.group_id": [...], "items": [...] }
  // items의 번호는 보낸 목록의 순서 (추가 등록은 새로 고른 품목만 보냄)
  const sent = isConfirmed.value ? newRows.value : rows.value
  const others = []
  for (const [path, messages] of Object.entries(error.fields ?? {})) {
    const [top, index] = path.split('.')
    if (top === 'purchase_date') dateError.value = messages[0]
    else if (top === 'items' && index !== undefined) rowErrors.value[sent[index].id] = messages[0]
    else others.push(messages[0])
  }
  saveError.value = others.join(' ') || error.message || '저장하지 못했어요.'
}

// 이 캡처를 마치고 이동
function finish(count, badges) {
  const message = count > 0 ? `재료 ${count}개를 넣었어요.` : '캡처 확인을 마쳤어요.'
  toast.show(message + earnedBadgeText(badges), { type: 'success' })
  goNext()
}

// 다음 캡처로, 마지막이면 내 재료로 (replace: 뒤로 가기로 끝난 확인 화면에 돌아오지 않게)
function goNext() {
  router.replace(nextLink.value ?? { name: 'fridge' })
}

// 같은 주문이지만 그대로 두기
function keepDuplicate() {
  const count = duplicateEventIds.value.length
  duplicateEventIds.value = []
  finish(count, earnedBadges.value)
}

// 방금 넣은 재료 취소 (칩 되돌리기와 같은 API)
async function revertDuplicate() {
  if (isReverting.value) return
  isReverting.value = true
  try {
    await revertEvents(duplicateEventIds.value)
    duplicateEventIds.value = []
    toast.show('방금 넣은 재료를 취소했어요.')
    goNext()
  } catch (error) {
    toast.show(error.message || '취소하지 못했어요.', { type: 'warning' })
  } finally {
    isReverting.value = false
  }
}
</script>

<style scoped>
.capture-page {
  max-width: 560px;
}

.capture-page.has-items {
  max-width: 1120px;
}

/* 왼쪽 영수증, 오른쪽 냉장고 */
.columns {
  display: grid;
  gap: 28px;
  margin-top: 28px;
}

/* 영수증 */
.receipt {
  position: relative;
  padding: 26px 28px 24px;
  background: var(--color-surface);
  filter: drop-shadow(0 1px 1px rgb(37 34 30 / 12%)) drop-shadow(0 10px 18px rgb(37 34 30 / 8%));
}

/* 아래쪽 톱니: 아래로 뾰족한 삼각형을 가로로 반복 */
.receipt::after {
  position: absolute;
  top: 100%;
  right: 0;
  left: 0;
  height: 9px;
  background: conic-gradient(from -45deg at 50% 100%, var(--color-surface) 90deg, transparent 0) 0
    0 / 18px 9px;
  content: '';
}

.receipt-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  min-height: 48px;
  padding-bottom: 18px;
  border-bottom: 2px dashed var(--color-border-strong);
}

.receipt-date {
  display: flex;
  align-items: center;
  gap: 10px;
  color: var(--color-text-muted);
  font-size: 14px;
  font-weight: 600;
}

.receipt-date .form-control {
  width: 160px;
}

.receipt-notice {
  margin: 16px 0 4px;
  padding: 12px 16px;
  border-radius: var(--radius-md);
  background: var(--color-mint);
}

.receipt-original summary {
  padding: 12px 0;
  color: var(--color-text-sub);
  font-size: 14px;
  font-weight: 600;
}

@media (min-width: 768px) {
  .has-items .columns {
    grid-template-columns: minmax(0, 1fr) minmax(300px, 400px);
    align-items: start;
    gap: 48px;
  }

  .has-items .side {
    position: sticky;
    top: 24px;
  }
}

/* 휴대폰 너비: 버튼이 화면 아래에 붙음 */
@media (max-width: 767.98px) {
  .capture-page {
    padding-bottom: 96px;
  }

  .columns {
    margin-top: 18px;
  }

  .receipt {
    margin: 0 -8px;
    padding: 18px 16px 20px;
  }

  .receipt-date .form-control {
    width: 146px;
    padding: 0 10px;
    height: 44px;
  }

  .action-panel:not(:has(.save-button)) {
    grid-template-columns: 1fr;
  }

  /* 나중에 하기는 왼쪽, 저장은 오른쪽 */
  .back-button {
    order: -1;
    padding: 0 16px;
    font-size: 15px;
  }

  .action-panel p {
    order: -2;
  }
}
</style>
