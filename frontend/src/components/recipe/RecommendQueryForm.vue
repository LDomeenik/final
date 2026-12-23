<!--
  한 문장 요청 입력란입니다. (REC-01) 지금은 추천 모달에서 쓰고, 다른 화면으로 옮길 수 있게 따로 만들었습니다.
  적은 문장은 v-model로 주고받고, 요청은 search 이벤트로 알립니다.

  사용 예: <RecommendQueryForm v-model="text" :searching="false" :notice="notice" @search="search" />
-->
<template>
  <form @submit.prevent="submit">
    <div class="d-flex gap-2">
      <input
        v-model="text"
        type="text"
        class="form-control"
        :maxlength="MAX_LENGTH"
        aria-label="먹고 싶은 요리 요청"
        placeholder="예: 매콤한 국물 요리…"
      />
      <BaseButton type="submit" class="flex-shrink-0" :disabled="searching || text.trim() === ''">
        추천받기
      </BaseButton>
    </div>
    <p v-if="notice" class="small text-danger mb-0 mt-1" role="alert">{{ notice }}</p>
  </form>
</template>

<script setup>
import BaseButton from '@/components/common/BaseButton.vue'

// 서버와 같은 기준 (서버도 한 번 더 확인)
const MAX_LENGTH = 100

// 적은 요청 문장
const text = defineModel({ type: String, required: true })

const props = defineProps({
  // 요청 추천을 받는 중인지 (두 번 누르기 방지)
  searching: { type: Boolean, default: false },
  // 입력란 아래 안내 (요리와 관계없는 요청, 하루 횟수 초과 등)
  notice: { type: String, default: '' },
})

const emit = defineEmits(['search'])

function submit() {
  const query = text.value.trim()
  if (props.searching || query === '') return
  emit('search', query)
}
</script>
