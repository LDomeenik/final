<!--
  로그인 화면입니다. (AUTH-02)
  로그인에 성공하면 가려던 화면(redirect) 또는 홈으로 이동하고,
  실패하면 화면 이동 없이 서버가 보낸 메시지를 보여줍니다.
-->
<template>
  <section class="login">
    <form class="card" @submit.prevent="submit">
      <h1 class="title">로그인</h1>

      <label class="field">
        <span class="label">이메일</span>
        <input v-model="email" type="email" autocomplete="email" required class="input" />
      </label>

      <label class="field">
        <span class="label">비밀번호</span>
        <input
          v-model="password"
          type="password"
          autocomplete="current-password"
          required
          class="input"
        />
      </label>

      <!-- 로그인 실패 메시지 (role="alert": 화면 낭독기가 바로 읽어줌) -->
      <p v-if="errorMessage" class="error" role="alert">{{ errorMessage }}</p>

      <BaseButton type="submit" block :disabled="loading">
        {{ loading ? '로그인 중...' : '로그인' }}
      </BaseButton>

      <p class="signup">
        아직 회원이 아니신가요?
        <RouterLink :to="{ name: 'signup' }">회원가입</RouterLink>
      </p>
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
    // 가려던 주소가 있으면 그곳으로, 없으면 홈으로
    router.push(route.query.redirect || { name: 'home' })
  } catch (error) {
    errorMessage.value = error.message
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
/* 화면 가운데에 카드 하나 */
.login {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
}

.card {
  width: 100%;
  max-width: 400px;
  padding: 40px 32px;
  border-radius: var(--radius-xl);
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.title {
  font-size: 24px;
  font-weight: 800;
  text-align: center;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.label {
  font-size: 14px;
  font-weight: 700;
  color: var(--color-text-sub);
}

.input {
  height: 46px; /* 버튼과 같은 높이 */
  padding: 0 14px;
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-md);
  font-size: 15px;
}

.input:focus {
  outline: 2px solid var(--color-primary);
  outline-offset: -1px;
}

.error {
  padding: 10px 14px;
  border-radius: var(--radius-md);
  background: var(--color-warning-soft);
  color: var(--color-warning-text);
  font-size: 14px;
}

.signup {
  font-size: 14px;
  color: var(--color-text-muted);
  text-align: center;
}
</style>
