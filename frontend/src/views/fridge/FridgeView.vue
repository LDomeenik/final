<!--
  냉장고 화면입니다. 재고 목록을 불러와 요약, 냉장고 그림, 먼저 챙길 재료를 보여줍니다.
  재고를 칸별·재료별로 묶는 계산은 이 파일에서, 그림은 FridgeBoard에서 그립니다.
-->
<template>
  <section class="fridge-page">
    <!-- 머리 영역: 제목·요약 + 버튼 -->
    <header class="fridge-page__header">
      <div>
        <h1 class="fridge-page__title">내 냉장고</h1>
        <p v-if="summary" class="fridge-page__summary">
          재료 {{ summary.total_count }}개 · 임박
          <strong class="fridge-page__expiring">{{ summary.expiring_count }}개</strong> · 확인 필요
          {{ summary.check_needed_count }}개
        </p>
      </div>

      <div class="fridge-page__actions">
        <!-- TODO(INV-01): 캡처 업로드 화면으로 이동 -->
        <BaseButton variant="outline">캡처 불러오기</BaseButton>

        <BaseButton @click="isAddOpen = true">+ 재료 넣기</BaseButton>
      </div>
    </header>

    <!-- 불러오는 중 -->
    <p v-if="isLoading" class="fridge-page__message">냉장고를 불러오는 중이에요.</p>

    <!-- 실패: 문구 + 다시 시도 -->
    <div v-else-if="errorMessage" class="fridge-page__message">
      <p>{{ errorMessage }}</p>
      <BaseButton variant="outline" size="sm" @click="load">다시 시도</BaseButton>
    </div>

    <!-- 성공: 왼쪽 냉장고 그림, 오른쪽 사이드 영역 -->
    <div v-else class="fridge-page__body">
      <div class="fridge-page__card">
        <p v-if="items.length === 0" class="fridge-page__message">
          냉장고가 아직 비어 있어요. 재료를 넣어 보세요.
        </p>
        <FridgeBoard v-else :groups-by-zone="groupsByZone" @select="onSelectGroup" />
      </div>

      <!-- 오른쪽: 먼저 챙길 재료 목록 -->
      <aside class="fridge-page__side">
        <ExpiringList :items="urgentItems" @select="onSelectItem" />
      </aside>
    </div>

    <!-- 재료 넣기 창 (INV-03) -->
    <AddItemsModal :open="isAddOpen" @close="isAddOpen = false" @saved="onItemsSaved" />

    <!-- 재고 상세 서랍 -->
    <BaseDrawer
      :open="isDrawerOpen"
      :title="selectedGroup?.ingredient.ingredient_name ?? ''"
      :closable="!confirmAction && !emptyNotice && !isMoveOpen"
      @close="closeDrawer"
    >
      <template v-if="selectedGroup">
        <!-- 구매 건이 2건 이상일 때만 목록 (1건이면 바로 상세) -->
        <section v-if="selectedGroup.items.length > 1" class="drawer-section">
          <h3 class="drawer-section__title">구매 건 {{ selectedGroup.items.length }}건</h3>
          <LotList
            :items="selectedGroup.items"
            :selected-id="selectedItemId"
            @select="selectedItemId = $event"
          />
        </section>

        <!-- 선택한 구매 건 상세 (GET /inventory-items/{item_id}/) -->
        <p v-if="isDetailLoading" class="drawer-message">불러오는 중이에요.</p>
        <p v-else-if="detailError" class="drawer-message">{{ detailError }}</p>
        <ItemDetail
          v-else-if="itemDetail"
          :detail="itemDetail"
          :updating="isUpdating"
          @update="updateDetail"
          @move="isMoveOpen = true"
        />
      </template>

      <!-- 아래 처리 영역: 처리할 수 있는 재고일 때만 (남은 양·다 씀·개봉·버림) -->
      <template v-if="canProcess" #footer>
        <ItemActions
          :detail="itemDetail"
          :busy="isUpdating || isProcessing"
          @update="updateDetail"
          @use-up="openConfirm('use-up')"
          @discard="openConfirm('discard')"
        />
      </template>
    </BaseDrawer>

    <!-- 보관 위치 옮기기 창 -->
    <MoveItemModal
      v-if="itemDetail"
      :open="isMoveOpen"
      :detail="itemDetail"
      :busy="isUpdating"
      @close="isMoveOpen = false"
      @confirm="moveItem"
    />

    <!-- 다 씀·버림 확인 창 -->
    <BaseModal
      :open="confirmAction !== null"
      :title="confirmTitle"
      :closable="!isProcessing"
      @close="closeConfirm"
    >
      {{ confirmMessage }}
      <template #footer>
        <BaseButton variant="outline" :disabled="isProcessing" @click="closeConfirm">
          취소
        </BaseButton>
        <BaseButton
          :variant="confirmAction === 'discard' ? 'danger' : 'primary'"
          :disabled="isProcessing"
          @click="confirmProcess"
        >
          {{ confirmAction === 'discard' ? '버림' : '다 씀' }}
        </BaseButton>
      </template>
    </BaseModal>

    <!-- 처리 후 같은 재료가 없을 때 안내 -->
    <BaseModal :open="emptyNotice !== ''" @close="closeEmptyNotice">
      {{ emptyNotice }}
      <template #footer>
        <BaseButton @click="closeEmptyNotice">확인</BaseButton>
      </template>
    </BaseModal>
  </section>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'

