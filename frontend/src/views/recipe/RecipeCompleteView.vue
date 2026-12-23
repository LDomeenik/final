<!--
  요리 완료 확인 화면입니다. (REC-05, 로그인 필요)
  다 쓴 재료를 체크하면 그룹마다 한 건(얼리지 않은 것 중 가장 오래된 건부터)이 내 재료에서 빠지고, 
  결과(점수·이번 주 요리한 날)를 보여 줍니다.
  - 양념은 요리 한 번에 다 쓰지 않으므로 체크할 수 없음
  - "재료 추가": 레시피에 없지만 같이 쓴 내 재료를 목록에 더함 (화면에서만, 서버는 내 재료 그룹이면 받음)
  - 같은 화면에서 저장을 두 번 눌러도 request_key가 같아 한 번만 저장됨
  - 결과의 "장보기에 담기": 뺀 재료를 골라 장보기 메모(REC-08)에 담음 (자동으로 담지 않음)
  - "요리 완료 취소"(INV-07): 바뀌는 것을 확인받은 뒤 되돌리고 레시피 상세로 돌아감
  - "피드에 자랑하기": 자랑 글 작성 화면(COM-02)으로 완료 기록 번호를 넘김
-->
<template>
  <section class="complete-page mx-auto">
    <!-- 불러오는 중 / 실패 -->
    <p v-if="isLoading" class="text-body-secondary text-center py-5" role="status">
      재료를 불러오는 중이에요.
    </p>
    <div v-else-if="errorMessage" class="text-center py-5">
      <p class="alert alert-danger" role="alert">{{ errorMessage }}</p>
      <BaseButton variant="outline" @click="load">다시 시도</BaseButton>
    </div>

    <!-- 결과 -->
    <template v-else-if="result">
      <div class="text-center mb-4">
        <p class="small text-body-secondary mb-1">{{ preview.recipe_name }}</p>
        <h1 class="h3 fw-bolder mb-2">요리 완료!</h1>
        <p class="fw-bold mb-1">{{ result.message }}</p>
        <!-- 점수가 있으면 크게, 없으면 작은 회색 글자 -->
        <p v-if="result.score.delta" class="display-6 fw-bolder text-primary mb-0">
          {{ scoreText }}
        </p>
        <p v-else class="text-body-secondary mb-0">{{ scoreText }}</p>
        <p v-if="result.score.capped" class="small text-body-secondary mt-1 mb-0">
          오늘 받을 수 있는 점수를 다 받았어요
        </p>
      </div>

      <!-- 이 요리로 받은 뱃지 -->
      <div
        v-for="badge in result.badges_earned"
        :key="badge.code"
        class="card border-primary rounded-4 mb-3"
      >
        <div class="card-body d-flex align-items-center gap-3 p-3">
          <BadgeIcon :icon="badge.icon" />
          <div class="flex-grow-1">
            <p class="small text-body-secondary mb-0">뱃지를 받았어요</p>
            <p class="fw-bold mb-0">{{ badge.name }}</p>
          </div>
          <span class="fw-bold text-primary text-nowrap">+{{ badge.bonus_points }}점</span>
        </div>
      </div>

      <!-- 이번 주 요리한 날 -->
      <div class="card border-0 bg-body-tertiary rounded-4 p-3 mb-4">
        <div class="d-flex justify-content-between mb-2">
          <span class="fw-bold">이번 주 요리한 날</span>
          <span class="fw-bold"
            >{{ result.challenge.cooked_days }}/{{ result.challenge.target_days }}일</span
          >
        </div>
        <div
          class="progress"
          role="progressbar"
          :aria-valuenow="result.challenge.cooked_days"
          aria-valuemin="0"
          :aria-valuemax="result.challenge.target_days"
          aria-label="이번 주 요리한 날"
        >
          <div class="progress-bar" :style="{ width: `${challengePercent}%` }"></div>
        </div>
      </div>

      <!-- 이번에 다 쓴 재료 -->
      <template v-if="result.consumed.length">
        <h2 class="h6 fw-bold mb-2">내 재료에서 뺐어요</h2>
        <ul class="list-group mb-2">
          <li
            v-for="row in result.consumed"
            :key="row.event_id"
            class="list-group-item d-flex align-items-center gap-3"
          >
            <span class="fw-bold">{{ row.ingredient_name }}</span>
            <span class="small text-body-secondary ms-auto">
              {{ row.remaining_lot_cnt ? `${row.remaining_lot_cnt}건 남음` : '다 썼어요' }}
            </span>
            <AddToShoppingButton :group-id="row.group_id" :name="row.ingredient_name" />
          </li>
        </ul>
        <p class="small text-end mb-4">
          <RouterLink :to="{ name: 'shopping' }">장보기 보기</RouterLink>
        </p>
      </template>

      <div class="d-grid gap-2">
        <BaseButton :to="{ name: 'fridge' }">내 재료 보기</BaseButton>
        <BaseButton
          variant="soft"
          :to="{ name: 'post-new', query: { completion_id: result.completion_id } }"
        >
          피드에 자랑하기
        </BaseButton>
        <BaseButton variant="outline" :to="detailLink">레시피로 돌아가기</BaseButton>
      </div>

      <!-- 잘못 눌렀을 때 -->
      <p class="small text-body-secondary text-center mt-4 mb-0">
        잘못 눌렀나요?
        <button
          type="button"
          class="btn btn-link btn-sm align-baseline p-0"
          @click="isCancelOpen = true"
        >
          요리 완료 취소
        </button>
        <br />
        {{ formatDateTime(result.revertible_until) }}까지 마이페이지에서도 취소할 수 있어요.
      </p>
      <CompletionCancelModal
        v-if="isCancelOpen"
        :completion-id="result.completion_id"
        @close="isCancelOpen = false"
        @cancelled="router.replace(detailLink)"
      />
    </template>

    <!-- 완료 확인 -->
    <template v-else>
      <p class="small text-body-secondary mb-1">{{ preview.recipe_name }}</p>
      <h1 class="h4 fw-bolder mb-1">다 쓴 재료를 골라 주세요</h1>
      <p class="text-body-secondary mb-4">체크한 재료는 가장 먼저 넣은 1건이 내 재료에서 빠져요.</p>

      <p v-if="rows.length === 0" class="text-body-secondary bg-body-tertiary rounded-4 p-3 mb-3">
        이 레시피 재료 중 내 재료에 있는 것이 없어요.
      </p>
      <ul v-else class="list-group mb-3">
        <li v-for="row in rows" :key="row.group_id" class="list-group-item">
          <div class="form-check d-flex align-items-center gap-2 mb-0">
            <input
              :id="`used-${row.group_id}`"
              v-model="checkedIds"
              :value="row.group_id"
              :disabled="row.is_seasoning || isSaving"
              class="form-check-input mt-0"
              type="checkbox"
            />
            <label :for="`used-${row.group_id}`" class="form-check-label d-flex flex-grow-1 gap-2">
              <span class="fw-bold">{{ row.group_name }}</span>
              <span v-if="row.amount_text" class="small text-body-secondary">{{
                row.amount_text
              }}</span>
              <span v-if="row.is_added" class="badge rounded-pill text-bg-light border">추가</span>
              <span class="small text-body-secondary ms-auto">{{ rowNote(row) }}</span>
            </label>
          </div>
        </li>
      </ul>

      <!-- 재료 추가: 레시피에 없는 내 재료 (양념 제외) -->
      <div class="mb-4">
        <BaseButton
          v-if="!isAddOpen"
          variant="outline"
          size="sm"
          :disabled="extraChips.length === 0 || isSaving"
          @click="isAddOpen = true"
        >
          + 재료 추가
        </BaseButton>
        <template v-else>
          <p class="small fw-bold mb-2">같이 쓴 내 재료를 눌러 주세요</p>
          <div class="d-flex flex-wrap gap-2">
            <button
              v-for="chip in extraChips"
              :key="chip.groupId"
              type="button"
              class="btn btn-sm btn-white rounded-pill"
              @click="addExtra(chip)"
            >
              {{ chip.name }}
            </button>
            <span v-if="extraChips.length === 0" class="small text-body-secondary">
              더할 수 있는 재료가 없어요
            </span>
          </div>
        </template>
      </div>

      <div class="d-grid gap-2">
        <BaseButton :disabled="isSaving" @click="save">{{ saveLabel }}</BaseButton>
        <BaseButton variant="outline" :to="detailLink" :disabled="isSaving">취소</BaseButton>
      </div>
    </template>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { fetchInventory } from '@/api/inventory'
