<!--
  추천 모달의 본문입니다. (REC-01, 내 재료 화면의 "이 재료로 추천받기")
  먼저 쓸 재료 / 지금 바로 / 하나만 더 세 묶음으로 보여 주고, 빈 묶음은 숨깁니다.
  TODO(REC-01): 한 문장 요청 입력창
  TODO(REC-08, P1): "하나만 더 있으면" 카드의 "장보기 메모에 추가" 버튼
-->
<template>
  <section>
    <!-- 새로 추천 받기 (제목은 모달에 있음) -->
    <div v-if="sections.length > 0" class="text-end mb-3">
      <BaseButton variant="outline" size="sm" :disabled="store.isLoading" @click="refresh">
        새로 추천 받기
      </BaseButton>
    </div>

    <!-- 불러오는 중: 카드 자리 먼저 표시 -->
    <template v-if="store.isLoading">
      <p class="text-body-secondary" role="status">내 재료에 맞는 레시피를 고르고 있어요.</p>
      <div class="row row-cols-3 g-3 placeholder-glow" aria-hidden="true">
        <div v-for="number in 3" :key="number" class="col">
          <div class="card overflow-hidden">
            <div class="card-image placeholder"></div>
            <div class="card-body">
              <span class="placeholder col-6 mb-2"></span>
              <span class="placeholder col-10"></span>
            </div>
          </div>
        </div>
      </div>
    </template>

    <!-- 실패 (전에 받은 추천이 있으면 그 카드를 보여 줌) -->
    <div v-else-if="!store.result" class="card">
      <div class="card-body text-center py-4">
        <p class="mb-3" role="alert">추천을 불러오지 못했어요</p>
        <div class="d-flex justify-content-center gap-2">
          <BaseButton variant="outline" @click="store.load('home')">다시 시도</BaseButton>
          <BaseButton :to="{ name: 'recipes' }">레시피 검색하기</BaseButton>
        </div>
      </div>
    </div>

    <!-- 재고 없음 -->
    <div v-else-if="store.result.basis === 'empty'" class="card">
      <div class="card-body text-center py-4">
        <p class="mb-3">재료를 등록하면 맞춤 추천을 받을 수 있어요</p>
        <BaseButton @click="emit('close')">재료 넣으러 가기</BaseButton>
      </div>
    </div>

    <!-- 재료는 있지만 맞는 레시피가 없음 -->
    <div v-else-if="sections.length === 0" class="card">
      <div class="card-body text-center py-4">
        <p class="mb-3">지금 재료로 만들 수 있는 레시피를 찾지 못했어요</p>
        <BaseButton :to="{ name: 'recipes' }">레시피 검색하기</BaseButton>
      </div>
    </div>

    <template v-else>
      <!-- 먼저 쓸 재료 띠 -->
      <div
        v-if="store.result.use_first_groups.length > 0"
        class="use-first-bar d-flex flex-wrap align-items-center gap-2 rounded-4 px-3 py-2 mb-4"
      >
        <span class="fw-bold">먼저 쓸 재료</span>
        <span
          v-for="group in store.result.use_first_groups"
          :key="group.group_id"
          class="badge rounded-pill text-bg-light border"
        >
          {{ group.group_name }} · {{ daysSince(group.purchase_date, todayString()) }}일째
        </span>
      </div>

      <!-- 묶음별 카드 -->
      <div v-for="section in sections" :key="section.key" class="mb-4">
        <h3 class="h6 fw-bold mb-2">
          {{ section.title }}
          <span class="small fw-normal text-body-secondary">{{ section.note }}</span>
        </h3>
        <ul class="row row-cols-3 g-3 list-unstyled mb-0">
          <li v-for="card in section.cards" :key="card.impression_id" class="col">
            <!-- 상세가 추천 이유를 보여 주고 클릭을 기록하도록 노출 번호를 같이 넘김 -->
            <RouterLink
              :to="{
                name: 'recipe-detail',
                params: { id: card.recipe.recipe_id },
                query: { impression_id: card.impression_id },
              }"
              :class="[
                'card h-100 overflow-hidden text-body',
                { 'flex-row': section.key === 'one_more' },
              ]"
            >
              <!-- 이미지가 없으면 같은 크기의 빈칸 -->
              <img
                v-if="card.recipe.image_url"
                :src="card.recipe.image_url"
                alt=""
                loading="lazy"
                :class="section.key === 'one_more' ? 'small-image' : 'card-image'"
              />
              <div v-else :class="section.key === 'one_more' ? 'small-image' : 'card-image'"></div>

              <div class="card-body">
                <div class="d-flex flex-wrap gap-1 mb-2">
                  <span v-if="card.use_first_used_cnt > 0" class="badge text-bg-light border">
                    먼저 쓸 재료 {{ card.use_first_used_cnt }}개
                  </span>
                  <span class="owned-badge badge">
                    내 재료 {{ card.owned_cnt }}/{{ card.total_cnt }}
                  </span>
                </div>
                <h4 class="fs-6 fw-bold mb-1">{{ card.recipe.recipe_name }}</h4>
                <p class="small text-body-secondary mb-0">{{ card.reason }}</p>

                <!-- 부족한 재료와 대신 쓸 재료 (부족 재료는 많아야 1개) -->
                <p
                  v-for="group in card.missing_groups"
                  :key="group.group_name"
                  class="small mt-2 mb-0"
                >
                  <span class="fw-bold">{{ group.group_name }}</span
                  >만 있으면 돼요
                </p>
                <p
                  v-for="substitute in card.substitutes"
                  :key="substitute.missing"
                  class="small text-body-secondary mb-0"
                >
                  {{ substitute.suggestion }}
                </p>
              </div>
            </RouterLink>
          </li>
        </ul>
      </div>
    </template>
  </section>
