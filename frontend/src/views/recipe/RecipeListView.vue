<!--
  레시피 목록 화면입니다. (REC-04, 서비스의 첫 화면이며 비회원도 볼 수 있음)
  검색어·출처·종류·쪽 번호는 주소(?q=두부&source=user&dish_type=반찬&page=2)에 두어, 새로고침하거나 뒤로 가도 그대로 남습니다.
  검색하지 않을 때는 내가 가진 재료가 많은 레시피부터 보여 줍니다. (비회원은 등록된 순서)
  로그인한 사용자에게는 맨 위에 이번 주 챌린지 카드를 보여 줍니다. (SCR-02)
-->
<template>
  <section>
    <WeeklyChallengeCard v-if="isLoggedIn" />

    <!-- 머리 영역: 제목 + 검색창 -->
    <div class="head">
      <h1 class="mb-0">레시피</h1>
      <form class="search" role="search" @submit.prevent="search">
        <input
          v-model="keyword"
          type="search"
          class="form-control"
          placeholder="레시피나 재료 이름"
          aria-label="레시피나 재료 이름"
          maxlength="50"
        />
        <BaseButton type="submit">검색</BaseButton>
      </form>
    </div>

    <!-- 출처 필터: 고른 검색어와 종류는 그대로 두고 1쪽부터 -->
    <ul class="nav nav-underline mb-3" aria-label="레시피 출처">
      <li v-for="source in sources" :key="source.label" class="nav-item">
        <RouterLink
          :to="{ query: { ...route.query, source: source.value, page: undefined } }"
          :class="['nav-link', { active: currentSource === source.value }]"
          :aria-current="currentSource === source.value ? 'page' : undefined"
        >
          {{ source.label }}
        </RouterLink>
      </li>
    </ul>

    <!-- 종류 필터 -->
    <div class="scroll-row d-flex gap-2 mb-4" role="group" aria-label="요리 종류">
      <button
        v-for="type in DISH_TYPES"
        :key="type.label"
        type="button"
        :class="['btn btn-sm rounded-pill', isSelected(type) ? 'btn-deep' : 'btn-white']"
        :aria-pressed="isSelected(type)"
        @click="selectType(type)"
      >
        {{ type.label }}
      </button>
    </div>

    <!-- 목록 자리: 불러오는 중 / 실패 / 결과 없음 / 카드 -->
    <p v-if="loading" class="text-body-secondary text-center py-5" role="status">
      레시피를 불러오는 중이에요.
    </p>
    <p v-else-if="errorMessage" class="alert alert-danger" role="alert">{{ errorMessage }}</p>
    <p v-else-if="recipes.length === 0" class="text-body-secondary text-center py-5" role="status">
      {{ emptyMessage }}
    </p>

    <template v-else>
      <!-- 첫 레시피(isFeatured)는 사진을 크게, 나머지는 사진 격자로 -->
      <ul :class="['recipes list-unstyled', { 'has-featured': isFeatured }]">
        <li v-for="recipe in recipes" :key="recipe.recipe_id" class="recipe">
          <RouterLink
            :to="{ name: 'recipe-detail', params: { id: recipe.recipe_id } }"
            class="recipe-link text-body"
          >
            <!-- 이미지가 없으면 같은 크기의 빈칸 -->
            <img
              v-if="recipe.image_url"
              :src="recipe.image_url"
              alt=""
              loading="lazy"
              class="recipe-image"
            />
            <div v-else class="recipe-image"></div>
            <h2 class="recipe-name">{{ recipe.recipe_name }}</h2>
            <p class="recipe-info">{{ cardInfo(recipe) }}</p>
          </RouterLink>
          <!-- 링크 안에 버튼을 넣을 수 없어서 링크 밖에 둠 (비회원이 누르면 로그인 화면으로) -->
          <LikeButton
            class="recipe-like"
            :target-id="recipe.recipe_id"
            :liked="recipe.is_liked"
            :count="recipe.like_cnt"
            :label="`${recipe.recipe_name} 좋아요`"
            :add="likeRecipe"
            :remove="unlikeRecipe"
            @change="Object.assign(recipe, $event)"
          />
        </li>
      </ul>

      <!-- 쪽 이동 -->
      <nav class="d-flex align-items-center justify-content-center gap-3" aria-label="쪽 이동">
        <BaseButton variant="outline" size="sm" :disabled="page === 1" @click="goToPage(page - 1)">
          이전
        </BaseButton>
        <span class="small text-body-secondary">{{ page }}쪽, 전체 {{ count }}개</span>
        <BaseButton variant="outline" size="sm" :disabled="!hasNext" @click="goToPage(page + 1)">
          다음
        </BaseButton>
      </nav>
    </template>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { fetchRecipes, likeRecipe, unlikeRecipe } from '@/api/recipes'