import {
  discardItem,
  fetchInventory,
  fetchInventoryItem,
  useUpItem,
  moveInventoryItem,
  updateInventoryItem,
} from '@/api/inventory'
import { useToastStore } from '@/stores/toast'
import { ZONES, getStorageLabel } from '@/utils/fridge'
import { formatDate, formatPrice, withJosa } from '@/utils/format'
import BaseButton from '@/components/common/BaseButton.vue'
import FridgeBoard from '@/components/fridge/FridgeBoard.vue'
import ExpiringList from '@/components/fridge/ExpiringList.vue'
import BaseDrawer from '@/components/common/BaseDrawer.vue'
import LotList from '@/components/fridge/LotList.vue'
import ItemDetail from '@/components/fridge/ItemDetail.vue'
import ItemActions from '@/components/fridge/ItemActions.vue'
import MoveItemModal from '@/components/fridge/MoveItemModal.vue'
import BaseModal from '@/components/common/BaseModal.vue'
import AddItemsModal from '@/components/fridge/AddItemsModal.vue'

// 화면 상태
const summary = ref(null)
const items = ref([])
const isLoading = ref(true)
const errorMessage = ref('')

// 상세 서랍 상태
const isDrawerOpen = ref(false)
const selectedGroup = ref(null) // 누른 재료 묶음 { ingredient, items: [...] }
const selectedItemId = ref(null) // 서랍에서 선택한 구매 건의 item_id
const itemDetail = ref(null) // 선택한 구매 건의 상세 (GET /inventory-items/{item_id}/)
const isDetailLoading = ref(false)
const detailError = ref('')

// 다 씀·버림 확인 창 상태
const confirmAction = ref(null) // 열린 확인 창: 'use-up' | 'discard' | null(닫힘)
const isProcessing = ref(false) // 처리 요청 중 (버튼 잠금)
const toast = useToastStore()
const emptyNotice = ref('') // 처리 후 같은 재료가 없을 때 안내 (예: '남은 두부가 없어요.')

// 재고 수정 상태 (개봉·남은 양·소비기한)
const isUpdating = ref(false) // 수정·옮기기 요청 중 (버튼 잠금)
const isMoveOpen = ref(false) // 보관 위치 옮기기 창

// 재료 넣기 창 상태
const isAddOpen = ref(false)

// 칸별 재고 목록 { freezer: [...], fridge_shelf: [...], ... }
const itemsByZone = computed(() => {
  // 모든 칸을 빈 배열로 준비 (재료가 없는 칸도 화면에 보이게)
  const result = {}
  for (const zone of ZONES) {
    result[zone.key] = []
  }

  // 재고를 자기 칸에 넣기
  for (const item of items.value) {
    result[item.zone].push(item)
  }

  return result
})

// 한 칸의 재고를 같은 재료끼리 묶기 -> [{ ingredient, items: [...] }, ...]
// 서버가 소비기한 빠른 순으로 주므로 각 묶음의 items[0]이 가장 빠른 건
function groupByIngredient(zoneItems) {
  const groups = [] // 화면에 보여 줄 순서
  const groupById = {} // 재료 ID -> 묶음 (이미 만든 묶음을 찾기 위해)

  for (const item of zoneItems) {
    const id = item.ingredient.ingredient_id

    // 이 재료의 묶음이 아직 없으면 새로 만듦
    if (!groupById[id]) {
      const group = { ingredient: item.ingredient, items: [] }
      groupById[id] = group
      groups.push(group)
    }

    // 묶음에 재고 넣기
    groupById[id].items.push(item)
  }

  return groups
}

