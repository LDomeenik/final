<!--
  비밀번호 변경 창입니다. (AUTH-03)
  바꾸면 모든 기기에서 로그아웃되므로, 성공하면 로그인 화면으로 보냅니다.
  열 때마다 새로 만들어 입력한 비밀번호가 남지 않게, 쓰는 화면에서 v-if로 열고 닫습니다.
-->
<template>
  <BaseModal open title="비밀번호 변경" :closable="!saving" @close="emit('close')">
    <form id="password-form" @submit.prevent="submit">
      <p class="small text-body-secondary">
        비밀번호를 바꾸면 모든 기기에서 로그아웃되고, 새 비밀번호로 다시 로그인해야 해요.
      </p>

      <div v-for="field in FIELDS" :key="field.name" class="mb-3">
        <label :for="field.name" class="form-label">{{ field.label }}</label>
        <input
          :id="field.name"
          v-model="form[field.name]"
          type="password"
          :autocomplete="field.autocomplete"
          required
          class="form-control"
          :aria-describedby="`${field.name}-error`"
          @input="delete fieldErrors[field.name]"
        />
        <div :id="`${field.name}-error`" class="form-text text-danger" role="status">
          {{ fieldErrors[field.name]?.join(' ') }}
        </div>
      </div>

      <p v-if="errorMessage" class="alert alert-danger small py-2 mb-0" role="alert">
        {{ errorMessage }}
      </p>
    </form>

    <template #footer>
      <BaseButton variant="outline" :disabled="saving" @click="emit('close')">취소</BaseButton>
      <!-- 버튼이 form 바깥(아래 버튼 영역)에 있어서 form 속성으로 연결 -->
      <BaseButton type="submit" form="password-form" :disabled="saving">
        {{ saving ? '바꾸는 중...' : '비밀번호 바꾸기' }}
      </BaseButton>
    </template>
  </BaseModal>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'

import { changePassword } from '@/api/auth'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseModal from '@/components/common/BaseModal.vue'
import { useToastStore } from '@/stores/toast'

const emit = defineEmits(['close'])

const router = useRouter()
const toast = useToastStore()

// 입력칸 (name은 비밀번호 변경 API의 필드와 같음)
const FIELDS = [
  { name: 'current_password', label: '현재 비밀번호', autocomplete: 'current-password' },
  { name: 'new_password', label: '새 비밀번호 (8자 이상)', autocomplete: 'new-password' },
  { name: 'new_password_confirm', label: '새 비밀번호 확인', autocomplete: 'new-password' },
]

const form = ref({
  current_password: '',
  new_password: '',
  new_password_confirm: '',
})
const fieldErrors = ref({}) // 서버가 보낸 칸별 오류 { new_password: ['...'] }
const errorMessage = ref('') // 특정 칸의 오류가 아닐 때 (연결 오류 등)
const saving = ref(false)

async function submit() {
  fieldErrors.value = {}
  errorMessage.value = ''
  saving.value = true
  try {
    await changePassword(form.value)
    toast.show('비밀번호를 바꿨어요. 새 비밀번호로 로그인해 주세요', { type: 'success' })
    router.push({ name: 'login' })
  } catch (error) {
    if (error.fields) {
      fieldErrors.value = error.fields
    } else {
      errorMessage.value = error.message
    }
  } finally {
    saving.value = false
  }
}
</script>