import { getRefresh } from '@/api/token'
import BaseButton from '@/components/common/BaseButton.vue'
import LikeButton from '@/components/community/LikeButton.vue'
import WeeklyChallengeCard from '@/components/score/WeeklyChallengeCard.vue'

const route = useRoute()
const router = useRouter()

// 로그인 여부 (refresh가 있으면 로그인, 상단 메뉴와 같은 기준)
const isLoggedIn = getRefresh() !== null

// 종류 필터 버튼 (value: API의 dish_type, 전체는 보내지 않음)
const DISH_TYPES = [
  { label: '전체', value: undefined },
  { label: '밥', value: '밥' },
  { label: '국&찌개', value: '국&찌개' },
  { label: '반찬', value: '반찬' },
  { label: '일품', value: '일품' },
  { label: '후식', value: '후식' },
]

// 출처 탭 (value: API의 source, 즐겨찾기는 로그인한 사용자에게만)
const sources = [
  { label: '공공 레시피', value: 'public' },
  { label: '사용자 레시피', value: 'user' },
]
if (isLoggedIn) sources.push({ label: '즐겨찾기', value: 'favorite' })

// 고른 출처 (주소에 없으면 첫 탭인 공공 레시피)
const currentSource = computed(() => route.query.source ?? 'public')

const emptyMessage = computed(() => {
  const { q, dish_type: dishType } = route.query
  if (currentSource.value === 'favorite' && !q && !dishType) {
    return '아직 즐겨찾기한 레시피가 없어요. 레시피 카드의 하트를 눌러 보세요.'
  }
  return '검색 결과가 없어요'
})

// 첫 레시피를 크게 보여 줄지 (검색 결과와 2쪽부터는 모두 같은 크기)
const isFeatured = computed(() => page.value === 1 && !route.query.q)

const keyword = ref('') // 검색창에 입력한 글자
const recipes = ref([])
const count = ref(0) // 전체 결과 수
const page = ref(1)
const hasNext = ref(false)
const loading = ref(true)
const errorMessage = ref('')

// 주소의 검색어·종류·쪽 번호가 바뀔 때마다 목록을 다시 불러옴 (처음 열 때 포함)
watch(() => route.query, load, { immediate: true })

async function load(query) {
  // 다른 화면으로 나갈 때도 주소가 바뀌므로 그때는 요청하지 않음
  if (route.name !== 'recipes') return

  keyword.value = query.q ?? ''
  loading.value = true
  errorMessage.value = ''
  try {
    const data = await fetchRecipes({
      q: query.q,
      dish_type: query.dish_type,
      source: query.source ?? 'public',
      // 검색할 때는 검색어와 가까운 순서 그대로
      sort: query.q ? undefined : 'owned_cnt',
      page: query.page,
    })
    // 늦게 온 응답 버리기: 그사이 조건이 바뀌었으면 이 결과는 쓰지 않음
    if (query !== route.query) return
    recipes.value = data.results
    count.value = data.count
    page.value = data.page
    hasNext.value = data.has_next
  } catch (error) {
    if (query !== route.query) return
    errorMessage.value = error.message
  } finally {
    if (query === route.query) loading.value = false
  }
}