// 칸별 재료 묶음 { freezer: [묶음...], fridge_shelf: [묶음...], ... }
const groupsByZone = computed(() => {
  const result = {}
  for (const zone of ZONES) {
    result[zone.key] = groupByIngredient(itemsByZone.value[zone.key])
  }
  return result
})

// 먼저 챙길 재료로 보여 줄 소비기한 상태 (임박, 지남, 확인 필요)
const URGENT_STATUSES = ['expiring', 'expired', 'check_needed']

// 먼저 챙길 재료: 위 상태인 재고만 (서버가 소비기한 빠른 순으로 주므로 순서는 그대로)
const urgentItems = computed(() =>
  items.value.filter((item) => URGENT_STATUSES.includes(item.expiry.status)),
)

// 다 씀·버림 버튼을 보여 줄지: 상세를 다 불러왔고 아직 처리되지 않은(active) 재고일 때만
const canProcess = computed(() => !isDetailLoading.value && itemDetail.value?.status === 'active')

// 확인 창 제목 (예: '두부를 버릴까요?', '간장을 다 썼나요?')
const confirmTitle = computed(() => {
  const name = itemDetail.value?.ingredient.ingredient_name ?? ''
  const target = withJosa(name, '을', '를')
  return confirmAction.value === 'discard' ? `${target} 버릴까요?` : `${target} 다 썼나요?`
})

// 확인 창 안내 (예: '1,800원어치가 폐기로 기록돼요.')
const confirmMessage = computed(() => {
  if (!itemDetail.value) return ''
  const value = formatPrice(itemDetail.value.remaining_value)
  const amount = value ? `${value}어치가 ` : ''
  return confirmAction.value === 'discard'
    ? `${amount}폐기로 기록돼요.`
    : `남은 양(${itemDetail.value.quantity.text})을 모두 쓴 것으로 기록돼요.`
})

// 서랍 열기: 묶음과 선택할 구매 건을 받아서 엶 (열려 있으면 내용만 바뀜)
function openDrawer(group, itemId) {
  selectedGroup.value = group
  selectedItemId.value = itemId
  isDrawerOpen.value = true
}

// 냉장고 그림에서 재료 묶음을 눌렀을 때: 가장 빠른 건을 선택
function onSelectGroup(group) {
  openDrawer(group, group.items[0].item_id)
}

// 먼저 챙길 재료에서 구매 건을 눌렀을 때: 그 건이 속한 묶음을 찾아 그 건을 선택
function onSelectItem(item) {
  const group = groupsByZone.value[item.zone].find(
    (g) => g.ingredient.ingredient_id === item.ingredient.ingredient_id,
  )
  if (group) openDrawer(group, item.item_id)
}

// 서랍 닫기
function closeDrawer() {
  isDrawerOpen.value = false
}

// 점수 결과 토스트 (예: '-2점 · 두부 1,800원어치 폐기', '0점 · 등록 당일 처리는 점수가 없어요')
function showScoreToast(score) {
  const sign = score.delta > 0 ? '+' : '' // 마이너스는 숫자에 이미 붙어 있음
  const type = score.delta > 0 ? 'success' : score.delta < 0 ? 'warning' : 'info'
  toast.show(`${sign}${score.delta}점 · ${score.reason}`, { type })
}

// 다 씀·버림 확인 창 열기
function openConfirm(action) {
  confirmAction.value = action
}

// 확인 창 닫기 (처리 중에는 닫지 않음)
function closeConfirm() {
  if (isProcessing.value) return
  confirmAction.value = null
}

// 다시 불러온 목록에서 서랍의 묶음을 새 객체로 바꾸기 (선택한 구매 건은 그대로)
// 수정·옮기기 후 구매 건 목록의 배지·남은 양이 옛 값으로 남지 않게 (selectedGroup은 다시 불러오기 전 객체라서)
function syncSelectedGroup(zone, ingredientId) {
  const group = groupsByZone.value[zone]?.find((g) => g.ingredient.ingredient_id === ingredientId)
  if (group) selectedGroup.value = group
}

// 처리 후 서랍 정리: 같은 칸에 같은 재료가 남았으면 그 묶음으로 유지, 없으면 안내
function updateDrawerAfterProcess(zone, ingredient) {
  // 다시 불러온 목록에서 같은 칸·같은 재료의 묶음 찾기
  const remaining = groupsByZone.value[zone].find(
    (group) => group.ingredient.ingredient_id === ingredient.ingredient_id,
  )

  if (remaining) {
    selectedGroup.value = remaining // 새 목록의 묶음으로 바꿈 (처리한 건이 빠진 상태)
    selectedItemId.value = remaining.items[0].item_id // 남은 건 중 가장 빠른 건
  } else {
    emptyNotice.value = `남은 ${withJosa(ingredient.ingredient_name, '이', '가')} 없어요.`
  }
}

