<!--
  "장보기에 담기" 버튼입니다. (REC-08, 요리 완료 결과와 추천 카드에서 사용)
  이미 살 것에 있는 재료면 "담았어요"로 바뀌고 누를 수 없습니다.
  사용: <AddToShoppingButton :group-id="25" name="두부" />
-->
<template>
  <BaseButton
    variant="soft"
    size="sm"
    :disabled="isAdded || isSaving"
    :aria-label="isAdded ? `${name} 담았어요` : `${name} 장보기에 담기`"
    @click="add"
  >
    {{ isAdded ? '담았어요' : '장보기에 담기' }}
  </BaseButton>
</template>

<script setup>
import { computed, ref } from 'vue'

import BaseButton from '@/components/common/BaseButton.vue'
import { useShoppingStore } from '@/stores/shopping'
import { useToastStore } from '@/stores/toast'

const props = defineProps({
  groupId: { type: Number, required: true },
  name: { type: String, required: true }, // 화면 읽기 프로그램이 어느 재료인지 알 수 있게
})

const shopping = useShoppingStore()
const toast = useToastStore()

const isSaving = ref(false)
const isAdded = computed(() => shopping.todoGroupIds.has(props.groupId))

// 처음 쓰는 화면이면 목록을 받아 이미 담은 재료인지 확인 (실패해도 담기는 할 수 있음)
shopping.loadOnce()

async function add() {
  isSaving.value = true
  try {
    await shopping.add({ group_id: props.groupId })
  } catch (error) {
    toast.show(error.message, { type: 'warning' })
  } finally {
    isSaving.value = false
  }
}
</script>
