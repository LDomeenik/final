<!--
  레시피 공유 글 작성·수정 화면입니다. (COM-03, 로그인 필요)
  - 작성: /community/new/recipe (올리면 레시피 탭에도 추가됨)
  - 수정: /community/posts/3/edit-recipe (양식 전체를 다시 저장)
-->
<template>
  <section class="post-form mx-auto">
    <PostTypeTabs v-if="!isEdit" />
    <h1 class="h4 fw-bolder mb-3">{{ isEdit ? '레시피 수정' : '레시피 공유하기' }}</h1>

    <!-- 수정: 기존 글 불러오는 중 / 실패 -->
    <p v-if="loading" class="text-body-secondary text-center py-5" role="status">
      글을 불러오는 중이에요.
    </p>
    <template v-else-if="loadError">
      <p class="alert alert-warning" role="alert">{{ loadError }}</p>
      <BaseButton variant="outline" :to="{ name: 'community' }">피드로</BaseButton>
    </template>

    <form v-else class="card" @submit.prevent="submit">
      <div class="card-body d-grid gap-4">
        <!-- 1. 기본 정보 -->
        <div>
          <label for="recipe-name" class="form-label">메뉴명</label>
          <input
            id="recipe-name"
            v-model="recipeName"
            type="text"
            class="form-control"
            maxlength="100"
            placeholder="예: 우리집 두부조림"
          />
          <p v-if="getError('recipe_name')" class="small text-danger mb-0" role="alert">
            {{ getError('recipe_name') }}
          </p>
        </div>
        <div class="d-flex gap-3">
          <div class="flex-fill">
            <label for="recipe-servings" class="form-label">기준 인분</label>
            <select id="recipe-servings" v-model="servings" class="form-select">
              <option v-for="number in 20" :key="number" :value="number">{{ number }}인분</option>
            </select>
          </div>
          <div class="flex-fill">
            <label for="recipe-dish-type" class="form-label">종류 (선택)</label>
            <select id="recipe-dish-type" v-model="dishType" class="form-select">
              <option :value="null">고르지 않음</option>
              <option v-for="type in DISH_TYPES" :key="type" :value="type">{{ type }}</option>
            </select>
          </div>
        </div>

        <!-- 2. 완성 사진 -->
        <div>
          <p class="form-label mb-1">완성 사진</p>
          <p class="small text-body-secondary mb-2">
            레시피 탭의 대표 사진으로도 쓰여요. 완성된 요리가 잘 보이는 사진 1장을 골라 주세요.
          </p>
          <ImagePicker v-model="mainImage" :max="1" :show-main="false" @busy="setBusy" />
          <p v-if="getError('image_path')" class="small text-danger mb-0" role="alert">
            {{ getError('image_path') }}
          </p>
        </div>

        <!-- 3. 재료 (검색칸에서 Enter를 눌러도 글이 올라가지 않게 막음) -->
        <div>
          <p class="form-label">재료</p>
          <IngredientSearch
            class="mb-2"
            :added-ids="addedGroupIds"
            @select="addGroup"
            @keydown.enter.prevent
          />
          <ul v-if="ingredients.length > 0" class="list-unstyled d-grid gap-2 mb-2">
            <li v-for="(row, index) in ingredients" :key="row.key">
              <div class="d-flex align-items-center gap-2">
                <span v-if="row.group_id" class="ingredient-name fw-bold text-break">
                  {{ row.ingredient_name }}
                </span>
                <input
                  v-else
                  v-model="row.ingredient_name"
                  type="text"
                  class="form-control ingredient-name"
                  maxlength="50"
                  placeholder="재료 이름"
                  :aria-label="`재료 ${index + 1} 이름`"
                />
                <input
                  v-model="row.amount_text"
                  type="text"
                  class="form-control"
                  maxlength="50"
                  placeholder="분량 (예: 1모, 약간)"
                  :aria-label="`${row.ingredient_name || `재료 ${index + 1}`} 분량`"
                />
                <BaseButton
                  variant="outline"
                  size="sm"
                  class="flex-shrink-0"
                  :aria-label="`${row.ingredient_name || `재료 ${index + 1}`} 빼기`"
                  @click="ingredients.splice(index, 1)"
                >
                  빼기
                </BaseButton>
              </div>
              <p
                v-if="getError(`ingredients.${index}`)"
                class="small text-danger mb-0"
                role="alert"
              >
                {{ getError(`ingredients.${index}`) }}
              </p>
            </li>
          </ul>
          <BaseButton
            v-if="ingredients.length < MAX_INGREDIENTS"
            variant="soft"
            size="sm"
            @click="addCustom"
          >
            + 목록에 없는 재료 직접 입력
          </BaseButton>
          <p v-if="listError('ingredients')" class="small text-danger mb-0" role="alert">
            {{ listError('ingredients') }}
          </p>
        </div>

        <!-- 4. 조리 순서 -->
        <div>
          <p class="form-label">조리 순서</p>
          <ol class="list-unstyled d-grid gap-3 mb-2">
            <li v-for="(step, index) in steps" :key="step.key" class="border rounded-3 p-3">
              <div class="d-flex align-items-center justify-content-between mb-2">
                <label :for="`step-${step.key}`" class="fw-bold">{{ index + 1 }}단계</label>
                <BaseButton
                  v-if="steps.length > 1"
                  variant="outline"
                  size="sm"
                  :aria-label="`${index + 1}단계 빼기`"
                  @click="steps.splice(index, 1)"
                >
                  빼기
                </BaseButton>
              </div>
              <textarea
                :id="`step-${step.key}`"
                v-model="step.text"
                class="form-control mb-2"
                rows="2"
                maxlength="500"
              ></textarea>
              <ImagePicker
                v-model="step.images"
                :max="1"
                :show-main="false"
                purpose="recipe_step"
                add-label="+ 단계 사진 (선택)"
                @busy="setBusy"
              />
              <p v-if="getError(`steps.${index}`)" class="small text-danger mb-0" role="alert">
                {{ getError(`steps.${index}`) }}
              </p>
            </li>
          </ol>
          <BaseButton
            v-if="steps.length < MAX_STEPS"
            variant="soft"
            size="sm"
            @click="steps.push(makeStep())"
          >
            + 단계 추가
          </BaseButton>
        </div>

        <!-- 5. 자유 사진 -->
        <div>
          <p class="form-label mb-1">자유 사진 (선택)</p>
          <p class="small text-body-secondary mb-2">
            재료, 만드는 과정, 상차림처럼 보여 주고 싶은 사진을 자유롭게 올려 주세요. 글에서만
            보여요.
          </p>
          <ImagePicker v-model="freeImages" :max="4" :show-main="false" @busy="setBusy" />
          <p v-if="getError('image_paths')" class="small text-danger mb-0" role="alert">
            {{ getError('image_paths') }}
          </p>
        </div>

        <!-- 6. 하고 싶은 말 -->
        <div>
          <label for="recipe-content" class="form-label">하고 싶은 말 (선택)</label>
          <textarea
            id="recipe-content"
            v-model="content"
            class="form-control"
            rows="4"
            maxlength="2000"
            placeholder="레시피에 얽힌 이야기나 맛있게 먹는 방법을 들려주세요"
          ></textarea>
          <p v-if="getError('content')" class="small text-danger mb-0" role="alert">
            {{ getError('content') }}
          </p>
        </div>

        <!-- 7. 뱃지 태그 -->
        <BadgeTagPicker v-model="badgeCodes" :error="getError('badge_codes')" />

        <p v-if="errorMessage" class="alert alert-danger mb-0" role="alert">{{ errorMessage }}</p>

        <div class="d-flex align-items-center justify-content-end gap-2">
          <!-- 올리기 버튼이 잠긴 이유 -->
          <span v-if="missingText" class="small text-body-secondary me-auto" role="status">
            {{ missingText }}
          </span>
          <BaseButton variant="outline" :to="cancelLink" :disabled="saving">취소</BaseButton>
          <BaseButton type="submit" :disabled="!canSubmit">{{ submitLabel }}</BaseButton>
        </div>
      </div>
    </form>
  </section>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { createRecipePost, fetchPost, updatePost } from '@/api/community'
