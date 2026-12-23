<!--
  로그인 화면입니다. (AUTH-02)
  로그인에 성공하면 가려던 화면(redirect) 또는 내 재료 화면으로 이동하고,
  실패하면 화면 이동 없이 서버가 보낸 메시지를 보여줍니다.
  내 재료 화면으로 갈 때는 열린 냉장고 안으로 들어가는 효과를 보여줍니다. (utils/fridgeEntrance.js)
  소셜 로그인에서 돌아왔을 때도 이 화면을 그대로 띄웁니다. (SocialCallbackView.vue, checking)
-->
<template>
  <section class="login">
    <!-- 냉장고 그림 (꾸밈이라 화면 낭독기는 건너뜀) -->
    <div ref="picture" class="login-picture">
      <img
        ref="image"
        :src="fridgeImageUrl"
        alt=""
        width="1200"
        height="1600"
        fetchpriority="high"
        decoding="sync"
      />
    </div>

    <div class="login-form">
      <!-- inert: 소셜 로그인을 확인하는 동안 누르거나 입력할 수 없게 -->
      <form
        :class="{ 'is-waiting': checking && !isFormReady }"
        :inert="checking"
        @submit.prevent="submit"
      >
        <p class="login-brand" translate="no">Dumb Fridge</p>
        <h1 class="mb-4">냉장고에 남은 재료로<br />오늘 뭐 먹을지 정해요</h1>

        <div class="mb-3">
          <label for="login-email" class="form-label">이메일</label>
          <input
            id="login-email"
            v-model="email"
            type="email"
            name="email"
            autocomplete="email"
            spellcheck="false"
            required
            class="form-control"
          />
        </div>

        <div class="mb-2">
          <label for="login-password" class="form-label">비밀번호</label>
          <input
            id="login-password"
            v-model="password"
            type="password"
            name="password"
            autocomplete="current-password"
            required
            class="form-control"
          />
        </div>

        <p class="small text-end mb-3">
          <RouterLink :to="{ name: 'password-reset' }">비밀번호를 잊으셨나요?</RouterLink>
        </p>

        <!-- 로그인 실패 메시지 (role="alert": 화면 낭독기가 바로 읽어줌) -->
        <p v-if="errorMessage" class="alert alert-danger small py-2 mb-3" role="alert">
          {{ errorMessage }}
        </p>

        <BaseButton type="submit" size="lg" block :disabled="loading">
          {{ loading ? '로그인하는 중…' : '로그인' }}
        </BaseButton>

        <SocialLoginButtons :redirect="route.query.redirect" @ready="isFormReady = true" />

        <p class="text-body-secondary text-center mt-3 mb-0">
          처음이라면
          <RouterLink :to="{ name: 'signup' }" class="fw-bold">회원가입</RouterLink>
        </p>
      </form>
    </div>
  </section>
</template>

<script setup>
import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { login } from '@/api/auth'
import fridgeImageUrl from '@/assets/images/fridge-open.webp'
import SocialLoginButtons from '@/components/auth/SocialLoginButtons.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import {
  createEntranceVideo,
  isEntranceReady,
  playEntrance,
  waitForEntrance,
} from '@/utils/fridgeEntrance'

const props = defineProps({
  // 소셜 로그인에서 돌아와 확인하는 중
  checking: { type: Boolean, default: false },
})
defineExpose({ enterAfterSocial })

const route = useRoute()
const router = useRouter()

const email = ref('')
const password = ref('')
const errorMessage = ref('')
const loading = ref(props.checking) // 요청 중에는 버튼을 막아 두 번 눌리지 않게 함

// 소셜 로그인에서 돌아왔을 때: 소셜 버튼까지 자리를 잡은 뒤에 입력칸을 보여 줌 (버튼이 나중에 끼어들어 밀리지 않게)
const isFormReady = ref(false)
const FORM_FADE = 250 // 입력칸이 나타나는 시간(ms). 아래 CSS와 같게

// 가려던 주소가 있으면 그곳으로, 없으면 내 재료 화면으로
const target = route.query.redirect || { name: 'fridge' }

// 냉장고로 들어가는 효과 (내 재료 화면으로 갈 때만)
const picture = ref(null)
const image = ref(null)
const video = router.resolve(target).name === 'fridge' ? createEntranceVideo() : null

async function submit() {
  errorMessage.value = ''
  loading.value = true
  try {
    await login(email.value, password.value)
  } catch (error) {
    errorMessage.value = error.message
    loading.value = false
    return
  }

  // 성공하면 화면을 떠날 때까지 버튼을 막아 둠
  enter(() => router.push(target))
}

// 냉장고로 들어가면서 이동 (영상을 쓸 수 없으면 바로 이동)
function enter(move) {
  if (isEntranceReady(video)) playEntrance(video, picture.value, image.value, move)
  else move()
}

// 소셜 로그인: 돌아온 뒤에야 영상을 받기 시작하므로 잠깐 기다렸다가 들어감
async function enterAfterSocial(move) {
  await Promise.all([waitForEntrance(video), waitForForm()])
  enter(move)
}

// 입력칸이 다 나타날 때까지 기다림 (서버가 늦어도 1초까지만)
async function waitForForm() {
  if (video === null) return
  if (!isFormReady.value) {
    await new Promise((resolve) => {
      watch(isFormReady, resolve, { once: true })
      setTimeout(resolve, 1000)
    })
  }
  await new Promise((resolve) => setTimeout(resolve, FORM_FADE))
}
</script>

<style scoped>
/* 왼쪽 냉장고 그림, 오른쪽 입력칸 */
.login {
  display: grid;
  grid-template-columns: 1fr 1fr;
  min-height: 100vh;
}

.login-picture {
  display: grid;
  place-items: center;
  overflow: hidden;
  background: var(--color-primary-soft);
}

/* 그림 비율(가로 3 : 세로 4)을 지키면서 칸 안에 맞춤 */
.login-picture img {
  display: block;
  width: min(92%, 640px, 70.5vh);
  height: auto;
}

.login-form {
  display: grid;
  place-items: center;
  padding: 32px;
}

.login-form form {
  width: 100%;
  max-width: 360px;
  transition: opacity 0.25s;
}

.login-form form.is-waiting {
  opacity: 0;
}

.login-brand {
  margin-bottom: 14px;
  font-size: 20px;
  font-weight: 800;
  letter-spacing: -0.03em;
}

/* 휴대폰 너비: 그림을 위에 작게 */
@media (max-width: 767.98px) {
  .login {
    grid-template-columns: 1fr;
    grid-template-rows: auto 1fr;
  }

  .login-picture img {
    width: 189px;
    margin: 6px 0;
  }

  .login-form {
    display: block;
    padding: 26px 20px 32px;
  }

  .login-form form {
    max-width: none;
  }
}
</style>
