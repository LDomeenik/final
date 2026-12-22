<!--
  캡처 확인 화면입니다. (INV-01·02, 로그인 필요)
  AI가 읽은 품목을 확인·수정한 뒤 저장하면 내 재료에 들어갑니다.
  - 구매일 수정, 품목마다 넣기/제외, 재료 바꾸기 → "재료 N개 넣기"로 한 번에 저장 (confirm)
  - 같은 주문으로 보이면(possible_duplicate_order) 방금 넣은 재료를 취소할지 물어봄
  - 이미 저장한 캡처는 읽기 전용, 새로고침해도 GET /captures/{id}/로 다시 그림
-->
<template>
  <section class="capture-page mx-auto">
    <p v-if="isLoading" class="text-body-secondary text-center py-5" role="status">
      불러오는 중이에요.
    </p>
    <div v-else-if="loadError" class="text-center py-5">
      <p class="alert alert-danger" role="alert">{{ loadError }}</p>
      <BaseButton variant="outline" :to="{ name: 'fridge' }">내 재료로</BaseButton>
    </div>

    <template v-else>
      <h1 class="h4 fw-bolder mb-1">캡처에서 읽은 재료</h1>
      <p class="text-body-secondary mb-3">
        {{ platformLabel }}
        <template v-if="canEdit"> · AI가 읽은 결과예요. 맞는지 확인해 주세요.</template>
        <template v-else-if="isConfirmed"> · 구매일 {{ capture.purchase_date }}</template>
      </p>

      <!-- 인식 실패: 다시 시도 -->
      <div v-if="capture.status === 'failed'" class="alert alert-warning">
        <p class="mb-2">{{ capture.error_message }}</p>
        <BaseButton size="sm" :disabled="isRetrying" @click="retry">
          {{ isRetrying ? '다시 읽는 중...' : '다시 시도' }}
        </BaseButton>
      </div>

      <!-- 이미 저장한 캡처: 읽기 전용 -->
      <template v-else-if="isConfirmed">
        <p class="alert alert-success">이미 내 재료에 저장한 캡처예요.</p>
        <ul class="list-group mb-3">
          <li
            v-for="item in capture.items"
            :key="item.capture_item_id"
            class="list-group-item d-flex align-items-center gap-2"
          >
            <span class="flex-grow-1 text-break">{{ item.raw_product_name }}</span>
            <span v-if="item.is_excluded" class="badge text-bg-light border">제외</span>
            <span v-else class="badge text-bg-success">
              {{ item.confirmed_ingredient.group_name }}
            </span>
          </li>
        </ul>
      </template>

      <!-- 품목 없음 -->
      <p v-else-if="rows.length === 0" class="bg-body-tertiary rounded-4 p-3">
        캡처에서 상품을 찾지 못했어요. 상품 목록이 보이게 다시 캡처하거나, 내 재료 화면에서 직접
        넣어 주세요.
      </p>

      <!-- 확인·수정 -->
      <template v-else>
        <div class="mb-3">
          <label for="purchase-date" class="form-label fw-bold">구매일</label>
          <input
            id="purchase-date"
            v-model="purchaseDate"
            type="date"
            :max="today"
            :class="['form-control', { 'is-invalid': dateError }]"
            :disabled="isSaving"
          />
          <div v-if="dateError" class="invalid-feedback">{{ dateError }}</div>
          <div v-else-if="!capture.purchase_date" class="form-text">
            주문일을 찾지 못해 오늘로 넣었어요. 다르면 바꿔 주세요.
          </div>
        </div>

        <ul class="list-group mb-3">
          <CaptureItemRow
            v-for="(row, index) in rows"
            :key="row.id"
            v-model="rows[index]"
            :error="rowErrors[index]"
            :disabled="isSaving"
          />
        </ul>
      </template>

      <!-- 원본 캡처 -->
      <details v-if="capture.image_url" class="mb-3">
        <summary class="small text-body-secondary">올린 캡처 보기</summary>
        <img :src="capture.image_url" alt="올린 캡처" class="img-fluid rounded-3 mt-2" />
      </details>

      <p v-if="saveError" class="alert alert-warning" role="alert">{{ saveError }}</p>

      <div class="d-grid gap-2">
        <template v-if="canEdit && rows.length > 0">
          <p v-if="unselectedCount > 0" class="small text-body-secondary text-center mb-0">
            재료를 고르지 않은 품목이 {{ unselectedCount }}개 있어요. 고르거나 체크를 꺼 주세요.
          </p>
          <BaseButton :disabled="!canSave" @click="save">{{ saveLabel }}</BaseButton>
        </template>
        <BaseButton variant="outline" :to="{ name: 'fridge' }" :disabled="isSaving">
          {{ canEdit && rows.length > 0 ? '나중에 하기' : '내 재료로' }}
        </BaseButton>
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
          {{ isReverting ? '취소하는 중...' : '방금 넣은 재료 취소' }}
        </BaseButton>
      </template>
    </BaseModal>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { confirmCapture, fetchCapture, retryCapture } from '@/api/captures'
import { revertEvents } from '@/api/inventory'
import CaptureItemRow from '@/components/capture/CaptureItemRow.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseModal from '@/components/common/BaseModal.vue'
import { useToastStore } from '@/stores/toast'
import { todayString } from '@/utils/format'

