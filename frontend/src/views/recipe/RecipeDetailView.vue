<!--
  레시피 상세 화면입니다. (REC-03, 비회원도 볼 수 있음)
  보유 표시와 "내 재료 N/M"은 로그인했을 때만 응답에 들어 있습니다.
  추천 카드(REC-01)에서 들어오면(?impression_id=) 추천 이유를 보여 주고 클릭을 기록합니다.
-->
<template>
  <section>
    <!-- 불러오는 중 / 실패 / 내용 -->
    <p v-if="loading" class="text-body-secondary text-center py-5" role="status">
      레시피를 불러오는 중이에요.
    </p>
    <p v-else-if="errorMessage" class="alert alert-danger" role="alert">{{ errorMessage }}</p>

    <template v-else>
      <!-- 비활성 레시피: 안내만 띄우고 내용은 그대로 보여 줌 -->
      <p v-if="!recipe.is_active" class="alert alert-warning" role="alert">삭제된 레시피예요</p>

      <!-- 머리 영역: 이미지 + 기본 정보 -->
      <div class="top">
        <div>
          <!-- 이미지가 없으면 같은 크기의 빈칸 -->
          <img
            v-if="recipe.image_url"
            :src="recipe.image_url"
            :alt="recipe.recipe_name"
            class="main-image"
          />
          <div v-else class="main-image"></div>
        </div>

        <div class="d-flex flex-column">
          <h1 class="h3 fw-bolder mb-2">{{ recipe.recipe_name }}</h1>
          <p class="text-body-secondary mb-2">{{ info }}</p>
          <!-- 사용자가 공유한 레시피만 -->
          <RouterLink
            v-if="recipe.feed_post_id"
            :to="{ name: 'post-detail', params: { id: recipe.feed_post_id } }"
            class="small fw-bold mb-2"
          >
            원본 글 보기
          </RouterLink>
          <!-- 비회원은 total_cnt가 null이라 표시하지 않음 -->
          <p v-if="recipe.total_cnt" class="fw-bold mb-0">
            재료 {{ recipe.total_cnt }}개 중 {{ recipe.owned_cnt }}개가 냉장고에 있어요
          </p>
          <!-- 추천에서 들어온 경우만 -->
          <p v-if="recipe.recommendation" class="recommend-reason rounded-3 px-3 py-2 mt-3 mb-0">
            <span class="fw-bold">추천 이유</span> {{ recipe.recommendation.reason }}
          </p>

          <!-- 삭제된 레시피는 요리 완료와 공유를 할 수 없음 -->
          <div v-if="recipe.is_active" class="complete">
            <BaseButton size="lg" @click="complete">요리 완료</BaseButton>
            <RecipeShareButton :recipe="recipe" />
          </div>
        </div>
      </div>

      <div class="columns">
        <div>
          <!-- 재료 -->
          <h2 class="h5 fw-bold mb-3">재료</h2>
          <p v-if="recipe.ingredients.length === 0" class="text-body-secondary mb-4">
            재료 정보가 없어요
          </p>
          <ul v-else class="ingredients list-unstyled mb-0">
            <li
              v-for="item in recipe.ingredients"
              :key="item.recipe_ingredient_id"
              class="ingredient"
            >
              <span class="fw-bold">{{ item.ingredient_name }}</span>
              <span class="small text-body-secondary">{{ item.amount_text }}</span>
              <span v-if="getBadge(item)" :class="['owned', getBadge(item).style]">
                {{ getBadge(item).label }}
              </span>
            </li>
          </ul>
        </div>

        <div>
          <!-- 조리 순서 -->
          <h2 class="h5 fw-bold mb-3">조리 순서</h2>
          <p v-if="recipe.steps.length === 0" class="text-body-secondary mb-4">
            조리 순서 정보가 없어요
          </p>
          <ol v-else class="list-unstyled mb-4">
            <li v-for="step in recipe.steps" :key="step.order" class="step">
              <img
                v-if="step.image_url"
                :src="step.image_url"
                alt=""
                loading="lazy"
                class="step-image"
              />
              <p class="mb-0">
                <span class="fw-bold">{{ step.order }}.</span>
                {{ step.text }}
              </p>
            </li>
          </ol>

          <!-- 조리 팁 (없는 레시피도 있음) -->
          <template v-if="recipe.tip">
            <h2 class="h5 fw-bold mb-3">조리 팁</h2>
            <p class="mb-0">{{ recipe.tip }}</p>
          </template>
        </div>
      </div>
    </template>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { fetchRecipe, recordImpressionClick } from '@/api/recipes'
import BaseButton from '@/components/common/BaseButton.vue'
import RecipeShareButton from '@/components/recipe/RecipeShareButton.vue'
import { useToastStore } from '@/stores/toast'

const route = useRoute()
const router = useRouter()
const toast = useToastStore()

const recipe = ref(null)
const loading = ref(true)
const errorMessage = ref('')