import BaseButton from '@/components/common/BaseButton.vue'
import BadgeTagPicker from '@/components/community/BadgeTagPicker.vue'
import ImagePicker from '@/components/community/ImagePicker.vue'
import PostTypeTabs from '@/components/community/PostTypeTabs.vue'
import IngredientSearch from '@/components/fridge/IngredientSearch.vue'
import { useToastStore } from '@/stores/toast'
import { earnedBadgeText } from '@/utils/badge'

const route = useRoute()
const router = useRouter()
const toast = useToastStore()

// 서버와 같은 기준 (서버도 한 번 더 확인)
const DISH_TYPES = ['밥', '국&찌개', '반찬', '일품', '후식', '기타']
const MAX_INGREDIENTS = 50
const MAX_STEPS = 20

// 줄을 빼도 다른 줄의 입력칸이 섞이지 않게 붙이는 번호
let nextKey = 1

const recipeName = ref('')
const servings = ref(2)
const dishType = ref(null)
const mainImage = ref([]) // 완성 사진 [{ image_path, url }] (0~1장)
const ingredients = ref([]) // [{ key, ingredient_name, amount_text, group_id }]
const steps = ref([makeStep()]) // [{ key, text, images }]
const freeImages = ref([])
const content = ref('')
const badgeCodes = ref([]) // 태그로 붙일 뱃지