const PLATFORM_LABELS = {
  coupang: '쿠팡',
  kurly: '컬리',
  emart: '이마트',
  naver: '네이버',
  other: '기타',
}

const route = useRoute()
const router = useRouter()
const toast = useToastStore()
const captureId = Number(route.params.id)
const today = todayString()

// 서버 응답
const capture = ref(null)

// 사용자가 고치는 값 (저장할 때 한 번에 보냄)
const purchaseDate = ref('')
const rows = ref([]) // [{ id, productName, isIncluded, choice }]

// 화면 상태
const isLoading = ref(true)
const isRetrying = ref(false)
const isSaving = ref(false)
const isReverting = ref(false)
const loadError = ref('')
const saveError = ref('') // 칸에 속하지 않는 저장 에러
const dateError = ref('')
const rowErrors = ref({}) // { 줄 번호: 문구 }
const duplicateEventIds = ref([]) // 같은 주문 경고가 왔을 때 방금 넣은 이벤트 (비어 있으면 창 닫힘)

const canEdit = computed(() => capture.value?.status === 'recognized')
const isConfirmed = computed(() => capture.value?.status === 'confirmed')
const platformLabel = computed(() => PLATFORM_LABELS[capture.value?.platform] ?? '구매처 모름')

const includedRows = computed(() => rows.value.filter((row) => row.isIncluded))
const unselectedCount = computed(() => includedRows.value.filter((row) => !row.choice).length)
const canSave = computed(
  () => !isSaving.value && Boolean(purchaseDate.value) && unselectedCount.value === 0,
)
const saveLabel = computed(() => {
  if (isSaving.value) return '저장하는 중...'
  if (includedRows.value.length === 0) return '넣을 재료 없이 마치기'
  return `재료 ${includedRows.value.length}개 넣기`
})

onMounted(async () => {
  try {
    setCapture(await fetchCapture(captureId))
  } catch (error) {
    loadError.value =
      error.status === 404 ? '캡처를 찾을 수 없어요.' : error.message || '불러오지 못했어요.'
  } finally {
    isLoading.value = false
  }
})

// 서버 응답 → 고칠 수 있는 값 (식재료가 아닌 품목은 체크를 끈 채로 시작)
function setCapture(data) {
  capture.value = data
  purchaseDate.value = data.purchase_date ?? today
  rows.value = data.items.map((item) => ({
    id: item.capture_item_id,
    productName: item.raw_product_name,
    isIncluded: item.is_food,
    choice: item.predicted_ingredient && {
      ingredientId: item.predicted_ingredient.ingredient_id,
      name: item.predicted_ingredient.group_name,
    },
  }))
}

async function retry() {
  isRetrying.value = true
  try {
    setCapture(await retryCapture(captureId))
  } catch (error) {
    capture.value = { ...capture.value, error_message: error.message }
  } finally {
    isRetrying.value = false
  }
}

// 화면의 줄 → API 요청 형식 (예측 그대로면 ingredient_id, 검색으로 골랐으면 group_id)
function toPayload(row) {
  if (!row.isIncluded) return { capture_item_id: row.id, is_excluded: true }
  const { ingredientId, groupId } = row.choice
  return {
    capture_item_id: row.id,
    is_excluded: false,
    ...(groupId ? { group_id: groupId } : { ingredient_id: ingredientId }),
  }
}

async function save() {
  if (!canSave.value) return
  isSaving.value = true
  saveError.value = ''
  dateError.value = ''
  rowErrors.value = {}

  try {
    const data = await confirmCapture(captureId, purchaseDate.value, rows.value.map(toPayload))
    if (data.warnings.includes('possible_duplicate_order')) {
      duplicateEventIds.value = data.created_items.map((item) => item.event_id)
      return
    }
    goToFridge(data.created_items.length)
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
      setCapture(await fetchCapture(captureId))
    } catch {
      saveError.value = error.message
    }
    return
  }

  // fields 예: { "purchase_date": [...], "items.1.group_id": [...], "items": [...] }
  const others = []
  for (const [path, messages] of Object.entries(error.fields ?? {})) {
    const [top, index] = path.split('.')
    if (top === 'purchase_date') dateError.value = messages[0]
    else if (top === 'items' && index !== undefined) rowErrors.value[index] = messages[0]
    else others.push(messages[0])
  }
  saveError.value = others.join(' ') || error.message || '저장하지 못했어요.'
}

// 내 재료로 이동 (replace: 뒤로 가기로 끝난 확인 화면에 돌아오지 않게)
function goToFridge(count) {
  toast.show(count > 0 ? `재료 ${count}개를 넣었어요.` : '캡처 확인을 마쳤어요.', {
    type: 'success',
  })
  router.replace({ name: 'fridge' })
}

// 같은 주문이지만 그대로 두기
function keepDuplicate() {
  const count = duplicateEventIds.value.length
  duplicateEventIds.value = []
  goToFridge(count)
}

// 방금 넣은 재료 취소 (칩 되돌리기와 같은 API)
async function revertDuplicate() {
  if (isReverting.value) return
  isReverting.value = true
  try {
    await revertEvents(duplicateEventIds.value)
    duplicateEventIds.value = []
    toast.show('방금 넣은 재료를 취소했어요.')
    router.replace({ name: 'fridge' })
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
</style>