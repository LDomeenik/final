<!--
  요리 완료 확인 화면입니다. (REC-05, 로그인 필요)
  다 쓴 재료를 체크하면 그룹마다 한 건(얼리지 않은 것 중 가장 오래된 건부터)이 내 재료에서 빠지고, 
  결과(점수·이번 주 요리한 날)를 보여 줍니다.
  - 왼쪽 냉장고 그림에서 고른 재료를 뺀 뒤 무엇이 남는지 바로 보여 줌
  - 양념은 요리 한 번에 다 쓰지 않으므로 고를 수 없고 이름만 보여 줌
  - "재료 추가": 레시피에 없지만 같이 쓴 내 재료를 목록에 더함 (화면에서만, 서버는 내 재료 그룹이면 받음)
  - 같은 화면에서 저장을 두 번 눌러도 request_key가 같아 한 번만 저장됨
  - 결과의 "장보기에 담기": 뺀 재료를 골라 장보기 메모(REC-08)에 담음 (자동으로 담지 않음)
  - "요리 완료 취소"(INV-07): 바뀌는 것을 확인받은 뒤 되돌리고 레시피 상세로 돌아감
  - "피드에 자랑하기": 자랑 글 작성 화면(COM-02)으로 완료 기록 번호를 넘김
-->
<template>
  <section :class="['complete-page mx-auto', { 'is-picking': isPicking }]">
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
        <h1 class="mb-2">요리를 완료했어요</h1>
        <p class="fw-bold mb-1">{{ result.message }}</p>
        <!-- 점수가 있으면 크게, 없으면 작은 회색 글자 -->
        <p v-if="result.score.delta" class="display-6 fw-bolder text-primary mb-0">
          {{ scoreText }}
        </p>
        <p v-else class="text-body-secondary mb-0">{{ scoreText }}</p>
        <p v-if="result.score.capped" class="small text-body-secondary mt-1 mb-0">
          오늘 받을 수 있는 점수를 다 받았어요
        </p>
        <!-- 등록 당일에 쓴 재료는 점수가 없어서, 요리 완료 점수만 나온 이유를 알려 줌 -->
        <p v-if="result.consumed.length" class="small text-body-secondary mt-1 mb-0">
          다 쓴 재료의 점수는 등록한 다음 날부터 받을 수 있어요
        </p>
      </div>

      <!-- 이 요리로 받은 뱃지 -->
      <div
        v-for="badge in result.badges_earned"
        :key="badge.code"
        class="card bg-body-tertiary rounded-4 mb-3"
      >
        <div class="card-body d-flex align-items-center gap-3 p-3">
          <BadgeIcon :icon="badge.icon" />
          <div class="flex-grow-1">
            <p class="small text-body-secondary mb-0">뱃지를 받았어요</p>
            <p class="fw-bold mb-0">{{ badge.name }}</p>
          </div>
          <span v-if="badge.bonus_points > 0" class="fw-bold text-primary text-nowrap">
            +{{ badge.bonus_points }}점
          </span>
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
        <h2 class="mb-2">내 재료에서 뺐어요</h2>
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
        <BaseButton size="lg" :to="{ name: 'fridge' }">내 재료 보기</BaseButton>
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
    <div v-else class="columns">
      <!-- 왼쪽: 고른 재료를 뺀 뒤의 냉장고 -->
      <aside aria-labelledby="after-title">
        <h2 id="after-title" class="mb-1">요리하고 난 냉장고</h2>
        <p class="text-body-secondary mb-3">양념을 빼고 재료 {{ remainingCount }}개가 남아요</p>
        <MiniFridge :freezer="fridgeItems.freezer" :cold="fridgeItems.cold" />
      </aside>

      <!-- 오른쪽: 다 쓴 재료 고르기 -->
      <div class="pick">
        <p class="text-body-secondary mb-1">{{ preview.recipe_name }}</p>
        <h1 class="mb-1">다 쓴 재료의 통을 비워 주세요</h1>
        <p class="text-body-secondary mb-0">누른 재료는 가장 먼저 넣은 1건이 냉장고에서 빠져요.</p>

        <p v-if="potRows.length === 0" class="mt-4 mb-0">
          이 레시피 재료 중 내 재료에 있는 것이 없어요.
        </p>
        <div class="pots">
          <!-- 반찬통 하나 = 재료 하나 (체크하면 뚜껑이 열림) -->
          <label
            v-for="row in potRows"
            :key="row.group_id"
            class="pot"
            :style="{ '--lid': potLid(row) }"
          >
            <input
              v-model="checkedIds"
              type="checkbox"
              class="visually-hidden"
              :value="row.group_id"
              :disabled="isSaving"
            />
            <span class="pot-lid"></span>
            <span class="pot-body">
              <IngredientIcon :name="row.group_name" class="pot-picture" />
              <span class="pot-name">{{ row.group_name }}</span>
              <span v-if="row.amount_text" class="pot-note">{{ row.amount_text }}</span>
              <span v-if="checkedIds.includes(row.group_id)" class="pot-done">다 썼어요</span>
              <template v-else>
                <span class="pot-note">{{ rowNote(row) }}</span>
                <span v-if="row.lot_cnt >= 2" class="pot-note">
                  {{ row.lot_cnt - 1 }}건 더 있어요
                </span>
              </template>
            </span>
          </label>

          <!-- 재료 추가: 레시피에 없는 내 재료 (양념 제외) -->
          <button
            v-if="extraChips.length > 0"
            type="button"
            class="pot pot-add"
            :aria-expanded="isAddOpen"
            :disabled="isSaving"
            @click="isAddOpen = !isAddOpen"
          >
            <span class="pot-body">같이 쓴<br />재료 추가</span>
          </button>
        </div>

        <div v-if="isAddOpen" class="mt-4">
          <p class="small fw-bold mb-2">같이 쓴 내 재료를 눌러 주세요</p>
          <div class="d-flex flex-wrap gap-2">
            <BaseButton
              v-for="chip in extraChips"
              :key="chip.groupId"
              variant="outline"
              size="sm"
              @click="addExtra(chip)"
            >
              {{ chip.name }}
            </BaseButton>
          </div>
        </div>

        <p v-if="seasoningNames" class="seasoning">
          <strong>{{ seasoningNames }}</strong>
          <span>양념은 계속 남아 있어요</span>
        </p>

        <div class="action-panel mt-md-4">
          <p class="mb-0" aria-live="polite">
            <template v-if="checkedNames">
              냉장고에서 빠져요: <strong>{{ checkedNames }}</strong>
            </template>
            <template v-else>아직 고른 재료가 없어요</template>
          </p>
          <BaseButton size="lg" :disabled="isSaving" @click="save">{{ saveLabel }}</BaseButton>
          <BaseButton
            class="cancel-button"
            variant="outline"
            size="lg"
            :to="detailLink"
            :disabled="isSaving"
          >
            취소
          </BaseButton>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { fetchInventory } from '@/api/inventory'