const loading = ref(false)
const loadError = ref('')
const uploadingCount = ref(0) // 사진을 올리는 중인 칸 수
const saving = ref(false)
const errorMessage = ref('')
const fieldErrors = ref({}) // 서버가 보낸 입력값 오류 { 'ingredients.0.amount_text': ['...'] }

const isEdit = computed(() => route.name === 'recipe-post-edit')

const addedGroupIds = computed(() => {
  const ids = []
  for (const row of ingredients.value) {
    if (row.group_id) ids.push(row.group_id)
  }
  return ids
})

// 아직 채우지 않은 필수 항목 (다 채웠으면 빈 글자)
const missingText = computed(() => {
  const missing = []
  if (recipeName.value.trim() === '') missing.push('메뉴명')
  if (mainImage.value.length === 0) missing.push('완성 사진')
  if (ingredients.value.length === 0 || ingredients.value.some(isIngredientEmpty)) {
    missing.push('재료와 분량')
  }
  if (steps.value.some((step) => step.text.trim() === '')) missing.push('조리 순서')
  if (missing.length === 0) return ''
  return `더 채워 주세요: ${missing.join(', ')}`
})

const canSubmit = computed(
  () => missingText.value === '' && uploadingCount.value === 0 && !saving.value,
)

const submitLabel = computed(() => {
  if (saving.value) return '저장하는 중...'
  return isEdit.value ? '수정하기' : '올리기'
})

const cancelLink = computed(() => {
  if (isEdit.value) return { name: 'post-detail', params: { id: route.params.id } }
  return { name: 'community' }
})

if (isEdit.value) loadPost()

