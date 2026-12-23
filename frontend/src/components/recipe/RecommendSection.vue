<!--
  추천 모달의 본문입니다. (REC-01, 내 재료 화면의 "이 재료로 추천받기"와 재료 메뉴의 추천 버튼)
  먼저 쓸 재료 / 지금 바로 / 하나만 더 세 묶음으로 보여 주고, 빈 묶음은 숨깁니다.
  한 문장으로 요청하거나 재료를 고르면(REC-06) 그에 맞는 레시피 한 묶음으로 보여 줍니다.
  재료가 1개만 부족한 카드 아래에는 "장보기에 담기" 버튼이 있습니다. (REC-08)
-->
<template>
  <section>
    <!-- 한 문장 요청 -->
    <RecommendQueryForm
      v-model="queryText"
      class="mb-3"
      :searching="store.isSearching"
      :notice="store.notice"
      @search="search"
    />

    <!-- 재료 골라서 추천받기 -->
    <IngredientPicker
      v-model:selected-ids="selectedIds"
      class="mb-4"
      :chips="chips"
      :used-ids="pickedIds"
      @pick="pick"
    />

    <!-- 내 재료로 추천 보기 (요청이나 고른 재료로 받은 결과일 때만), 새로 추천 받기 -->
    <div v-if="sections.length > 0" class="d-flex justify-content-end gap-2 mb-3">
      <BaseButton
        v-if="isQueryResult || pickedGroups.length > 0"
        variant="outline"
        size="sm"
        :disabled="store.isLoading"
        @click="showMine"
      >
        내 재료로 추천 보기
      </BaseButton>
      <BaseButton variant="outline" size="sm" :disabled="store.isLoading" @click="refresh">
        새로 추천 받기
      </BaseButton>
    </div>

    <!-- 불러오는 중: 카드 자리 먼저 표시 -->
    <template v-if="store.isLoading">
      <p class="text-body-secondary" role="status">{{ loadingTarget }} 레시피를 고르고 있어요.</p>
      <div class="cards placeholder-glow" aria-hidden="true">
        <div v-for="number in 3" :key="number" class="recipe">
          <div class="recipe-image placeholder"></div>
          <div>
            <span class="placeholder col-10 mb-2"></span>
            <span class="placeholder col-6"></span>
          </div>
        </div>
      </div>
    </template>

    <!-- 보여 줄 추천이 없음: 실패, 또는 첫 요청이 요리와 관계없음 (전에 받은 추천이 있으면 그 카드를 보여 줌) -->
    <div v-else-if="!store.result" class="card">
      <div class="card-body text-center py-4">
        <p v-if="store.isFailed" class="mb-3" role="alert">추천을 불러오지 못했어요</p>
        <p v-else class="mb-3">내 재료로 추천을 받아 볼 수도 있어요</p>
        <div class="d-flex justify-content-center gap-2">
          <BaseButton variant="outline" @click="showMine">내 재료로 추천 보기</BaseButton>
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

    <!-- 요청이나 재료에 맞는 레시피가 없음 -->
    <div v-else-if="sections.length === 0" class="card">
      <div class="card-body text-center py-4">
        <p class="mb-3">{{ emptyTarget }} 레시피를 찾지 못했어요</p>
        <div class="d-flex justify-content-center gap-2">
          <BaseButton
            v-if="isQueryResult || pickedGroups.length > 0"
            variant="outline"
            @click="showMine"
          >
            내 재료로 추천 보기
          </BaseButton>
          <BaseButton :to="{ name: 'recipes' }">레시피 검색하기</BaseButton>
        </div>
      </div>
    </div>

    <template v-else>
      <div v-if="useFirstText" class="mb-4">
        <p class="mb-0">
          <strong>먼저 쓸 재료</strong> <span class="text-body-secondary">{{ useFirstText }}</span>
        </p>
        <p class="small text-body-secondary mb-0">오래된 재료는 상태를 확인하고 쓰세요.</p>
      </div>

      <!-- 묶음별 카드 -->
      <div v-for="section in sections" :key="section.key" class="mb-5">
        <h3 class="section-title">{{ section.title }}</h3>
        <p v-if="section.note" class="text-body-secondary mb-0">{{ section.note }}</p>
        <ul class="cards list-unstyled mb-0">
          <li v-for="card in section.cards" :key="card.impression_id">
            <!-- 상세가 추천 이유를 보여 주고 클릭을 기록하도록 노출 번호를 같이 넘김 -->
            <RouterLink
              :to="{
                name: 'recipe-detail',
                params: { id: card.recipe.recipe_id },
                query: { impression_id: card.impression_id },
              }"
              class="recipe text-body"
            >
              <!-- 이미지가 없으면 같은 크기의 빈칸 -->
              <img
                v-if="card.recipe.image_url"
                :src="card.recipe.image_url"
                alt=""
                width="400"
                height="300"
                loading="lazy"
                class="recipe-image"
              />
              <div v-else class="recipe-image"></div>

              <div class="recipe-text">
                <h4 class="recipe-name">{{ card.recipe.recipe_name }}</h4>
                <p class="owned mb-0">{{ ownedText(card) }}</p>
                <!-- 여러 재료를 골랐으면 그중 어떤 재료를 쓰는지 -->
                <p v-if="pickedGroups.length > 1" class="small mb-0">
                  <strong>고른 재료:</strong> {{ card.picked_names.join(', ') }}
                </p>
                <p class="small text-body-secondary mb-0">{{ card.reason }}</p>

                <!-- 부족한 재료와 대신 쓸 재료 (2개 이상 부족한 카드는 요청 추천에만 있음) -->
                <p v-if="card.missing_groups.length === 1" class="small mt-1 mb-0">
                  <strong>{{ card.missing_groups[0].group_name }}</strong
                  >만 있으면 돼요
                </p>
                <p v-else-if="card.missing_groups.length > 1" class="small mt-1 mb-0">
                  <strong>부족한 재료:</strong> {{ missingText(card.missing_groups) }}
                </p>
                <p
                  v-for="substitute in card.substitutes"
                  :key="substitute.missing"
                  class="small text-body-secondary mb-0"
                >
                  {{ substituteText(card, substitute) }}
                </p>
              </div>
            </RouterLink>

            <!-- 카드 전체가 링크라 버튼은 카드 밖에 둠 (group_id가 없는 재료는 담을 수 없어 숨김) -->
            <div v-if="buyableGroup(card)" class="recipe-action">
              <AddToShoppingButton
                :group-id="buyableGroup(card).group_id"
                :name="buyableGroup(card).group_name"
              />
            </div>
          </li>
        </ul>
      </div>
    </template>
  </section>
