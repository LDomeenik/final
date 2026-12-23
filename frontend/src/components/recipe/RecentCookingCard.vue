<!--
  마이페이지의 "최근 완료한 요리" 카드입니다. (INV-07)
  지금 취소할 수 있는 요리만 보여 주고, 하나도 없으면 카드를 그리지 않습니다.
  취소하면 cancelled를 보내 마이페이지가 점수·뱃지·글을 다시 불러오게 합니다.
-->
<template>
  <div v-if="completions.length > 0" class="card mb-4">
    <div class="card-body p-4">
      <h2 class="h5 fw-bolder mb-1">최근 완료한 요리</h2>
      <p class="small text-body-secondary mb-2">잘못 완료한 요리는 24시간 안에 취소할 수 있어요.</p>
      <ul class="list-group list-group-flush">
        <li
          v-for="completion in completions"
          :key="completion.completion_id"
          class="list-group-item d-flex align-items-center gap-3 px-0"
        >
          <span class="flex-grow-1">
            <RouterLink
              :to="{ name: 'recipe-detail', params: { id: completion.recipe_id } }"
              class="d-block fw-bold text-body text-break"
            >
              {{ completion.recipe_name }}
            </RouterLink>
            <span class="small text-body-secondary">
              {{ formatDateTime(completion.created_at) }} 완료 ·
              {{ formatDateTime(completion.revertible_until) }}까지 취소 가능
            </span>
          </span>
          <BaseButton
            variant="outline"
            size="sm"
            :aria-label="`${completion.recipe_name} 완료 취소`"
            @click="selectedId = completion.completion_id"
          >
            완료 취소
          </BaseButton>
        </li>
      </ul>
    </div>

    <CompletionCancelModal
      v-if="selectedId !== null"
      :completion-id="selectedId"
      @close="selectedId = null"
      @cancelled="onCancelled"
    />
  </div>
</template>

<script setup>
import { ref } from 'vue'

import { fetchCancellableCompletions } from '@/api/recipes'
import BaseButton from '@/components/common/BaseButton.vue'
import CompletionCancelModal from '@/components/recipe/CompletionCancelModal.vue'
import { formatDateTime } from '@/utils/format'

const emit = defineEmits(['cancelled'])

const completions = ref([])
const selectedId = ref(null) // 취소 확인 창을 연 요리

load()

async function load() {
  try {
    completions.value = await fetchCancellableCompletions()
  } catch {
    // 마이페이지의 부가 정보라서 실패하면 카드만 보여 주지 않음
  }
}

function onCancelled() {
  completions.value = completions.value.filter((row) => row.completion_id !== selectedId.value)
  selectedId.value = null
  emit('cancelled')
}
</script>
