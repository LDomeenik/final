<!--
  내 재료 화면입니다. (INV-04)
  재고를 분류별 칩으로 보여 주고, 최근 14일 안에 다 쓴 재료는 빈 칩으로 보여 줍니다.
  칩을 누르면 메뉴(1건 다 씀·전부 없음·얼림 표시), 빈 칩을 누르면 오늘 날짜로 다시 넣고, 처리 직후 토스트에서 되돌립니다.
  "캡처로 재료 체크"는 캡처 업로드 화면(INV-01)으로 이동합니다.
  위쪽 탭에서 장보기(REC-08)로 갈 수 있습니다.
  "이 재료로 추천받기"는 추천 모달(REC-01)을 엽니다. 열림 여부는 주소(?recommend=1)에 두어, 상세에서 뒤로 오면 다시 열립니다.
-->
<template>
  <section class="pb-5">
    <FridgeTabs />

    <!-- 머리 영역: 제목 + 버튼 -->
    <div class="d-flex flex-wrap align-items-start justify-content-between gap-3 mb-3">
      <div>
        <h1 class="h3 fw-bolder mb-1">지금 냉장고에 있는 재료를 확인해 주세요</h1>
        <p class="text-body-secondary mb-0">
          없어진 재료는 눌러서 빼고, 새로 산 재료는 넣어 주세요.
        </p>
      </div>
      <div class="d-flex gap-2">
        <BaseButton variant="outline" :to="{ name: 'capture-upload' }">캡처로 재료 체크</BaseButton>
        <BaseButton @click="isAddOpen = true">+ 재료 넣기</BaseButton>
      </div>
    </div>

    <!-- 범례 -->
    <p class="small text-body-secondary mb-3">
      <span class="legend-dot legend-dot--filled"></span> 있음
      <span class="legend-dot ms-2"></span> 최근 다 씀 · 넣은 지 오래된 순으로 보여 줘요 · ×2는 같은
      재료를 두 번 넣었다는 뜻<br />
      먼저 쓸 재료는 넣은 날짜와 재료마다 다른 보관 기간을 함께 보고 골라요.
    </p>

    <!-- 불러오는 중 -->
    <p v-if="isLoading" class="text-body-secondary py-5 text-center">불러오는 중이에요…</p>

    <!-- 실패 -->
    <div v-else-if="errorMessage" class="card">
      <div class="card-body text-center py-5">
        <p class="mb-3">{{ errorMessage }}</p>
        <BaseButton variant="outline" @click="load">다시 시도</BaseButton>
      </div>
    </div>

    <!-- 재고 없음 (빈 칩도 없을 때) -->
    <div v-else-if="sections.length === 0" class="card">
      <div class="card-body text-center py-5">
        <p class="mb-3">캡처 한 장으로 재료를 등록해 보세요.</p>
        <div class="d-flex justify-content-center gap-2">
          <BaseButton :to="{ name: 'capture-upload' }">캡처로 재료 체크</BaseButton>
          <BaseButton variant="outline" @click="isAddOpen = true">+ 재료 넣기</BaseButton>
        </div>
      </div>
    </div>

    <!-- 분류별 칩 묶음 -->
    <div v-else class="d-flex flex-column gap-3">
      <ChipSection
        v-for="section in sections"
        :key="section.category"
        :section="section"
        @select="onSelectChip"
      />
    </div>

    <!-- 하단 바: 있음 N개 · 먼저 쓸 재료 (재료가 없어도 한 문장 요청으로 추천받을 수 있어 보여 줌) -->
    <div
      v-if="!isLoading && !errorMessage"
      class="summary-bar d-flex flex-wrap align-items-center justify-content-between gap-3 mt-4"
    >
      <p class="mb-0">
        있음 <strong>{{ chips.length }}개</strong>
        <template v-if="useFirstChips.length > 0">
          · 먼저 쓸 재료 <strong>{{ useFirstChips.length }}개</strong>
          <span class="summary-bar__names">
            ({{ useFirstChips.map((chip) => chip.name).join(' · ') }})
          </span>
        </template>
      </p>
      <BaseButton @click="openRecommend">
        {{ chips.length > 0 ? '이 재료로 추천받기' : '먹고 싶은 요리 추천받기' }}
      </BaseButton>
    </div>

    <AddItemsModal :open="isAddOpen" @close="isAddOpen = false" @saved="onItemsSaved" />
    <ChipMenuModal
      :open="isMenuOpen"
      :chip="menuChip"
      :processing="isProcessing"
      @close="isMenuOpen = false"
      @use-oldest="useOldest"
      @turn-off="turnOff"
      @set-frozen="setFrozen"
    />
    <BaseModal
      :open="isRecommendOpen"
      title="추천 레시피"
      width="960px"
      scrollable
      @close="closeRecommend"
    >
      <RecommendSection @close="closeRecommend" />
    </BaseModal>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import {
  createInventoryItems,
  fetchInventory,
  revertEvents,
  setGroupFrozen,
  turnOffGroup,
  useOldestItem,
} from '@/api/inventory'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseModal from '@/components/common/BaseModal.vue'
import AddItemsModal from '@/components/fridge/AddItemsModal.vue'
import ChipMenuModal from '@/components/fridge/ChipMenuModal.vue'
import FridgeTabs from '@/components/fridge/FridgeTabs.vue'
import RecommendSection from '@/components/recipe/RecommendSection.vue'
import { useRecommendationStore } from '@/stores/recommendation'
import ChipSection from '@/components/fridge/ChipSection.vue'
import { useToastStore } from '@/stores/toast'
import { buildChips, buildEmptyChips, buildSections } from '@/utils/chips'
import { todayString, withJosa } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const recommendation = useRecommendationStore()
const toast = useToastStore()