</template>

<script setup>
import { computed, ref } from 'vue'

import BaseButton from '@/components/common/BaseButton.vue'
import IngredientPicker from '@/components/recipe/IngredientPicker.vue'
import RecommendQueryForm from '@/components/recipe/RecommendQueryForm.vue'
import AddToShoppingButton from '@/components/shopping/AddToShoppingButton.vue'
import { useRecommendationStore } from '@/stores/recommendation'
import { useToastStore } from '@/stores/toast'
import { daysSince } from '@/utils/chips'
import { todayString, withJosa } from '@/utils/format'

const props = defineProps({
  // 내 재료 칩 (buildChips()가 만든 칩)
  chips: { type: Array, required: true },
  // 고른 재료 그룹 번호 (비었으면 내 재료 전체로 추천)
  groupIds: { type: Array, required: true },
})

// pick: 추천에 쓸 재료를 바꿨을 때 (재료 그룹 번호 목록, 비었으면 내 재료 전체)
// close: "재료 넣으러 가기"를 눌렀을 때 (모달을 닫으면 내 재료 화면)
const emit = defineEmits(['close', 'pick'])

const store = useRecommendationStore()
const toast = useToastStore()

// 지금 보여 주는 추천이 한 문장 요청의 결과인지
const isQueryResult = computed(() => store.result?.basis === 'query')

// 고른 재료로 받은 추천이면 그 재료들 [{ group_id, group_name }] (아니면 빈 배열)
const pickedGroups = computed(() => store.result?.picked_groups ?? [])
const pickedIds = computed(() => pickedGroups.value.map((group) => group.group_id))

// 지금 골라 둔 재료 (추천받기를 누르기 전에는 결과와 다를 수 있음)
const selectedIds = ref([...props.groupIds])

// 불러오는 중·결과 없음 문구의 앞부분
const loadingTarget = computed(() => {
  if (store.isSearching) return '요청에 맞는'
  return props.groupIds.length > 0 ? '고른 재료가 들어가는' : '내 재료에 맞는'
})
// "돼지고기가 들어가는" / "고른 재료가 들어가는"
const pickedTarget = computed(() => {
  const [first, ...others] = pickedGroups.value
  const name = others.length > 0 ? '고른 재료' : first?.group_name
  return `${withJosa(name, '이', '가')} 들어가는`
})
const emptyTarget = computed(() => {
  if (isQueryResult.value) return '요청에 맞는'
  if (pickedGroups.value.length > 0) return pickedTarget.value
  return '지금 재료로 만들 수 있는'
})

// 입력란의 문장 (상세에서 돌아오면 보고 있던 요청 문장을 다시 채움)
const queryText = ref(store.result?.query ?? '')

// 묶음 순서와 제목 (key: API의 section)
const SECTIONS = [
  { key: 'query', title: '요청에 맞는 레시피', note: '' },
  { key: 'ingredient', title: '', note: '' },
  { key: 'use_first', title: '먼저 쓸 재료로 만들어요', note: '먼저 쓰면 좋은 재료를 써요' },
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
    if (cards.length === 0) continue
    // 요청 추천은 제목 옆에 요청 문장을 보여 줌 (입력란의 글자는 바꾸는 중일 수 있음)
    let { title, note } = section
    if (section.key === 'query') note = `"${store.result.query}"`
    if (section.key === 'ingredient') {
      title = `${pickedTarget.value} 레시피`
      note =
        pickedGroups.value.length > 1
          ? '고른 재료를 많이 쓰는 레시피부터 골랐어요'
          : '부족한 재료가 적은 레시피부터 골랐어요'
    }
    list.push({ ...section, title, note, cards })
  }
  return list
})

