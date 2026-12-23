<!--
  내 재료 화면입니다. (INV-04)
  재고를 냉장고 그림 안에 분류별 칩으로 보여 주고(FridgeCabinet), 최근 14일 안에 다 쓴 재료는 빈 칩으로 보여 줍니다.
  칩을 누르면 메뉴(1건 다 씀·전부 없음·얼림 표시), 빈 칩을 누르면 오늘 날짜로 다시 넣고, 처리 직후 토스트에서 되돌립니다.
  "캡처로 재료 체크"는 캡처 업로드 화면(INV-01)으로 이동합니다.
  위쪽 탭에서 장보기(REC-08)로 갈 수 있습니다.
  "이 재료로 추천받기"는 추천 모달(REC-01)을 엽니다. 열림 여부는 주소(?recommend=1)에 두어, 상세에서 뒤로 오면 다시 열립니다.
-->
<template>
  <section class="fridge-page">
    <FridgeTabs />

    <!-- 머리 영역: 제목 + 버튼 -->
    <div class="head">
      <div>
        <h1 class="mb-1">{{ title }}</h1>
        <p class="text-body-secondary mb-0">
          없어진 재료는 눌러서 빼고, 새로 산 재료는 넣어 주세요.
        </p>
      </div>
      <div class="head-actions">
        <BaseButton variant="outline" @click="isAddOpen = true">재료 넣기</BaseButton>
        <BaseButton variant="outline" :to="{ name: 'capture-upload' }">캡처로 재료 체크</BaseButton>
      </div>
    </div>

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
    <div v-else-if="chips.length === 0 && recentlyUsed.length === 0" class="card">
      <div class="card-body text-center py-5">
        <p class="mb-3">캡처 한 장으로 재료를 등록해 보세요.</p>
        <div class="d-flex justify-content-center gap-2">
          <BaseButton :to="{ name: 'capture-upload' }">캡처로 재료 체크</BaseButton>
          <BaseButton variant="outline" @click="isAddOpen = true">재료 넣기</BaseButton>
        </div>
      </div>
    </div>

    <!-- 냉장고 그림 -->
    <template v-else>
      <FridgeCabinet :frozen-chips="frozenChips" :sections="sections" @select="onSelectChip" />
      <p class="small text-body-secondary mt-4 mb-0">
        넣은 지 오래된 재료부터 보여 줘요. 흐린 그림은 최근에 다 쓴 재료이고, 누르면 다시 넣어요.<br />
        먼저 쓸 재료는 넣은 날짜와 재료마다 다른 보관 기간을 함께 보고 골라요.
      </p>
    </template>

    <!-- 하단 바: 먼저 쓸 재료 + 추천받기 (재료가 없어도 한 문장 요청으로 추천받을 수 있어 보여 줌) -->
    <div v-if="!isLoading && !errorMessage" class="bottom-bar">
      <div class="bottom-bar-inner">
        <p v-if="useFirstChips.length > 0" class="use-first mb-0">
          <strong>먼저 쓸 재료 {{ useFirstChips.length }}개</strong>
          <span class="use-first-names">{{ useFirstNames }}</span>
        </p>
        <BaseButton class="recommend-button" @click="openRecommend">
          {{ chips.length > 0 ? '이 재료로 추천받기' : '먹고 싶은 요리 추천받기' }}
        </BaseButton>
      </div>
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
      @recommend="recommendWith"
    />
    <BaseModal
      :open="isRecommendOpen"
      title="추천 레시피"
      width="960px"
      scrollable
      @close="closeRecommend"
    >
      <RecommendSection
        v-if="!isLoading"
        :chips="chips"
        :group-ids="recommendGroupIds"
        @pick="setRecommendGroups"
        @close="closeRecommend"
      />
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
import FridgeCabinet from '@/components/fridge/FridgeCabinet.vue'
import FridgeTabs from '@/components/fridge/FridgeTabs.vue'
import RecommendSection from '@/components/recipe/RecommendSection.vue'
import { useRecommendationStore } from '@/stores/recommendation'
import { useToastStore } from '@/stores/toast'
import { buildChips, buildEmptyChips, buildSections, isAllFrozen } from '@/utils/chips'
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
// 추천에 쓸 재료 그룹 번호 (?groups=3,7, 주소에 두어 레시피 상세에서 돌아와도 그대로)
const recommendGroupIds = computed(() =>
  (route.query.groups ?? '').split(',').map(Number).filter(Boolean),
)

// 칩 목록 (N일째는 브라우저의 오늘 날짜 기준)
const chips = computed(() => buildChips(items.value, todayString()))
const useFirstChips = computed(() => chips.value.filter((chip) => chip.isUseFirst))
const useFirstNames = computed(() => useFirstChips.value.map((chip) => chip.name).join(', '))

// 냉장고 그림의 자리: 모두 얼린 재료는 냉동실, 나머지는 분류별 칸
const frozenChips = computed(() => chips.value.filter(isAllFrozen))
const sections = computed(() => {
  const coldChips = chips.value.filter((chip) => !isAllFrozen(chip))
  return buildSections(coldChips, buildEmptyChips(recentlyUsed.value))
})

const title = computed(() => {
  if (isLoading.value || errorMessage.value) return '내 재료'
  if (chips.value.length === 0) return '냉장고가 비어 있어요'
  return `냉장고에 재료 ${chips.value.length}개가 있어요`
})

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

// 재료 메뉴의 "○○이 들어가는 요리 추천" (REC-06)
function recommendWith(chip) {
  isMenuOpen.value = false
  recommendation.clear()
  setRecommendGroups([chip.groupId])
}

function setRecommendGroups(ids) {
  router.replace({ query: { recommend: '1', groups: ids.join(',') || undefined } })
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
/* 마지막 내용이 하단 바에 가리지 않게 */
.fridge-page {
  padding-bottom: 64px;
}

.head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 20px;
  margin-bottom: 26px;
}

.head-actions {
  display: flex;
  gap: 8px;
}

/* 하단 바 안쪽: 본문과 같은 너비 */
.bottom-bar-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  max-width: var(--content-max-width);
  margin: 0 auto;
  padding: 14px var(--content-padding-x);
}

.use-first {
  min-width: 0; /* 이름이 길면 줄이 넘치지 않고 말줄임표로 */
}

.use-first-names {
  display: block;
  overflow: hidden;
  color: var(--color-text-muted);
  font-size: 14px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.recommend-button {
  flex-shrink: 0;
  margin-left: auto;
}

/* 휴대폰 너비: 버튼을 가로로 꽉 차게 */
@media (max-width: 767.98px) {
  .fridge-page {
    padding-bottom: 112px;
  }

  .head {
    display: block;
    margin-bottom: 18px;
  }

  .head-actions {
    margin-top: 16px;
  }

  .head-actions > * {
    flex: 1;
    padding-right: 8px;
    padding-left: 8px;
    font-size: 15px;
  }

  .bottom-bar-inner {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    justify-content: stretch;
    gap: 8px;
    padding-top: 10px;
    padding-bottom: 10px;
  }

  .use-first {
    display: flex;
    gap: 8px;
    font-size: 14px;
    white-space: nowrap;
  }

  .recommend-button {
    width: 100%;
  }
}
</style>