// "남은 재료가 없어요" 안내를 닫으면 서랍도 닫기
function closeEmptyNotice() {
  emptyNotice.value = ''
  closeDrawer()
}

// 확인 창에서 다 씀·버림을 눌렀을 때: 처리 -> 점수 토스트 -> 냉장고 다시 불러오기
async function confirmProcess() {
  if (isProcessing.value) return // 두 번 눌러도 요청은 한 번만
  isProcessing.value = true

  const itemId = selectedItemId.value // 누른 순간의 재고로 고정
  const { zone, ingredient } = itemDetail.value // 처리 후 같은 재료를 찾기 위해 미리 기억
  const request = confirmAction.value === 'discard' ? discardItem : useUpItem

  try {
    const result = await request(itemId)
    showScoreToast(result.score)
  } catch (error) {
    // 예: 409 이미 처리된 재료예요. / 404 다른 사용자의 재고
    toast.show(error.message, { type: 'warning' })
  } finally {
    isProcessing.value = false
    confirmAction.value = null // 확인 창 닫기
  }

  // 성공·실패 모두 냉장고를 다시 불러와 화면을 서버와 맞춤
  try {
    await refresh()
  } catch {
    toast.show('냉장고를 다시 불러오지 못했어요. 새로고침해 주세요.', { type: 'warning' })
  }

  // 같은 재료가 남았으면 서랍 유지, 없으면 안내 후 닫기
  updateDrawerAfterProcess(zone, ingredient)
}

// 상세 서랍에서 수정했을 때 (개봉·남은 양·소비기한): 수정 -> 상세 교체 -> 냉장고 다시 불러오기
// changes: { is_opened: true } 처럼 한 종류만
async function updateDetail(changes) {
  if (isUpdating.value) return // 두 번 눌러도 요청은 한 번만
  isUpdating.value = true

  const itemId = selectedItemId.value // 누른 순간의 재고로 고정

  try {
    const data = await updateInventoryItem(itemId, changes)
    // 응답이 상세 형식이라 그대로 교체 (그사이 다른 건을 골랐으면 그 건의 상세를 덮어쓰지 않음)
    if (itemId === selectedItemId.value) itemDetail.value = data
  } catch (error) {
    // 예: 400 개봉할 수 없는 재료 / 409 이미 처리된 재료
    toast.show(error.message, { type: 'warning' })
  } finally {
    isUpdating.value = false
  }

  // 소비기한·배지가 바뀔 수 있으므로 냉장고 그림·먼저 챙길 재료도 갱신
  try {
    await refresh()
    // 서랍의 구매 건 목록도 새 값으로 (상세를 불러온 건이 지금 선택한 건일 때만)
    if (itemDetail.value?.item_id === selectedItemId.value) {
      syncSelectedGroup(itemDetail.value.zone, itemDetail.value.ingredient.ingredient_id)
    }
  } catch {
    toast.show('냉장고를 다시 불러오지 못했어요. 새로고침해 주세요.', { type: 'warning' })
  }
}

// 옮기기 창에서 위치를 골랐을 때: 옮기기 -> 토스트 -> 냉장고 다시 불러오기 -> 새 칸에서 같은 건 유지
async function moveItem(storage) {
  if (isUpdating.value) return // 두 번 눌러도 요청은 한 번만
  isUpdating.value = true

  const itemId = selectedItemId.value // 누른 순간의 재고로 고정
  const ingredientId = itemDetail.value.ingredient.ingredient_id
  let moved = null // 옮긴 뒤의 재고 (목록 형식, 새 칸 zone 포함)

  try {
    const result = await moveInventoryItem(itemId, storage)
    moved = result.item
    isMoveOpen.value = false

    // 예: '냉동으로 옮겼어요. 예상 소비기한 2027-01-16', 해동이면 안내 추가
    const label = getStorageLabel(storage)
    const date = formatDate(moved.expiry.expected_date)
    const thawed = result.thawed ? ' 해동한 재료는 빨리 드세요.' : ''
    toast.show(`${label}으로 옮겼어요. 예상 소비기한 ${date}.${thawed}`, { type: 'success' })
  } catch (error) {
    // 예: 400 기한이 지난 재료는 냉동할 수 없어요 / 409 보관 중인 재료만 옮길 수 있어요
    toast.show(error.message, { type: 'warning' })
  } finally {
    isUpdating.value = false
  }

  if (!moved) return

  // 칸이 바뀌었으므로 냉장고를 다시 불러오고, 새 칸의 묶음에서 같은 건을 계속 보여 줌
  try {
    await refresh()
    if (itemId === selectedItemId.value) {
      syncSelectedGroup(moved.zone, ingredientId)
      loadDetail(itemId) // 응답이 목록 형식이라 이력까지 있는 상세를 다시 불러옴
    }
  } catch {
    toast.show('냉장고를 다시 불러오지 못했어요. 새로고침해 주세요.', { type: 'warning' })
  }
}

