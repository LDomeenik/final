<!--
재료 이름을 입력하면 표준 재료 후보를 보여 주는 자동완성 입력칸입니다.
후보를 고르면 select 이벤트로 재료 객체를 부모에 보내고, 입력칸을 비웁니다.
재료 넣기 창(INV-03)에서 사용합니다.
-->

<template>
  <div class="ingredient-search">
    <input
      v-model="keyword"
      class="ingredient-search__input"
      type="text"
      placeholder="재료 이름을 입력하세요 (예: 우유)"
      @focus="isOpen = true"
      @blur="isOpen = false"
    />

    <!-- 후보 목록: 입력칸에 글자가 있고, 포커스가 있을 때만 -->
    <ul v-if="isOpen && keyword.trim()" class="ingredient-search__list">
      <li v-if="isSearching" class="ingredient-search__message">찾는 중...</li>
      <li v-else-if="errorMessage" class="ingredient-search__message">{{ errorMessage }}</li>
      <li v-else-if="!suggestions.length" class="ingredient-search__message">
        목록에 없는 재료예요.
      </li>

      <!-- mousedown.prevent: 클릭하는 순간 입력칸 blur가 먼저 일어나 목록이 사라지는 것을 막음 -->
      <li
        v-for="ingredient in suggestions"
        v-else
        :key="ingredient.ingredient_id"
        class="ingredient-search__option"
        @mousedown.prevent="choose(ingredient)"
      >
        <IngredientIcon
          :name="ingredient.ingredient_name"
          :icon="ingredient.group.icon"
          size="sm"
        />
        <span class="ingredient-search__name">{{ ingredient.ingredient_name }}</span>
        <span class="ingredient-search__group">{{ ingredient.group.group_name }}</span>
      </li>
    </ul>
  </div>
</template>

<script setup>
import { onBeforeUnmount, ref, watch } from 'vue'

import { searchIngredients } from '@/api/ingredients'
import IngredientIcon from '@/components/common/IngredientIcon.vue'

const emit = defineEmits(['select'])

// 상태
const keyword = ref('') // 입력한 글자
const suggestions = ref([]) // 후보 목록
const isOpen = ref(false) // 후보 목록 표시 여부 (입력칸에 포커스가 있을 때)
const isSearching = ref(false) // 검색 요청 중
const errorMessage = ref('') // 검색 실패 문구

// 마지막 입력 후 이 시간(ms) 동안 더 입력이 없을 때만 검색 (글자마다 요청하지 않게)
const DEBOUNCE_MS = 250
let timer = null

// 입력이 바뀔 때마다: 이전 예약을 취소하고 다시 예약
watch(keyword, (value) => {
  clearTimeout(timer)
  const q = value.trim()

  // 빈 검색어는 서버가 400으로 거절하므로 요청하지 않음
  if (!q) {
    suggestions.value = []
    isSearching.value = false
    return
  }

  isSearching.value = true
  timer = setTimeout(() => search(q), DEBOUNCE_MS)
})

// 검색 요청
async function search(q) {
  errorMessage.value = ''
  try {
    const results = await searchIngredients(q)
    // 늦게 온 응답 버리기: 그사이 입력이 바뀌었으면 이 결과는 쓰지 않음
    if (q !== keyword.value.trim()) return
    suggestions.value = results
  } catch (error) {
    if (q !== keyword.value.trim()) return
    errorMessage.value = error.message
  } finally {
    if (q === keyword.value.trim()) isSearching.value = false
  }
}

// 후보 선택: 부모에 재료를 보내고 입력칸 비우기 (이어서 다음 재료를 바로 입력할 수 있게)
function choose(ingredient) {
  emit('select', ingredient)
  keyword.value = ''
}

// 창이 닫혀 컴포넌트가 사라질 때 예약된 검색 취소
onBeforeUnmount(() => clearTimeout(timer))
</script>

<style scoped>
/* 입력칸 + 아래로 펼쳐지는 목록 (목록 위치의 기준) */
.ingredient-search {
  position: relative;
}

.ingredient-search__input {
  width: 100%;
  padding: 12px 14px;
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-md);
  font-size: 15px;
}

.ingredient-search__input:focus {
  outline: 2px solid var(--color-primary);
  outline-offset: -1px;
}

/* 후보 목록: 입력칸 바로 아래에 겹쳐 표시 */
.ingredient-search__list {
  position: absolute;
  top: calc(100% + 4px);
  left: 0;
  right: 0;
  z-index: 10; /* 아래 표보다 위에 보이게 */
  max-height: 280px; /* 후보가 많으면 목록 안에서 스크롤 */
  overflow-y: auto;
  margin: 0;
  padding: 6px;
  list-style: none;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  box-shadow: 0 8px 24px rgb(0 0 0 / 8%);
}

.ingredient-search__option {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border-radius: var(--radius-sm);
  cursor: pointer;
}

.ingredient-search__option:hover {
  background: var(--color-primary-soft);
}

.ingredient-search__name {
  font-weight: 600;
}

.ingredient-search__group {
  margin-left: auto; /* 그룹 이름은 오른쪽 끝 */
  font-size: 13px;
  color: var(--color-text-muted);
}

.ingredient-search__message {
  padding: 10px;
  font-size: 14px;
  color: var(--color-text-muted);
}
</style>
