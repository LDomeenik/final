<!--
  댓글 입력칸입니다. (COM-07) 댓글 작성, 답글 작성, 댓글 수정에 함께 사용합니다.
  저장에 실패하면 쓰던 내용을 지우지 않고 이유를 보여 줍니다.

  사용 예: <CommentForm label="댓글" submit-label="등록" :save="addComment" />
-->
<template>
  <form @submit.prevent="submit">
    <textarea
      v-model="content"
      class="form-control"
      rows="2"
      :maxlength="MAX_LENGTH"
      :aria-label="label"
      :placeholder="placeholder"
    ></textarea>
    <p v-if="errorMessage" class="small text-danger mb-0 mt-1" role="alert">{{ errorMessage }}</p>
    <div class="d-flex align-items-center justify-content-end gap-2 mt-2">
      <span class="small text-body-secondary me-auto">{{ content.length }}/{{ MAX_LENGTH }}</span>
      <BaseButton
        v-if="cancelable"
        variant="outline"
        size="sm"
        :disabled="saving"
        @click="emit('cancel')"
      >
        취소
      </BaseButton>
      <BaseButton type="submit" size="sm" :disabled="saving || content.trim() === ''">
        {{ submitLabel }}
      </BaseButton>
    </div>
  </form>
</template>

<script setup>
import { ref } from 'vue'

import BaseButton from '@/components/common/BaseButton.vue'

// 서버와 같은 기준 (서버도 한 번 더 확인)
const MAX_LENGTH = 500

const props = defineProps({
  // 입력칸 이름 (화면 낭독기용)
  label: { type: String, required: true },
  submitLabel: { type: String, required: true },
  placeholder: { type: String, default: '' },
  // 처음 내용 (수정할 때)
  initial: { type: String, default: '' },
  // 취소 버튼을 보여 줄지
  cancelable: { type: Boolean, default: false },
  // 내용을 받아 저장하는 함수 (Promise)
  save: { type: Function, required: true },
})

const emit = defineEmits(['cancel'])

const content = ref(props.initial)
const saving = ref(false)
const errorMessage = ref('')

async function submit() {
  if (saving.value || content.value.trim() === '') return

  saving.value = true
  errorMessage.value = ''
  try {
    await props.save(content.value)
    content.value = ''
  } catch (error) {
    // 내용 오류나 답글 대상 오류가 있으면 그 문구, 없으면 전체 문구
    const messages = error.fields?.content ?? error.fields?.parent_id
    errorMessage.value = messages ? messages[0] : error.message
  } finally {
    saving.value = false
  }
}
</script>
