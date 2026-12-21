<!--
  내 재료 화면입니다. (INV-04)
  재고를 분류별 칩으로 보여 주고, 최근 14일 안에 다 쓴 재료는 빈 칩으로 보여 줍니다.
  칩 메뉴(다 씀·칩 끄기)는 #52, 빈 칩 다시 추가·그룹 검색 추가는 #51, 캡처는 INV-01에서 연결합니다.
-->
<template>
  <section class="pb-5">
    <!-- 머리 영역: 제목 + 버튼 -->
    <div class="d-flex flex-wrap align-items-start justify-content-between gap-3 mb-3">
      <div>
        <h1 class="h3 fw-bolder mb-1">지금 냉장고에 있는 재료를 확인해 주세요</h1>
        <p class="text-body-secondary mb-0">
          없어진 재료는 눌러서 빼고, 새로 산 재료는 넣어 주세요.
        </p>
      </div>
      <div class="d-flex gap-2">
        <!-- TODO(INV-01): 캡처 업로드 화면 연결 -->
        <BaseButton variant="outline" disabled>캡처로 재료 체크</BaseButton>
        <BaseButton @click="isAddOpen = true">+ 재료 넣기</BaseButton>
      </div>
    </div>

    <!-- 범례 -->
    <p class="small text-body-secondary mb-3">
      <span class="legend-dot legend-dot--filled"></span> 있음
      <span class="legend-dot ms-2"></span> 최근 다 씀 · 넣은 지 오래된 순으로 보여 줘요 · ×2는 같은
      재료를 두 번 넣었다는 뜻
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
        <BaseButton @click="isAddOpen = true">+ 재료 넣기</BaseButton>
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

    <!-- 하단 바: 있음 N개 · 먼저 쓸 재료 -->
    <div
      v-if="!isLoading && chips.length > 0"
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
      <!-- TODO(REC-01): 추천 결과 화면 연결 -->
      <BaseButton disabled>이 재료로 추천받기</BaseButton>
    </div>

    <AddItemsModal :open="isAddOpen" @close="isAddOpen = false" @saved="onItemsSaved" />
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'

import { fetchInventory } from '@/api/inventory'
import BaseButton from '@/components/common/BaseButton.vue'
import AddItemsModal from '@/components/fridge/AddItemsModal.vue'
import ChipSection from '@/components/fridge/ChipSection.vue'
import { useToastStore } from '@/stores/toast'
import { buildChips, buildEmptyChips, buildSections } from '@/utils/chips'
import { todayString } from '@/utils/format'

const toast = useToastStore()

// 서버 응답 (구매 건 목록, 빈 칩 그룹)
const items = ref([])
const recentlyUsed = ref([])

// 화면 상태
const isLoading = ref(true) // 첫 그리기 때 빈 화면이 잠깐 보이지 않게 true로 시작
const errorMessage = ref('')
const isAddOpen = ref(false)

// 칩·분류 묶음 (N일째는 브라우저의 오늘 날짜 기준)
const chips = computed(() => buildChips(items.value, todayString()))
const sections = computed(() => buildSections(chips.value, buildEmptyChips(recentlyUsed.value)))
const useFirstChips = computed(() => chips.value.filter((chip) => chip.isUseFirst))

// 내 재료 불러오기
async function load() {
  isLoading.value = true
  errorMessage.value = ''
  try {
    const data = await fetchInventory()
    items.value = data.results
    recentlyUsed.value = data.recently_used
  } catch (error) {
    errorMessage.value = error.message || '재료를 불러오지 못했어요.'
  } finally {
    isLoading.value = false
  }
}

// 재료를 넣으면 창을 닫고 알린 뒤 다시 불러옴
function onItemsSaved(createdItems) {
  isAddOpen.value = false
  toast.show(`재료 ${createdItems.length}개를 넣었어요.`, { type: 'success' })
  load()
}

// 칩을 누르면 (TODO(#52): 칩 메뉴, TODO(#51): 빈 칩은 오늘 날짜로 다시 추가)
function onSelectChip() {}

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