// 먼저 쓸 재료: "대파 6일째, 애호박 3일째"
const useFirstText = computed(() => {
  const names = []
  for (const group of store.result?.use_first_groups ?? []) {
    names.push(`${group.group_name} ${daysSince(group.purchase_date, todayString())}일째`)
  }
  return names.join(', ')
})

// 보관한 추천이 없을 때만 받음 (상세에서 돌아왔을 때는 보관한 추천을 그대로 보여 줌)
if (!store.result && !store.isLoading) {
  if (props.groupIds.length > 0) store.load('ingredient', { group_ids: props.groupIds })
  else store.load('home')
}

// 장보기에 담을 재료: 하나만 부족하고 재료 그룹이 있을 때 (아니면 null)
function buyableGroup(card) {
  if (card.missing_groups.length !== 1) return null
  return card.missing_groups[0].group_id ? card.missing_groups[0] : null
}

// 가진 재료 수와, 그중 먼저 쓸 재료 수
function ownedText(card) {
  const text =
    card.owned_cnt === card.total_cnt
      ? '재료가 다 있어요'
      : `재료 ${card.total_cnt}개 중 ${card.owned_cnt}개 있어요`
  if (card.use_first_used_cnt === 0) return text
  return `${text} (먼저 쓸 재료 ${card.use_first_used_cnt}개)`
}

// 부족한 재료 이름은 2개까지, 나머지는 개수로
function missingText(groups) {
  const text = `${groups[0].group_name}, ${groups[1].group_name}`
  if (groups.length === 2) return text
  return `${text} 외 ${groups.length - 2}개`
}

// 대신 쓸 재료 안내 (부족한 재료가 여럿이면 어느 재료 이야기인지 이름을 붙임)
function substituteText(card, substitute) {
  if (card.missing_groups.length === 1) return substitute.suggestion
  return `${substitute.missing}: ${substitute.suggestion}`
}

// 한 문장 요청 (실패 안내는 입력란 아래에 나옴)
function search(query) {
  selectedIds.value = []
  emit('pick', [])
  store.load('query', { query })
}

// 고른 재료로 추천받기
function pick(ids) {
  queryText.value = ''
  emit('pick', ids)
  store.load('ingredient', { group_ids: ids })
}

// 내 재료 추천으로 돌아가기
function showMine() {
  queryText.value = ''
  selectedIds.value = []
  emit('pick', [])
  store.load('home')
}

// 새로 추천 받기: 요청이나 고른 재료로 받은 결과면 같은 조건으로 다시 요청
async function refresh() {
  if (isQueryResult.value) {
    queryText.value = store.result.query
    search(store.result.query)
    return
  }
  if (pickedIds.value.length > 0) {
    selectedIds.value = [...pickedIds.value]
    await store.load('ingredient', { group_ids: selectedIds.value })
  } else {
    await store.load('refresh')
  }
  if (store.isFailed) toast.show('새 추천을 불러오지 못했어요', { type: 'warning' })
}
</script>

<style scoped>
.section-title {
  margin-bottom: 2px;
  font-size: 20px;
  letter-spacing: -0.015em;
}

.cards {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 24px 20px;
  margin-top: 14px;
}

.recipe {
  display: block;
}

.recipe:hover .recipe-name {
  text-decoration: underline;
  text-underline-offset: 3px;
}

/* 카드 이미지: 크기가 달라도 같은 비율로 자름 */
.recipe-image {
  display: block;
  width: 100%;
  height: auto;
  margin-bottom: 12px;
  border-radius: var(--radius-lg);
  aspect-ratio: 4 / 3;
  object-fit: cover;
  background: var(--color-surface-muted);
}

.recipe-name {
  margin-bottom: 2px;
  font-size: 17px;
}

.owned {
  color: var(--color-text-sub);
  font-size: 14px;
  font-weight: 600;
}

.recipe-action {
  margin-top: 10px;
}

/* 휴대폰 너비: 사진은 왼쪽에 작게, 글은 오른쪽에 */
@media (max-width: 767.98px) {
  .cards {
    grid-template-columns: minmax(0, 1fr);
    gap: 18px;
  }

  .recipe {
    display: grid;
    grid-template-columns: 112px minmax(0, 1fr);
    gap: 14px;
  }

  .recipe-image {
    margin: 0;
    aspect-ratio: 1;
  }

  .recipe-name {
    font-size: 16px;
  }

  .recipe-action {
    margin-left: 126px; /* 사진 112px + 간격 14px */
  }
}
</style>