</template>

<script setup>
import { computed } from 'vue'

import BaseButton from '@/components/common/BaseButton.vue'
import { useRecommendationStore } from '@/stores/recommendation'
import { useToastStore } from '@/stores/toast'
import { daysSince } from '@/utils/chips'
import { todayString } from '@/utils/format'

// close: "재료 넣으러 가기"를 눌렀을 때 (모달을 닫으면 내 재료 화면)
const emit = defineEmits(['close'])

const store = useRecommendationStore()
const toast = useToastStore()

// 묶음 순서와 제목 (key: API의 section)
const SECTIONS = [
  { key: 'use_first', title: '먼저 쓸 재료로 만들어요', note: '넣은 지 오래된 재료를 써요' },
  { key: 'ready_now', title: '지금 바로 만들 수 있어요', note: '양념은 빼고 셌어요' },
  { key: 'one_more', title: '하나만 더 있으면', note: '재료 1개만 더 있으면 만들 수 있어요' },
]

// 추천 카드를 묶음별로 나눔 (빈 묶음은 뺌)
const sections = computed(() => {
  const list = []
  if (!store.result) return list

  for (const section of SECTIONS) {
    const cards = []
    for (const card of store.result.recipes) {
      if (card.section === section.key) cards.push(card)
    }
    if (cards.length > 0) list.push({ ...section, cards })
  }
  return list
})

// 보관한 추천이 없을 때만 받음 (상세에서 돌아왔을 때는 보관한 추천을 그대로 보여 줌)
if (!store.result && !store.isLoading) store.load('home')

async function refresh() {
  await store.load('refresh')
  if (store.isFailed) toast.show('새 추천을 불러오지 못했어요', { type: 'warning' })
}
</script>

<style scoped>
.use-first-bar {
  background: var(--color-surface-muted);
}

.owned-badge {
  background: var(--color-primary-soft);
  color: var(--color-primary-dark);
}

/* 카드 이미지: 크기가 달라도 같은 높이로 자름 */
.card-image {
  width: 100%;
  height: 130px;
  object-fit: cover;
  background: var(--color-avatar-bg);
}

/* "하나만 더 있으면" 카드의 왼쪽 작은 이미지 */
.small-image {
  flex-shrink: 0;
  width: 88px;
  object-fit: cover;
  background: var(--color-avatar-bg);
}
</style>