import { completeRecipe, fetchCompletionPreview } from '@/api/recipes'
import BadgeIcon from '@/components/badge/BadgeIcon.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import IngredientIcon from '@/components/common/IngredientIcon.vue'
import MiniFridge from '@/components/fridge/MiniFridge.vue'
import CompletionCancelModal from '@/components/recipe/CompletionCancelModal.vue'
import AddToShoppingButton from '@/components/shopping/AddToShoppingButton.vue'
import { useToastStore } from '@/stores/toast'
import { buildChips, daysSince, isAllFrozen, lidColor } from '@/utils/chips'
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

// 고를 수 있는 재료(반찬통)와, 이름만 보여 줄 양념
const potRows = computed(() => rows.value.filter((row) => !row.is_seasoning))
const seasoningNames = computed(() => {
  const names = []
  for (const row of rows.value) {
    if (row.is_seasoning) names.push(row.group_name)
  }
  return names.join(', ')
})

const checkedNames = computed(() => {
  const names = []
  for (const row of potRows.value) {
    if (checkedIds.value.includes(row.group_id)) names.push(row.group_name)
  }
  return names.join(', ')
})

// 완료 확인 화면을 보고 있는지 (두 칸으로 넓게 씀)
const isPicking = computed(() => !isLoading.value && !errorMessage.value && !result.value)

// 왼쪽 냉장고: 고른 재료는 한 건 뺀 모습으로 (양념은 뺌)
const fridgeItems = computed(() => {
  const freezer = []
  const cold = []
  for (const chip of myChips.value) {
    if (chip.isSeasoning) continue
    const isFrozen = isAllFrozen(chip)
    const item = {
      key: chip.groupId,
      name: chip.name,
      note: `${chip.days}일째`,
    }
    if (checkedIds.value.includes(chip.groupId)) {
      const left = chip.count - 1
      item.state = left > 0 ? 'less' : 'out'
      item.note = left > 0 ? `${left}건 남아요` : '다 썼어요'
    }
    if (isFrozen) freezer.push(item)
    else cold.push(item)
  }
  return { freezer, cold }
})

const remainingCount = computed(() => {
  let count = 0
  for (const item of [...fridgeItems.value.freezer, ...fridgeItems.value.cold]) {
    if (item.state !== 'out') count += 1
  }
  return count
})

// "재료 추가" 후보: 목록에 없는 내 재료 (양념은 체크할 수 없으므로 뺌)
const extraChips = computed(() => {
  const shown = new Set(rows.value.map((row) => row.group_id))
  return myChips.value.filter((chip) => !chip.isSeasoning && !shown.has(chip.groupId))
})

