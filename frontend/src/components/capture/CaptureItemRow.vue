<!--
  캡처 확인 화면의 품목 한 줄입니다. (INV-02)
  체크를 끄면 재고에 넣지 않고, "바꾸기"를 누르면 재료 그룹을 검색해 고칩니다.
  이미 등록된 품목(isRegistered)은 체크된 채로 잠깁니다.
  줄 값은 v-model(row)로 부모와 함께 씁니다: { id, productName, isIncluded, isRegistered, isFrozen, isUnmatched, choice }
  - isFrozen: 얼린 재료인지 (캡처에 냉동 표시가 있으면 켜진 채로 시작)
  - isUnmatched: 식품이지만 맞는 재료를 찾지 못한 품목인지 (제외로 시작하고 이유를 보여 줌)
  - choice: 고른 재료 { ingredientId 또는 groupId, name }, 아직 없으면 null
-->
<template>
  <li class="list-group-item">
    <div class="d-flex align-items-center gap-2">
      <!-- 넣기 체크 + 상품명 -->
      <input
        :id="`capture-item-${row.id}`"
        v-model="row.isIncluded"
        type="checkbox"
        class="form-check-input flex-shrink-0 mt-0"
        :disabled="disabled || row.isRegistered"
      />
      <label
        :for="`capture-item-${row.id}`"
        :class="[
          'flex-grow-1 text-break',
          { 'text-body-secondary': !row.isIncluded || row.isRegistered },
        ]"
      >
        {{ row.productName }}
      </label>

      <!-- 고른 재료 + 바꾸기 -->
      <span v-if="!row.isIncluded" class="badge text-bg-light border">제외</span>
      <template v-else-if="row.choice">
        <span class="badge text-bg-success">{{ row.choice.name }}</span>
        <BaseButton
          v-if="!row.isRegistered"
          variant="outline"
          size="sm"
          :disabled="disabled"
          @click="isEditing = !isEditing"
        >
          {{ isEditing ? '닫기' : '바꾸기' }}
        </BaseButton>
      </template>
    </div>

    <!-- 맞는 재료를 찾지 못해 제외로 시작한 품목: 넣는 방법 안내 -->
    <p
      v-if="!row.isIncluded && row.isUnmatched && !row.choice"
      class="small text-body-secondary mt-1 ms-4 mb-0"
    >
      맞는 재료를 찾지 못했어요. 넣으려면 체크하고 재료를 골라 주세요.
    </p>

    <!-- 냉동 여부: AI가 읽은 값에서 시작해 직접 고칠 수 있음 -->
    <div v-if="row.isIncluded && !row.isRegistered" class="form-check mt-1 ms-4 mb-0">
      <input
        :id="`capture-item-frozen-${row.id}`"
        v-model="row.isFrozen"
        type="checkbox"
        class="form-check-input"
        :disabled="disabled"
      />
      <label
        :for="`capture-item-frozen-${row.id}`"
        class="form-check-label small text-body-secondary"
      >
        냉동
      </label>
    </div>

    <p v-if="row.isRegistered" class="small text-body-secondary mt-1 mb-0">이미 등록된 재료예요.</p>

    <!-- 재료 검색: 아직 고르지 않았으면 항상, 골랐으면 "바꾸기"를 눌렀을 때 -->
    <div v-if="isSearching" class="mt-2">
      <p v-if="!row.choice" class="small text-danger mb-1">재료를 선택해 주세요.</p>
      <IngredientSearch @select="choose" />
    </div>
    <p v-if="error" class="small text-danger mt-2 mb-0">{{ error }}</p>
  </li>
</template>

<script setup>
import { computed, ref } from 'vue'

import BaseButton from '@/components/common/BaseButton.vue'
import IngredientSearch from '@/components/fridge/IngredientSearch.vue'

const row = defineModel({ type: Object, required: true })

defineProps({
  // 서버가 돌려준 이 줄의 에러 문구
  error: { type: String, default: '' },
  // 저장 중에는 고칠 수 없게
  disabled: { type: Boolean, default: false },
})

const isEditing = ref(false) // "바꾸기"를 눌러 검색칸을 연 상태

const isSearching = computed(() => row.value.isIncluded && (!row.value.choice || isEditing.value))

// 검색에서 고른 그룹으로 바꾸기 (서버가 그룹의 대표 재료로 저장)
function choose(group) {
  row.value.choice = { groupId: group.group_id, name: group.group_name }
  isEditing.value = false
}
</script>