// 서버 응답 (구매 건 목록, 빈 칩 그룹)
const items = ref([])
const recentlyUsed = ref([])

// 화면 상태
const isLoading = ref(true) // 첫 그리기 때 빈 화면이 잠깐 보이지 않게 true로 시작
const errorMessage = ref('')
const isAddOpen = ref(false)
const isMenuOpen = ref(false)
const menuChip = ref(null) // 메뉴를 연 칩 (닫을 때 지우지 않아야 닫히는 동안 제목이 남음)
const isProcessing = ref(false) // 칩 처리·되돌리기 중 (두 번 누르기 방지)
const isRecommendOpen = computed(() => route.query.recommend === '1')

// 칩·분류 묶음 (N일째는 브라우저의 오늘 날짜 기준)
const chips = computed(() => buildChips(items.value, todayString()))
const sections = computed(() => buildSections(chips.value, buildEmptyChips(recentlyUsed.value)))
const useFirstChips = computed(() => chips.value.filter((chip) => chip.isUseFirst))

// 내 재료 불러오기 (처음·실패 후 다시 시도: 불러오는 중 표시)
async function load() {
  isLoading.value = true
  errorMessage.value = ''
  try {
    await refresh()
  } catch (error) {
    errorMessage.value = error.message || '재료를 불러오지 못했어요.'
  } finally {
    isLoading.value = false
  }
}

// 처리 후 다시 불러오기 (불러오는 중 표시 없이 → 화면이 깜빡이지 않음)
async function refresh() {
  const data = await fetchInventory()
  items.value = data.results
  recentlyUsed.value = data.recently_used
}

// 처리 뒤 다시 불러오기 실패는 화면을 그대로 두고 넘어감 (다음 동작·새로고침 때 다시 불러옴)
function refreshQuietly() {
  refresh().catch(() => {})
}

// 재료를 넣으면 창을 닫고 알린 뒤 다시 불러옴
function onItemsSaved(createdItems) {
  isAddOpen.value = false
  toast.show(`재료 ${createdItems.length}개를 넣었어요.`, { type: 'success' })
  refreshQuietly()
}

// 이 재료로 추천받기: 그사이 재료가 바뀌었을 수 있어서 보관한 추천을 비우고 새로 받음
function openRecommend() {
  recommendation.clear()
  router.replace({ query: { recommend: '1' } })
}

function closeRecommend() {
  router.replace({ query: {} })
}

