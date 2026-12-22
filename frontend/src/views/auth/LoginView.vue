<!--
  로그인 화면입니다. (AUTH-02)
  로그인에 성공하면 가려던 화면(redirect) 또는 내 재료 화면으로 이동하고,
  실패하면 화면 이동 없이 서버가 보낸 메시지를 보여줍니다.
-->
<template>
  <!-- 화면 가운데에 카드 하나 -->
  <section class="min-vh-100 d-flex align-items-center justify-content-center p-4">
    <form class="card w-100 login-card" @submit.prevent="submit">
      <div class="card-body d-flex flex-column gap-3 px-4 py-5">
        <h1 class="fs-4 fw-bolder text-center mb-2">로그인</h1>

        <div>
          <label for="login-email" class="form-label">이메일</label>
          <input
            id="login-email"
            v-model="email"
            type="email"
            autocomplete="email"
            required
            class="form-control"
          />
        </div>

        <div>
          <label for="login-password" class="form-label">비밀번호</label>
          <input
            id="login-password"
            v-model="password"
            type="password"
            autocomplete="current-password"
            required
            class="form-control"
          />
        </div>

        <!-- 로그인 실패 메시지 (role="alert": 화면 낭독기가 바로 읽어줌) -->
        <p v-if="errorMessage" class="alert alert-danger small py-2 mb-0" role="alert">
          {{ errorMessage }}
        </p>

        <BaseButton type="submit" block :disabled="loading">
          {{ loading ? '로그인 중...' : '로그인' }}
        </BaseButton>

        <p class="small text-body-secondary text-center mb-0">
          아직 회원이 아니신가요?
          <RouterLink :to="{ name: 'signup' }">회원가입</RouterLink>
        </p>
      </div>
    </form>
  </section>
</template>

<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { login } from '@/api/auth'
import BaseButton from '@/components/common/BaseButton.vue'

const route = useRoute()
const router = useRouter()

const email = ref('')
const password = ref('')
const errorMessage = ref('')
const loading = ref(false) // 요청 중에는 버튼을 막아 두 번 눌리지 않게 함

async function submit() {
  errorMessage.value = ''
  loading.value = true
  try {
    await login(email.value, password.value)
    // 가려던 주소가 있으면 그곳으로, 없으면 내 재료 화면으로
    router.push(route.query.redirect || { name: 'fridge' })
  } catch (error) {
    errorMessage.value = error.message
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
/* 카드 너비 (Bootstrap에 400px 유틸리티가 없어서 여기서 정함) */
.login-card {
  max-width: 400px;
}
</style>