// 수정: 기존 글과 레시피 값을 양식에 채움
async function loadPost() {
  loading.value = true
  try {
    const post = await fetchPost(route.params.id)
    const form = post.feed.recipe_form
    if (!form) {
      loadError.value = '내가 공유한 레시피만 수정할 수 있어요.'
      return
    }
    recipeName.value = form.recipe_name
    servings.value = form.servings
    dishType.value = form.dish_type
    mainImage.value = post.images.slice(0, 1)
    freeImages.value = post.images.slice(1)
    content.value = post.content
    badgeCodes.value = post.feed.badge_tags.map((tag) => tag.code)
    for (const row of form.ingredients) {
      ingredients.value.push({ key: nextKey++, ...row })
    }
    steps.value = []
    for (const step of form.steps) {
      steps.value.push({
        key: nextKey++,
        text: step.text,
        images: step.image ? [step.image] : [],
      })
    }
  } catch (error) {
    loadError.value = error.message
  } finally {
    loading.value = false
  }
}

function makeStep() {
  return { key: nextKey++, text: '', images: [] }
}

// 자동완성에서 고른 재료
function addGroup(group) {
  if (ingredients.value.length >= MAX_INGREDIENTS) return
  ingredients.value.push({
    key: nextKey++,
    ingredient_name: group.group_name,
    amount_text: '',
    group_id: group.group_id,
  })
}

// 목록에 없는 재료 (이름을 직접 입력)
function addCustom() {
  ingredients.value.push({ key: nextKey++, ingredient_name: '', amount_text: '', group_id: null })
}

function isIngredientEmpty(row) {
  return row.ingredient_name.trim() === '' || row.amount_text.trim() === ''
}

function setBusy(busy) {
  uploadingCount.value += busy ? 1 : -1
}

// 항목의 오류 한 줄 (안쪽 항목의 오류 포함, 예: ingredients.0 → ingredients.0.amount_text)
function getError(field) {
  for (const [name, messages] of Object.entries(fieldErrors.value)) {
    if (name === field || name.startsWith(`${field}.`)) return messages[0]
  }
  return ''
}

// 목록 전체에 붙은 오류 한 줄 (예: 재료 개수)
function listError(field) {
  const messages = fieldErrors.value[field] ?? fieldErrors.value[`${field}.non_field_errors`]
  return messages ? messages[0] : ''
}

function buildBody() {
  const imagePaths = []
  for (const image of freeImages.value) {
    imagePaths.push(image.image_path)
  }
  const ingredientRows = []
  for (const row of ingredients.value) {
    ingredientRows.push({
      ingredient_name: row.ingredient_name,
      amount_text: row.amount_text,
      group_id: row.group_id,
    })
  }
  const stepRows = []
  for (const step of steps.value) {
    stepRows.push({ text: step.text, image_path: step.images[0]?.image_path ?? null })
  }
  return {
    recipe_name: recipeName.value,
    servings: servings.value,
    dish_type: dishType.value,
    image_path: mainImage.value[0].image_path,
    image_paths: imagePaths,
    content: content.value,
    badge_codes: badgeCodes.value,
    ingredients: ingredientRows,
    steps: stepRows,
  }
}

async function submit() {
  if (!canSubmit.value) return

  saving.value = true
  errorMessage.value = ''
  fieldErrors.value = {}
  try {
    let post
    if (isEdit.value) {
      post = await updatePost(route.params.id, buildBody())
      toast.show('레시피를 수정했어요', { type: 'success' })
    } else {
      post = await createRecipePost(buildBody())
      const message = '레시피를 올렸어요. 레시피 탭에서도 볼 수 있어요.'
      toast.show(message + earnedBadgeText(post.badges_earned), { type: 'success' })
    }
    // 뒤로 가기로 작성 화면에 돌아와 두 번 올리지 않게 주소를 바꿔치기
    router.replace({ name: 'post-detail', params: { id: post.post_id } })
  } catch (error) {
    if (error.fields) fieldErrors.value = error.fields
    errorMessage.value = error.fields ? '표시된 항목을 확인해 주세요.' : error.message
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.post-form {
  max-width: 640px;
}

/* 재료 이름 칸: 분량 칸과 줄을 맞춤 */
.ingredient-name {
  flex: 0 0 180px;
}
</style>
