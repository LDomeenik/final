<!--
  장보기 화면입니다. (REC-08, 내 재료의 두 번째 탭, 로그인 필요)
  살 것을 적어 두고 쇼핑몰에서 이름으로 검색합니다. 산 것은 체크하면 아래 "샀어요"로 내려갑니다.
-->
<template>
  <section class="pb-5">
    <FridgeTabs />

    <h1 class="h3 fw-bolder mb-1">다음에 살 재료를 적어 두세요</h1>
    <p class="text-body-secondary mb-4">
      재료를 검색해서 고르거나, 목록에 없는 물건은 직접 적어 주세요.
    </p>

    <form class="add-form d-flex gap-2 mb-4" @submit.prevent="addByName">
      <IngredientSearch
        v-model:keyword="keyword"
        class="flex-grow-1"
        placeholder="재료 이름을 입력하세요 (예: 대파, 키친타월)"
        empty-text="재료 목록에는 없어요. '추가'를 누르면 적은 그대로 담아요."
        :added-ids="[...shopping.todoGroupIds]"
        @select="addGroup($event.group_id)"
      />
      <BaseButton type="submit" :disabled="isSaving || !keyword.trim()">추가</BaseButton>
    </form>

    <!-- 불러오는 중 / 실패 -->
    <p v-if="isLoading" class="text-body-secondary text-center py-5" role="status">
      장보기 메모를 불러오는 중이에요.
    </p>
    <div v-else-if="!shopping.data" class="card">
      <div class="card-body text-center py-5">
        <p class="mb-3" role="alert">{{ errorMessage }}</p>
        <BaseButton variant="outline" @click="load">다시 시도</BaseButton>
      </div>
    </div>

    <div v-else class="lists">
      <!-- 살 것 -->
      <div class="card mb-4">
        <div class="card-body">
          <h2 class="h5 mb-1">
            살 것
            <span class="small fw-normal text-body-secondary"
              >{{ shopping.data.todo.length }}개</span
            >
          </h2>
          <p v-if="shopping.data.todo.length === 0" class="text-body-secondary mb-0">
            아직 적어 둔 것이 없어요.
          </p>
          <template v-else>
            <p class="small text-body-secondary mb-3">
              버튼을 누르면 쇼핑몰에서 이 이름으로 검색한 결과가 새 창으로 열려요. 특정 상품을
              추천하는 링크는 아니에요.
            </p>
            <ul class="list-group">
              <ShoppingMemoRow
                v-for="memo in shopping.data.todo"
                :key="memo.memo_id"
                :memo="memo"
                :disabled="isSaving"
                @toggle="setDone(memo, true)"
                @remove="remove(memo)"
              />
            </ul>
          </template>
        </div>
      </div>

      <div>
        <!-- 최근에 다 쓴 재료 (없으면 숨김) -->
        <div v-if="shopping.data.rebuy_groups.length > 0" class="card mb-4">
          <div class="card-body">
            <h2 class="h5 mb-1">최근에 다 쓴 재료</h2>
            <p class="small text-body-secondary mb-3">다시 살 재료를 누르면 살 것에 담아요.</p>
            <div class="d-flex flex-wrap gap-2">
              <button
                v-for="group in shopping.data.rebuy_groups"
                :key="group.group_id"
                type="button"
                class="btn btn-white btn-sm rounded-pill"
                :disabled="isSaving"
                :aria-label="`${group.group_name} 장보기에 담기`"
                @click="addGroup(group.group_id)"
              >
                {{ group.group_name }} <span aria-hidden="true">+</span>
              </button>
            </div>
          </div>
        </div>

        <!-- 샀어요 (없으면 숨김) -->
        <div v-if="shopping.data.done.length > 0" class="card">
          <div class="card-body">
            <h2 class="h5 mb-1">샀어요</h2>
            <p class="small text-body-secondary mb-3">
              최근에 산 20개까지 보여 줘요. 산 재료는 내 재료 탭에서 따로 넣어 주세요.
            </p>
            <ul class="list-group">
              <ShoppingMemoRow
                v-for="memo in shopping.data.done"
                :key="memo.memo_id"
                :memo="memo"
                :disabled="isSaving"
                @toggle="setDone(memo, false)"
                @remove="remove(memo)"
              />
            </ul>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { ref } from 'vue'

import BaseButton from '@/components/common/BaseButton.vue'
import FridgeTabs from '@/components/fridge/FridgeTabs.vue'
import IngredientSearch from '@/components/fridge/IngredientSearch.vue'
import ShoppingMemoRow from '@/components/shopping/ShoppingMemoRow.vue'
import { useShoppingStore } from '@/stores/shopping'
import { useToastStore } from '@/stores/toast'
import { earnedBadgeText } from '@/utils/badge'

const shopping = useShoppingStore()
const toast = useToastStore()

const keyword = ref('') // 검색창에 입력한 글자
const isLoading = ref(false)
const isSaving = ref(false) // 저장하는 중 (두 번 누르기 방지)
const errorMessage = ref('')

load()

// 보관한 목록이 있으면 먼저 보여 주고 뒤에서 새로 받음
async function load() {
  isLoading.value = !shopping.data
  errorMessage.value = ''
  try {
    await shopping.load()
  } catch (error) {
    errorMessage.value = error.message
  } finally {
    isLoading.value = false
  }
}

// 저장 공통 흐름: 중복 방지 → 요청 → 실패하면 이유 안내, 성공했는지 돌려줌
async function save(request) {
  if (isSaving.value) return false
  isSaving.value = true
  try {
    await request()
    return true
  } catch (error) {
    toast.show(error.message, { type: 'warning' })
    return false
  } finally {
    isSaving.value = false
  }
}

// 검색에서 고르거나 "최근에 다 쓴 재료"를 누름
function addGroup(groupId) {
  save(() => shopping.add({ group_id: groupId }))
}

// 적은 그대로 추가 (실패하면 글자를 지우지 않음)
async function addByName() {
  const name = keyword.value.trim()
  if (!name) return
  if (await save(() => shopping.add({ name }))) keyword.value = ''
}

function setDone(memo, isDone) {
  save(async () => {
    const { badges_earned: badges } = await shopping.setDone(memo, isDone)
    if (badges.length > 0) toast.show(earnedBadgeText(badges).trim(), { type: 'success' })
  })
}

function remove(memo) {
  save(() => shopping.remove(memo))
}
</script>

<style scoped>
.add-form {
  max-width: 640px;
}

.lists {
  display: grid;
  grid-template-columns: minmax(0, 3fr) minmax(0, 2fr);
  gap: 16px 64px;
  margin-top: 32px;
}

@media (max-width: 991.98px) {
  .lists {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