// 이름 아래 한 줄: 요리 종류, 조리 방법, 인분, 출처 (값이 없는 항목은 뺌)
const info = computed(() => {
  const source = recipe.value.source === 'public' ? '공공 레시피' : recipe.value.author
  const parts = [
    recipe.value.dish_type,
    recipe.value.cooking_method,
    `${recipe.value.servings}인분`,
    source,
  ]
  return parts.filter(Boolean).join(', ')
})

// 주소의 레시피 번호가 바뀔 때마다 다시 불러옴 (처음 열 때 포함)
watch(() => route.params.id, load, { immediate: true })

async function load(id) {
  // 다른 화면으로 나갈 때도 번호가 바뀌므로 그때는 요청하지 않음
  if (route.name !== 'recipe-detail') return

  loading.value = true
  errorMessage.value = ''
  try {
    recipe.value = await fetchRecipe(id, route.query.impression_id)
    recordClick()
  } catch (error) {
    // 없는 번호면 서버 문구 대신 화면에 맞는 문구
    errorMessage.value = error.status === 404 ? '레시피를 찾을 수 없어요' : error.message
  } finally {
    loading.value = false
  }
}

// 추천에서 들어온 경우 클릭 기록 (실패해도 화면에는 영향이 없어서 알리지 않음)
function recordClick() {
  const recommendation = recipe.value.recommendation
  if (recommendation) recordImpressionClick(recommendation.impression_id).catch(() => {})
}

// 재료 옆 표시 (없으면 null)
// 비회원(owned_status가 null)과 물·육수류(unknown)는 표시하지 않고, 양념은 보유 여부와 관계없이 "양념"
function getBadge(item) {
  if (!item.owned_status || item.owned_status === 'unknown') return null
  if (item.is_seasoning) return { label: '양념', style: 'is-seasoning' }
  if (item.owned_status === 'owned') return { label: '있어요', style: 'is-owned' }
  return { label: '없어요', style: 'is-missing' }
}

function complete() {
  // 비회원: 로그인 화면으로 보내고, 로그인하면 이 화면으로 돌아옴
  if (!recipe.value.can_complete) {
    toast.show('로그인하면 요리 완료를 기록할 수 있어요')
    router.push({ name: 'login', query: { redirect: route.fullPath } })
    return
  }
  // 추천에서 들어왔으면 노출 번호도 넘김 (추천이 요리로 이어졌는지 기록하는 데 씀)
  router.push({
    name: 'recipe-complete',
    params: { id: recipe.value.recipe_id },
    query: { impression_id: recipe.value.recommendation?.impression_id },
  })
}
</script>

<style scoped>
/* 큰 사진과 기본 정보 */
.top {
  display: grid;
  grid-template-columns: minmax(0, 7fr) minmax(0, 5fr);
  gap: 48px;
  margin-bottom: 56px;
}

/* 대표 이미지: 크기가 달라도 같은 비율로 자름 */
.main-image {
  width: 100%;
  aspect-ratio: 3 / 2;
  object-fit: cover;
  background: var(--color-surface-muted);
}

.recommend-reason {
  background: var(--color-primary-soft);
}

/* 요리 완료와 공유하기 */
.complete {
  display: flex;
  gap: 8px;
  margin-top: auto;
  padding-top: 24px;
}

/* 재료는 왼쪽, 조리 순서는 오른쪽 */
.columns {
  display: grid;
  grid-template-columns: 360px minmax(0, 1fr);
  gap: 64px;
}

.ingredient {
  display: flex;
  align-items: baseline;
  gap: 8px;
  padding: 7px 0;
}

/* 냉장고에 있는지: 빨강은 경고로 읽혀서 쓰지 않음 */
.owned {
  flex-shrink: 0;
  margin-left: auto;
  padding: 2px 9px;
  border-radius: var(--radius-sm);
  font-size: 13px;
  font-weight: 600;
}

.is-owned {
  background: #dcebe4;
  color: #2f5c33;
}

.is-seasoning {
  background: var(--color-butter);
}

.is-missing {
  color: var(--color-text-muted);
}

.step {
  display: flex;
  gap: 20px;
  margin-bottom: 24px;
  line-height: 1.65;
}

/* 조리 순서 이미지: 글이 길어도 줄어들지 않게 크기 고정 */
.step-image {
  flex-shrink: 0;
  width: 200px;
  height: 140px;
  object-fit: cover;
}

/* 휴대폰 너비 */
@media (max-width: 767.98px) {
  .top {
    grid-template-columns: minmax(0, 1fr);
    gap: 20px;
    margin-bottom: 36px;
  }

  .main-image {
    width: calc(100% + var(--content-padding-x) * 2);
    max-width: none;
    margin: -20px calc(var(--content-padding-x) * -1) 0;
    aspect-ratio: 5 / 4;
  }

  /* 요리 완료가 남은 너비를 채움 */
  .complete .btn {
    flex: 1;
  }

  .columns {
    grid-template-columns: minmax(0, 1fr);
    gap: 36px;
  }

  .step {
    gap: 14px;
  }

  .step-image {
    width: 112px;
    height: 84px;
  }
}
</style>