// 아무것도 체크하지 않으면 "재료 처리 없이 완료"임을 버튼 글자로 확인받음
const saveLabel = computed(() => {
  if (isSaving.value) return '저장하는 중…'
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

// 통 안의 안내: 다 씀 처리될 건의 날짜 기준
function rowNote(row) {
  return `넣은 지 ${daysSince(row.oldest_purchase_date, todayString())}일째`
}

// 통 뚜껑 색 (내 재료 칩의 분류를 따름)
function potLid(row) {
  const chip = myChips.value.find((item) => item.groupId === row.group_id)
  return chip ? lidColor(chip.category, isAllFrozen(chip)) : lidColor('', false)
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
    // 아래쪽 버튼을 눌러도 결과는 맨 위(점수)부터 보이게 함
    window.scrollTo({ top: 0, behavior: 'instant' })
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

.complete-page.is-picking {
  max-width: 1120px;
}

/* 왼쪽 냉장고, 오른쪽 재료 고르기 */
.columns {
  display: grid;
  grid-template-columns: minmax(280px, 400px) minmax(0, 1fr);
  align-items: start;
  gap: 56px;
}

/* 반찬통: 세 개씩 유리 선반 위에 */
.pots {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 60px 0; /* 뚜껑이 열릴 자리 */
  margin-top: 56px;
}

.pot {
  position: relative;
  display: flex;
  flex-direction: column;
  padding: 0 11px;
  border: 0;
  background: none;
  text-align: left;
  cursor: pointer;
}

/* 통 아래 선반 */
.pot::after {
  position: absolute;
  right: 0;
  bottom: -8px;
  left: 0;
  height: 8px;
  background: var(--color-glass);
  content: '';
}

.pot-lid {
  display: block;
  height: 15px;
  margin: 0 -4px;
  border-radius: 7px 7px 3px 3px;
  background: var(--lid);
  transform-origin: 4% 100%;
  transition: transform 0.22s cubic-bezier(0.2, 0.8, 0.3, 1);
}

.pot-body {
  display: block;
  flex: 1;
  min-height: 126px;
  padding: 16px;
  border: 1.5px solid var(--color-border-strong);
  border-width: 0 1.5px;
  background: var(--color-surface);
  transition: background-color 0.2s;
}

.pot-name,
.pot-note,
.pot-done {
  display: block;
}

.pot-picture {
  display: block;
  margin: -8px 0 4px -8px;
  transition: opacity 0.2s;
}

.pot input:checked ~ .pot-body .pot-picture {
  opacity: 0.32;
  filter: grayscale(1);
}

.pot-name {
  font-size: 18px;
  font-weight: 700;
}

.pot-note {
  color: var(--color-text-muted);
  font-size: 14px;
  font-variant-numeric: tabular-nums;
}

.pot-done {
  margin-top: 6px;
  color: var(--color-primary);
  font-size: 14px;
  font-weight: 700;
}

@media (hover: hover) {
  .pot:hover .pot-body {
    background: var(--color-surface-muted);
  }
}

/* 고른 재료: 뚜껑이 열리고 통이 살구색으로 */
.pot input:checked ~ .pot-lid {
  transform: translateY(-9px) rotate(-9deg);
}

.pot input:checked ~ .pot-body {
  background: var(--color-primary-soft);
}

.pot:has(input:focus-visible) .pot-body {
  outline: 3px solid var(--color-focus);
  outline-offset: 2px;
}

/* 재료 추가: 점선 통 */
.pot-add {
  justify-content: flex-end;
}

.pot-add .pot-body {
  display: grid;
  flex: none;
  place-items: center;
  border: 1.5px dashed var(--color-border-strong);
  border-bottom: 0;
  border-radius: 14px 14px 0 0;
  background: none;
  color: var(--color-text-sub);
  font-weight: 600;
  text-align: center;
}

/* 양념 */
.seasoning {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
  margin: 30px 0 0;
  color: var(--color-text-muted);
  font-size: 14px;
}

.seasoning strong {
  padding: 5px 11px;
  border-radius: var(--radius-sm);
  background: var(--color-butter);
  color: var(--color-text);
  font-weight: 600;
}

/* 휴대폰 너비: 재료 고르기 먼저, 냉장고는 아래로 */
@media (max-width: 767.98px) {
  .complete-page.is-picking {
    padding-bottom: 116px;
  }

  .columns {
    grid-template-columns: minmax(0, 1fr);
    gap: 36px;
  }

  .pick {
    order: -1;
  }

  .pots {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 48px 0;
    margin-top: 44px;
  }

  .pot-body {
    min-height: 112px;
    padding: 13px 14px;
  }

  .pot-name {
    font-size: 17px;
  }

  .cancel-button {
    order: -1;
    padding: 0 18px;
  }

  .action-panel p {
    order: -2;
    overflow: hidden;
    font-size: 14px;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
}
</style>
