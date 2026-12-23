<!--
  채팅 상대나 메시지를 신고하는 창입니다. (COM-10)
  message가 있으면 그 메시지를, null이면 상대를 신고합니다. 열 때마다 새로 만들어 씁니다(v-if).
-->
<template>
  <BaseModal
    open
    :title="message ? '이 메시지를 신고할까요?' : `${nickname}님을 신고할까요?`"
    :closable="!saving"
    @close="emit('close')"
  >
    <form id="chat-report" @submit.prevent="submit">
      <p v-if="message?.content" class="border rounded p-2 text-break small">
        {{ message.content }}
      </p>
      <fieldset class="mb-3">
        <legend class="fs-6 fw-bold">신고 이유</legend>
        <div v-for="item in REASONS" :key="item.value" class="form-check">
          <input
            :id="`reason-${item.value}`"
            v-model="reason"
            class="form-check-input"
            type="radio"
            name="reason"
            :value="item.value"
          />
          <label class="form-check-label" :for="`reason-${item.value}`">{{ item.label }}</label>
        </div>
      </fieldset>
      <label class="form-label fw-bold" for="report-detail">자세한 내용 (선택)</label>
      <textarea
        id="report-detail"
        v-model="detail"
        class="form-control"
        rows="3"
        maxlength="500"
      ></textarea>
      <p class="small text-body-secondary mt-2 mb-0">
        관리자가 확인해요. 상대에게는 알리지 않고, 신고해도 차단되지는 않아요.
      </p>
      <p v-if="errorMessage" class="small text-danger mt-2 mb-0" role="alert">
        {{ errorMessage }}
      </p>
    </form>
    <template #footer>
      <BaseButton variant="outline" :disabled="saving" @click="emit('close')">취소</BaseButton>
      <BaseButton
        variant="danger"
        type="submit"
        form="chat-report"
        :disabled="saving || reason === ''"
      >
        신고
      </BaseButton>
    </template>
  </BaseModal>
</template>

<script setup>
import { ref } from 'vue'

import { reportChat } from '@/api/chats'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseModal from '@/components/common/BaseModal.vue'
import { useToastStore } from '@/stores/toast'

// value: API의 reason
const REASONS = [
  { value: 'abuse', label: '욕설·비방' },
  { value: 'fraud', label: '사기·약속 불이행' },
  { value: 'sexual', label: '성적인 내용' },
  { value: 'spam', label: '광고·도배' },
  { value: 'etc', label: '기타' },
]

const props = defineProps({
  roomId: { type: Number, required: true },
  // 상대 닉네임
  nickname: { type: String, required: true },
  // 신고할 메시지 (상대를 신고하면 null)
  message: { type: Object, default: null },
})

const emit = defineEmits(['close'])

const toast = useToastStore()
const reason = ref('')
const detail = ref('')
const saving = ref(false)
const errorMessage = ref('')

async function submit() {
  saving.value = true
  errorMessage.value = ''
  try {
    await reportChat(props.roomId, {
      reason: reason.value,
      detail: detail.value,
      message_id: props.message ? props.message.message_id : null,
    })
    toast.show('신고를 접수했어요', { type: 'success' })
    emit('close')
  } catch (error) {
    errorMessage.value = error.message
  } finally {
    saving.value = false
  }
}
</script>