// 칩을 누르면: 빈 칩은 바로 다시 넣고, 있음 칩은 메뉴
function onSelectChip(chip) {
  if (chip.isEmpty) {
    readdChip(chip)
    return
  }
  menuChip.value = chip
  isMenuOpen.value = true
}

// 칩 처리 공통 흐름: 중복 방지 → 요청 → 되돌리기 토스트 → 다시 불러오기
// request: API 호출 함수, 성공하면 { message, eventIds }를 돌려줌 (eventIds가 없으면 되돌리기 버튼도 없음)
async function runChipAction(request) {
  if (isProcessing.value) return
  isProcessing.value = true
  try {
    const { message, eventIds } = await request()
    isMenuOpen.value = false
    const action = eventIds ? { label: '되돌리기', onClick: () => undo(eventIds) } : null
    toast.show(message, { action })
  } catch (error) {
    // 409(다른 탭에서 이미 처리됨 등): 이유를 보여 주고 최신 상태로
    isMenuOpen.value = false
    toast.show(error.message, { type: 'warning' })
  } finally {
    isProcessing.value = false
    refreshQuietly()
  }
}

// 1건만 다 씀 (어느 건인지는 서버가 고름)
function useOldest(chip) {
  runChipAction(async () => {
    const data = await useOldestItem(chip.groupId)
    return { message: `${chip.name} 1건을 다 썼어요.`, eventIds: [data.event_id] }
  })
}

// 전부 없음 (×1 칩의 "다 썼어요"도 여기)
function turnOff(chip) {
  runChipAction(async () => {
    const data = await turnOffGroup(chip.groupId)
    return {
      message: `${withJosa(chip.name, '을', '를')} 없음 처리했어요.`,
      eventIds: data.turned_off.map((row) => row.event_id),
    }
  })
}

// 얼림 표시·해제 (그 재료의 모든 건, 다시 눌러 바꿀 수 있어서 되돌리기 버튼은 없음)
function setFrozen(chip, isFrozen) {
  runChipAction(async () => {
    await setGroupFrozen(chip.groupId, isFrozen)
    const state = isFrozen ? '얼린' : '녹인'
    return { message: `${withJosa(chip.name, '을', '를')} ${state} 재료로 표시했어요.` }
  })
}

// 빈 칩 다시 넣기 (오늘 날짜로 새 건)
function readdChip(chip) {
  runChipAction(async () => {
    const data = await createInventoryItems([{ group_id: chip.groupId }])
    return {
      message: `${withJosa(chip.name, '을', '를')} 다시 넣었어요.`,
      eventIds: data.created_items.map((item) => item.event_id),
    }
  })
}

// 토스트의 되돌리기: 방금 처리한 이벤트를 한 번에 되돌림
async function undo(eventIds) {
  if (isProcessing.value) return
  isProcessing.value = true
  try {
    await revertEvents(eventIds)
    toast.show('되돌렸어요.')
  } catch (error) {
    toast.show(error.message, { type: 'warning' })
  } finally {
    isProcessing.value = false
    refreshQuietly()
  }
}

onMounted(load)
</script>

<style scoped>
/* 범례 점: 있음(채운 초록) / 최근 다 씀(테두리) */
.legend-dot {
  display: inline-block;
  width: 10px;
  height: 10px;
  border-radius: 3px;
  border: 1px solid var(--color-border-strong);
  vertical-align: -1px;
}

.legend-dot--filled {
  border-color: var(--color-primary);
  background: var(--color-primary);
}

/* 하단 바: 진한 바탕 + 흰 글자 (와이어프레임) */
.summary-bar {
  position: sticky;
  bottom: 16px; /* 스크롤해도 화면 아래에 붙어 있음 */
  padding: 16px 20px;
  border-radius: var(--radius-lg);
  background: #1b2420; /* 하단 바 색 */
  color: #fff;
}

.summary-bar__names {
  color: rgba(255, 255, 255, 0.7); /* 먼저 쓸 재료 이름은 조금 흐리게 */
  font-size: 0.875rem;
}
</style>
