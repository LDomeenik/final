<!--
  내 재료 화면입니다.
  TODO(INV-04): 분류별 재료 칩 목록으로 교체 (v2)
  재료 넣기 창은 INV-03 v2(#51)에서 품목·구매일 형식으로 바뀝니다.
-->
<template>
  <section>
    <!-- 머리 영역: 제목 + 버튼 -->
    <div class="d-flex align-items-center justify-content-between mb-4">
      <h1 class="h3 fw-bolder mb-0">내 재료</h1>
      <BaseButton @click="isAddOpen = true">+ 재료 넣기</BaseButton>
    </div>

    <p class="text-body-secondary">INV-04에서 분류별 재료 칩 목록으로 바뀔 화면이에요.</p>

    <AddItemsModal :open="isAddOpen" @close="isAddOpen = false" @saved="onItemsSaved" />
  </section>
</template>

<script setup>
import { ref } from 'vue'

import BaseButton from '@/components/common/BaseButton.vue'
import AddItemsModal from '@/components/fridge/AddItemsModal.vue'
import { useToastStore } from '@/stores/toast'

const toast = useToastStore()

// 재료 넣기 창 열림 여부
const isAddOpen = ref(false)

// 재료를 넣으면 창을 닫고 몇 개 넣었는지 알려 줌 (목록 표시는 INV-04에서)
function onItemsSaved(createdItems) {
  isAddOpen.value = false
  toast.show(`재료 ${createdItems.length}개를 넣었어요.`, { type: 'success' })
}
</script>