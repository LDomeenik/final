<!--
  추천 창에서 내 재료를 여러 개 골라 추천받는 칸입니다. (REC-06)
  먼저 쓸 재료, 오래된 재료 순서로 보여 주고, 재료 메뉴에서 들어왔으면 그 재료를 골라 둔 채로 맨 앞에 둡니다.
  "추천받기"를 누르면 pick으로 고른 재료 번호를 알립니다.
-->
<template>
  <fieldset v-if="choices.length > 0">
    <legend class="form-label mb-2">재료 골라서 추천받기</legend>
    <div class="d-flex flex-wrap gap-2">
      <button
        v-for="chip in shownChoices"
        :key="chip.groupId"
        type="button"
        :class="['btn btn-sm rounded-pill', isSelected(chip) ? 'btn-deep' : 'btn-white']"
        :aria-pressed="isSelected(chip)"
        :disabled="!isSelected(chip) && selectedIds.length >= MAX_COUNT"
        @click="toggle(chip)"
      >
        {{ chip.name }}
      </button>
      <button
        v-if="choices.length > shownChoices.length"
        type="button"
        class="btn btn-sm btn-link"
        @click="isExpanded = true"
      >
        {{ choices.length - shownChoices.length }}개 더 보기
      </button>
    </div>

    <BaseButton v-if="isChanged" size="sm" class="mt-3" @click="emit('pick', [...selectedIds])">
      고른 재료 {{ selectedIds.length }}개로 추천받기
    </BaseButton>
  </fieldset>
</template>

<script setup>
import { computed, ref } from 'vue'

import BaseButton from '@/components/common/BaseButton.vue'

const MAX_COUNT = 10 // API가 받는 최대 개수
const FIRST_COUNT = 12 // 처음에 보여 줄 개수

// 고른 재료 그룹 번호 (고른 순서)
const selectedIds = defineModel('selectedIds', { type: Array, required: true })

const props = defineProps({
  // buildChips()가 만든 내 재료 칩
  chips: { type: Array, required: true },
  // 지금 보여 주는 추천에 쓴 재료 그룹 번호 (고른 재료로 받은 추천이 아니면 빈 배열)
  usedIds: { type: Array, required: true },
})
const emit = defineEmits(['pick'])

// 처음 열 때 골라 둔 재료 (누를 때마다 자리가 바뀌지 않도록 순서는 이 값으로만 정함)
const initialIds = [...selectedIds.value]

// 고를 재료: 양념은 빼되, 재료 메뉴에서 골라 온 양념은 보여 줌
const choices = computed(() => {
  const rank = (chip) => {
    if (initialIds.includes(chip.groupId)) return 0
    return chip.isUseFirst ? 1 : 2
  }
  return props.chips
    .filter((chip) => !chip.isSeasoning || initialIds.includes(chip.groupId))
    .sort((a, b) => rank(a) - rank(b) || b.days - a.days)
})

const isExpanded = ref(false)
const shownChoices = computed(() =>
  isExpanded.value ? choices.value : choices.value.slice(0, FIRST_COUNT),
)

// 지금 보여 주는 추천과 다르게 골랐을 때만 버튼을 보여 줌
const isChanged = computed(() => {
  const ids = selectedIds.value
  if (ids.length === 0) return false
  return ids.length !== props.usedIds.length || ids.some((id) => !props.usedIds.includes(id))
})

function isSelected(chip) {
  return selectedIds.value.includes(chip.groupId)
}

function toggle(chip) {
  selectedIds.value = isSelected(chip)
    ? selectedIds.value.filter((id) => id !== chip.groupId)
    : [...selectedIds.value, chip.groupId]
}
</script>