// 선택한 구매 건의 상세 불러오기
async function loadDetail(itemId) {
  isDetailLoading.value = true
  detailError.value = ''

  try {
    const data = await fetchInventoryItem(itemId)

    // 응답을 기다리는 사이에 다른 건을 골랐으면 이 응답은 버림 (늦게 온 응답이 덮어쓰지 않게)
    if (itemId !== selectedItemId.value) return

    itemDetail.value = data
  } catch (error) {
    detailError.value = error.message
  } finally {
    // 지금 선택한 건의 요청일 때만 로딩을 끔 (버린 응답이 다른 요청의 로딩을 끄지 않게)
    if (itemId === selectedItemId.value) isDetailLoading.value = false
  }
}

// 선택한 구매 건이 바뀌면 상세를 다시 불러옴
watch(selectedItemId, (itemId) => {
  if (itemId !== null) loadDetail(itemId)
})

// 냉장고 목록 불러오기 (처음 열 때, "다시 시도"를 누를 때)
async function load() {
  isLoading.value = true
  errorMessage.value = ''

  try {
    const data = await fetchInventory()
    summary.value = data.summary
    items.value = data.results
  } catch (error) {
    errorMessage.value = error.message
  } finally {
    isLoading.value = false
  }
}

// 냉장고 목록을 화면 깜빡임 없이 다시 불러오기 (다 씀·버림 처리 후)
async function refresh() {
  const data = await fetchInventory()
  summary.value = data.summary
  items.value = data.results
}

// 재료 넣기 저장 후: 창 닫기 -> 토스트 -> 냉장고 다시 불러오기
async function onItemsSaved(createdItems) {
  isAddOpen.value = false
  toast.show(`재료 ${createdItems.length}개를 냉장고에 넣었어요.`, { type: 'success' })
  try {
    await refresh()
  } catch {
    toast.show('냉장고를 다시 불러오지 못했어요. 새로고침해 주세요.', { type: 'warning' })
  }
}

onMounted(load)
</script>

<style scoped>
/* 머리 영역: 왼쪽 제목·요약, 오른쪽 버튼 */
.fridge-page__header {
  display: flex;
  justify-content: space-between;
  align-items: flex-end; /* 버튼을 요약 줄 높이에 맞춤 */
  gap: 16px;
  margin-bottom: 24px;
}

.fridge-page__title {
  margin: 0 0 6px;
  font-size: 30px;
  font-weight: 800;
}

.fridge-page__summary {
  margin: 0;
  font-size: 14px;
  color: var(--color-text-muted);
}

/* 요약의 임박 개수만 오렌지로 강조 */
.fridge-page__expiring {
  color: var(--color-warning);
}

.fridge-page__actions {
  display: flex;
  gap: 8px;
}

/* 본문: 왼쪽 냉장고 카드(남은 너비 전부), 오른쪽 사이드(고정 너비) */
.fridge-page__body {
  display: grid;
  grid-template-columns: 1fr 320px; /* 사이드 영역 너비 */
  gap: 24px;
  align-items: start;
}

/* 냉장고 그림을 담는 흰 카드 */
.fridge-page__card {
  padding: 32px;
  border-radius: var(--radius-xl);
  background: var(--color-surface);
}

/* 불러오는 중·실패·빈 냉장고 안내 */
.fridge-page__message {
  color: var(--color-text-muted);
}

/* 상세 서랍 안의 구역 */
.drawer-section {
  margin-bottom: 20px;
}

.drawer-section__title {
  margin: 0 0 10px;
  font-size: 13px;
  font-weight: 700;
  color: var(--color-text-muted);
}

.drawer-message {
  font-size: 14px;
  color: var(--color-text-muted);
}
</style>
