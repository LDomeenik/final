<!--
  비밀번호 찾기 화면입니다. (AUTH-07)
  가입한 이메일을 메일로 받은 번호로 인증한 뒤 새 비밀번호를 정합니다.
-->
<template>
  <section class="min-vh-100 d-flex align-items-center justify-content-center p-4">
    <form class="card w-100 reset-card" @submit.prevent="submit">
      <div class="card-body d-flex flex-column gap-3 p-4">
        <div>
          <h1 class="fs-4 fw-bolder mb-1">비밀번호 찾기</h1>
          <p class="text-body-secondary mb-0">
            가입한 이메일로 받은 번호를 확인하면 새 비밀번호를 정할 수 있어요.
          </p>
        </div>

        <EmailVerifyField
          v-model:email="form.email"
          v-model:token="form.email_token"
          purpose="reset"
          :error="fieldErrors.email?.join(' ')"
          @clear-error="delete fieldErrors.email"
        />

        <!-- 이메일을 인증한 뒤에만 입력 -->
        <template v-if="form.email_token">
          <div v-for="field in PASSWORD_FIELDS" :key="field.name">
            <label :for="`reset-${field.name}`" class="form-label">{{ field.label }}</label>
            <input
              :id="`reset-${field.name}`"
              v-model="form[field.name]"
              type="password"
              autocomplete="new-password"
              required
              class="form-control"
              :aria-describedby="`reset-${field.name}-error`"
              @input="delete fieldErrors[field.name]"
            />
            <div :id="`reset-${field.name}-error`" class="form-text text-danger" role="status">
              {{ fieldErrors[field.name]?.join(' ') }}
            </div>
          </div>

          <p v-if="errorMessage" class="alert alert-danger small py-2 mb-0" role="alert">
            {{ errorMessage }}
          </p>
          <BaseButton type="submit" size="lg" block :disabled="isSaving">
            {{ isSaving ? '바꾸는 중…' : '비밀번호 바꾸기' }}
          </BaseButton>
        </template>

        <p class="small text-body-secondary text-center mb-0">
          구글·카카오·네이버로 가입했다면 비밀번호가 없어요.
          <RouterLink :to="{ name: 'login' }" class="fw-bold">로그인 화면으로</RouterLink>
        </p>
      </div>
    </form>
  </section>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'

import { resetPassword } from '@/api/auth'
import EmailVerifyField from '@/components/auth/EmailVerifyField.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import { useToastStore } from '@/stores/toast'

const PASSWORD_FIELDS = [
  { name: 'new_password', label: '새 비밀번호 (8자 이상)' },
  { name: 'new_password_confirm', label: '새 비밀번호 확인' },
]

const router = useRouter()
const toast = useToastStore()

// 입력값 (이름은 API의 필드와 같음)
const form = ref({ email: '', email_token: '', new_password: '', new_password_confirm: '' })
const fieldErrors = ref({})
const errorMessage = ref('')
const isSaving = ref(false)

async function submit() {
  if (!form.value.email_token) return // 인증 전에는 저장 버튼이 없지만 Enter로 제출될 수 있음

  errorMessage.value = ''
  fieldErrors.value = {}
  isSaving.value = true
  try {
    await resetPassword(form.value)
    toast.show('비밀번호를 바꿨어요. 새 비밀번호로 로그인해 주세요.', { type: 'success' })
    router.replace({ name: 'login' })
  } catch (error) {
    fieldErrors.value = error.fields ?? {}
    if (fieldErrors.value.email) form.value.email_token = '' // 인증한 지 30분이 지났으면 다시 인증
    if (!error.fields) errorMessage.value = error.message
  } finally {
    isSaving.value = false
  }
}
</script>

<style scoped>
.reset-card {
  max-width: 440px;
}
</style>