// 카드 아래 한 줄: "반찬, 재료 9개 중 4개 있어요" (사용자 레시피는 종류가 없을 수 있고, 비회원은 total_cnt가 null)
function cardInfo(recipe) {
  const parts = []
  if (recipe.dish_type) parts.push(recipe.dish_type)
  if (recipe.total_cnt) parts.push(`재료 ${recipe.total_cnt}개 중 ${recipe.owned_cnt}개 있어요`)
  return parts.join(', ')
}

function isSelected(type) {
  return route.query.dish_type === type.value
}

// 검색: 고른 출처와 종류는 그대로 두고 1쪽부터
function search() {
  const q = keyword.value.trim() || undefined
  router.push({ query: { ...route.query, q, page: undefined } })
}

// 종류 선택: 검색어와 출처는 그대로 두고 1쪽부터
function selectType(type) {
  router.push({ query: { ...route.query, dish_type: type.value, page: undefined } })
}

function goToPage(number) {
  router.push({ query: { ...route.query, page: number } })
}
</script>

<style scoped>
.head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px 24px;
  margin-bottom: 16px;
}

.search {
  display: flex;
  flex: 0 1 380px;
  gap: 8px;
}

.search .btn {
  flex-shrink: 0;
}

/* 사진 격자: 테두리 없이 사진과 간격으로만 구분 */
.recipes {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 36px 12px;
  margin-bottom: 40px;
}

.recipe {
  position: relative;
}

.recipe-link {
  display: block;
}

.recipe-image {
  width: 100%;
  aspect-ratio: 1;
  object-fit: cover;
  background: var(--color-surface-muted);
}

.recipe-name {
  margin: 12px 0 2px;
  padding-right: 52px; /* 좋아요 버튼 자리 */
  font-size: 16px;
  line-height: 1.4;
}

.recipe-info {
  margin: 0;
  color: var(--color-text-muted);
  font-size: 14px;
}

/* 좋아요: 사진 바로 아래 오른쪽 (사진이 정사각형이라 칸 너비만큼 내려가면 사진 끝) */
.recipe-like {
  position: absolute;
  top: 0;
  right: -8px;
  margin-top: calc(100% + 1px);
}

/* 가장 앞 레시피: 두 칸 너비의 큰 사진과 옆의 큰 이름 */
.has-featured .recipe:first-child {
  grid-column: 1 / -1;
}

.has-featured .recipe:first-child .recipe-link {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  grid-template-rows: 1fr auto auto 1fr;
  column-gap: 48px;
}

.has-featured .recipe:first-child .recipe-image {
  grid-row: 1 / -1;
  aspect-ratio: 3 / 2;
}

.has-featured .recipe:first-child .recipe-name {
  grid-row: 2;
  margin: 0 0 8px;
  padding-right: 0;
  font-size: 34px;
  letter-spacing: -0.02em;
  line-height: 1.3;
  text-wrap: balance;
}

.has-featured .recipe:first-child .recipe-info {
  grid-row: 3;
  font-size: 17px;
}

.has-featured .recipe:first-child .recipe-like {
  top: auto;
  right: auto;
  bottom: 0;
  left: calc(50% + 16px);
  margin-top: 0;
}

/* 휴대폰 너비: 한 줄에 두 개, 큰 사진은 화면 끝까지 */
@media (max-width: 767.98px) {
  .head {
    display: block;
  }

  .search {
    margin-top: 12px;
  }

  .recipes {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 24px 8px;
  }

  .recipe-name {
    margin-top: 10px;
    padding-right: 44px;
    font-size: 15px;
  }

  .recipe-info {
    font-size: 13px;
  }

  .has-featured .recipe:first-child .recipe-link {
    display: block;
  }

  .has-featured .recipe:first-child .recipe-image {
    width: calc(100% + var(--content-padding-x) * 2);
    max-width: none;
    margin: 0 calc(var(--content-padding-x) * -1);
    aspect-ratio: 5 / 4;
  }

  .has-featured .recipe:first-child .recipe-name {
    margin: 14px 0 4px;
    padding-right: 60px;
    font-size: 22px;
  }

  .has-featured .recipe:first-child .recipe-info {
    font-size: 15px;
  }

  .has-featured .recipe:first-child .recipe-like {
    right: -8px;
    bottom: 12px;
    left: auto;
  }
}
</style>
