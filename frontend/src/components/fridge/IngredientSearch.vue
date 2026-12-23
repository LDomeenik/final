<!--
재료 이름을 입력하면 재료 그룹 후보를 보여 주는 자동완성 입력칸입니다. (INV-03 v2)
후보를 고르면 select 이벤트로 그룹 객체를 부모에 보내고, 입력칸을 비웁니다.
이미 표에 넣은 그룹(addedIds)은 "추가됨"으로 보이고 고를 수 없습니다.
장보기(REC-08)처럼 적은 글자를 그대로 쓰는 화면은 v-model:keyword로 입력값을 받습니다.
-->

<template>
  <div class="ingredient-search">
    <input
      v-model="keyword"
      class="ingredient-search__input"
      type="text"
      maxlength="50"
      :placeholder="placeholder"
      aria-label="재료 검색"
      @focus="isOpen = true"
      @blur="isOpen = false"
    />

    <!-- 후보 목록: 입력칸에 글자가 있고, 포커스가 있을 때만 -->
    <ul v-if="isOpen && keyword.trim()" class="ingredient-search__list">
      <li v-if="isSearching" class="ingredient-search__message">찾는 중…</li>
      <li v-else-if="errorMessage" class="ingredient-search__message">{{ errorMessage }}</li>
      <li v-else-if="!suggestions.length" class="ingredient-search__message">
        {{ emptyText }}
      </li>

      <!-- mousedown.prevent: 클릭하는 순간 입력칸 blur가 먼저 일어나 목록이 사라지는 것을 막음 -->
      <li
        v-for="group in suggestions"
        v-else
        :key="group.group_id"
        :class="['ingredient-search__option', { 'is-added': isAdded(group) }]"
        :aria-disabled="isAdded(group)"
        @mousedown.prevent="choose(group)"
      >
        <IngredientIcon :name="group.group_name" :icon="group.icon" size="sm" />
        <span class="ingredient-search__name">{{ group.group_name }}</span>
        <span class="ingredient-search__group">
          {{ isAdded(group) ? '추가됨' : group.category }}
        </span>
      </li>
    </ul>
  </div>
</template>

<script setup>
import { onBeforeUnmount, ref, watch } from 'vue'

import { searchIngredientGroups } from '@/api/ingredients'
import IngredientIcon from '@/components/common/IngredientIcon.vue'

const props = defineProps({
  // 이미 표에 있는 group_id 목록 (같은 창에서 두 번 넣지 않게)
  addedIds: {
    type: Array,
    default: () => [],
  },
  placeholder: {
    type: String,
    default: '재료 이름을 입력하세요 (예: 두부)',
  },
  // 검색 결과가 없을 때 문구
  emptyText: {
    type: String,
    default: '목록에 없는 재료예요.',
  },
})

const emit = defineEmits(['select'])

// 상태
const keyword = defineModel('keyword', { type: String, default: '' }) // 입력한 글자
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

  // 빈 검색어는 요청하지 않음 (서버는 q가 없으면 전체 목록을 줌)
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
    const results = await searchIngredientGroups(q)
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

function isAdded(group) {
  return props.addedIds.includes(group.group_id)
}

// 후보 선택: 부모에 그룹을 보내고 입력칸 비우기 (이어서 다음 재료를 바로 입력할 수 있게)
function choose(group) {
  if (isAdded(group)) return
  emit('select', group)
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
  height: 48px;
  padding: 0 16px;
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-md);
  font-size: 16px; /* 이보다 작으면 아이폰이 입력할 때 화면을 확대함 */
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

/* 이미 표에 있는 그룹: 흐리게, 누를 수 없음 */
.ingredient-search__option.is-added {
  opacity: 0.5;
  cursor: default;
}

.ingredient-search__option.is-added:hover {
  background: none;
}

.ingredient-search__name {
  font-weight: 600;
}

.ingredient-search__group {
  margin-left: auto; /* 분류는 오른쪽 끝 */
  font-size: 13px;
  color: var(--color-text-muted);
}

.ingredient-search__message {
  padding: 10px;
  font-size: 14px;
  color: var(--color-text-muted);
}
</style>