import { completeRecipe, fetchCompletionPreview } from '@/api/recipes'
import BadgeIcon from '@/components/badge/BadgeIcon.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import CompletionCancelModal from '@/components/recipe/CompletionCancelModal.vue'
import AddToShoppingButton from '@/components/shopping/AddToShoppingButton.vue'
import { useToastStore } from '@/stores/toast'
import { buildChips, daysSince } from '@/utils/chips'
import { formatDateTime, todayString } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const toast = useToastStore()
const recipeId = Number(route.params.id)

// 상세로 돌아가는 링크 (추천에서 들어왔으면 추천 이유가 다시 보이게 노출 번호도 넘김)
const detailLink = {
  name: 'recipe-detail',
  params: { id: recipeId },
  query: { impression_id: route.query.impression_id },
}

// 중복 제출 방지 키: 화면을 열 때 한 번 만들고, 저장을 다시 눌러도 같은 키를 보냄
const requestKey = makeRequestKey()

// 서버 응답
const preview = ref(null) // { recipe_name, impression_id, ingredients }
const myChips = ref([]) // 내 재료 칩 ("재료 추가" 후보)
const result = ref(null) // 완료 결과

// 화면 상태
const isLoading = ref(true)
const errorMessage = ref('')
const isSaving = ref(false)
const isAddOpen = ref(false)
const isCancelOpen = ref(false) // 요리 완료 취소 확인 창
const addedRows = ref([]) // "재료 추가"로 더한 줄
const checkedIds = ref([]) // 체크한 group_id

// 목록: 레시피 재료 줄 + 추가한 줄
const rows = computed(() => [...preview.value.ingredients, ...addedRows.value])

// "재료 추가" 후보: 목록에 없는 내 재료 (양념은 체크할 수 없으므로 뺌)
const extraChips = computed(() => {
  const shown = new Set(rows.value.map((row) => row.group_id))
  return myChips.value.filter((chip) => !chip.isSeasoning && !shown.has(chip.groupId))
})

// 아무것도 체크하지 않으면 "재료 처리 없이 완료"임을 버튼 글자로 확인받음
const saveLabel = computed(() => {
  if (isSaving.value) return '저장하는 중...'
  if (checkedIds.value.length === 0) return '재료 처리 없이 완료'
  return `재료 ${checkedIds.value.length}개 다 썼어요`
})

const scoreText = computed(() => {
  const { delta } = result.value.score
  if (delta > 0) return `+${delta}점`
  if (delta < 0) return `${delta}점`
  if (result.value.is_settling) return result.value.score.reason
  return '이번엔 점수 변화가 없어요'
})

const challengePercent = computed(() => {
  const { cooked_days: days, target_days: target } = result.value.challenge
  return Math.min(100, Math.round((days / target) * 100))
})

onMounted(load)

// 완료 확인 데이터 + 내 재료 (둘 다 있어야 화면을 그림)
async function load() {
  isLoading.value = true
  errorMessage.value = ''
  try {
    const [previewData, inventoryData] = await Promise.all([
      fetchCompletionPreview(recipeId, route.query.impression_id),
      fetchInventory(),
    ])
    preview.value = previewData
    myChips.value = buildChips(inventoryData.results, todayString())
    // 다시 불러오면 이미 없어진 재료의 체크·추가 줄은 지움
    const stockIds = new Set(myChips.value.map((chip) => chip.groupId))
    addedRows.value = addedRows.value.filter((row) => stockIds.has(row.group_id))
    checkedIds.value = checkedIds.value.filter((id) => stockIds.has(id))
  } catch (error) {
    errorMessage.value =
      error.status === 404 ? '레시피를 찾을 수 없어요' : error.message || '불러오지 못했어요.'
  } finally {
    isLoading.value = false
  }
}

// 줄 오른쪽 안내: "넣은 지 N일째" (다 씀 처리될 건 기준), 여러 건이면 "· N건 더 있음"
function rowNote(row) {
  if (row.is_seasoning) return '양념 · 계속 있음'
  const days = `넣은 지 ${daysSince(row.oldest_purchase_date, todayString())}일째`
  if (row.lot_cnt >= 2) return `${days} · ${row.lot_cnt - 1}건 더 있음`
  return days
}

// "재료 추가": 칩을 목록 줄 모양으로 바꿔 더하고 바로 체크
function addExtra(chip) {
  addedRows.value.push({
    group_id: chip.groupId,
    group_name: chip.name,
    amount_text: '',
    lot_cnt: chip.count,
    is_seasoning: false,
    is_added: true,
    oldest_purchase_date: chip.nextUseDate,
  })
  checkedIds.value.push(chip.groupId)
  isAddOpen.value = false
}

async function save() {
  if (isSaving.value) return
  isSaving.value = true
  try {
    result.value = await completeRecipe({
      request_key: requestKey,
      recipe_id: recipeId,
      impression_id: preview.value.impression_id,
      used_up_group_ids: checkedIds.value,
      confirm_without_inventory: checkedIds.value.length === 0,
    })
  } catch (error) {
    toast.show(error.message || '저장하지 못했어요.', { type: 'warning' })
    // 다른 탭에서 재고가 바뀐 경우: 목록을 새로 불러와 다시 고르게 함 (저장은 되돌려졌으므로 같은 키를 써도 됨)
    if (error.status === 409 || error.status === 404) await load()
  } finally {
    isSaving.value = false
  }
}

// UUID (crypto.randomUUID는 https·localhost에서만 있어서, 없으면 직접 만듦)
function makeRequestKey() {
  if (globalThis.crypto?.randomUUID) return crypto.randomUUID()
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (char) => {
    const random = (Math.random() * 16) | 0
    return (char === 'x' ? random : (random & 0x3) | 0x8).toString(16)
  })
}
</script>

<style scoped>
.complete-page {
  max-width: 560px;
}
</style>
