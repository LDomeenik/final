<!--
  구글·카카오·네이버 로그인 화면에서 돌아오는 화면입니다. (AUTH-06)
  - 가입한 사람: 바로 로그인하고 가려던 화면(없으면 내 재료)으로 이동
  - 처음 온 사람: 닉네임과 활동 지역(선택)을 정하면 가입
  - 내 재료 화면으로 갈 때는 로그인 화면처럼 냉장고 안으로 들어가는 효과를 보여줌 (utils/fridgeEntrance.js)
  - 취소했거나 확인에 실패하면 안내와 함께 로그인 화면으로 가는 버튼
-->
<template>
  <!-- 확인하는 중: 냉장고 그림 (꾸밈이라 화면 낭독기는 건너뜀) -->
  <section v-if="isChecking" ref="picture" class="checking">
    <img ref="image" :src="fridgeImageUrl" alt="" width="1200" height="1600" />
    <p class="mb-0" role="status">로그인하는 중이에요.</p>
  </section>

  <section v-else class="min-vh-100 d-flex align-items-center justify-content-center p-4">
    <!-- 처음 온 사람: 가입 -->
    <form v-if="signupToken" class="card w-100 callback-card" @submit.prevent="submit">
      <div class="card-body d-flex flex-column gap-3 p-4">
        <div>
          <h1 class="fs-4 fw-bolder mb-1">닉네임만 정하면 끝나요</h1>
          <p class="text-body-secondary mb-0">
            {{ PROVIDER_NAMES[provider] }} 계정으로 처음 오셨네요. 다른 사람에게 보일 이름을 정해
            주세요.
          </p>
        </div>

        <div>
          <label for="social-nickname" class="form-label">닉네임 (2~20자)</label>
          <input
            id="social-nickname"
            v-model.trim="nickname"
            type="text"
            autocomplete="nickname"
            minlength="2"
            maxlength="20"
            required
            :class="['form-control', { 'is-invalid': fieldErrors.nickname }]"
            aria-describedby="social-nickname-error"
            @input="delete fieldErrors.nickname"
          />
          <div id="social-nickname-error" class="form-text text-danger" role="alert">
            {{ fieldErrors.nickname?.join(' ') }}
          </div>
        </div>

        <fieldset>
          <legend class="form-label">활동 지역 (선택)</legend>
          <RegionSelect v-model="regionCode" />
          <p class="form-text mb-0">지역 랭킹과 나눔에 쓰이고, 나중에 바꿀 수 있어요.</p>
        </fieldset>

        <div>
          <label for="social-household" class="form-label">가구 인원 (선택)</label>
          <select id="social-household" v-model="householdSize" class="form-select">
            <option value="">선택 안 함</option>
            <option v-for="count in 10" :key="count" :value="count">{{ count }}명</option>
          </select>
        </div>

        <!-- 체크박스를 누를 수 있는 칩 모양으로 (Bootstrap .btn-check) -->
        <fieldset>
          <legend class="form-label">선호 요리 (선택, 여러 개 가능)</legend>
          <div class="d-flex flex-wrap gap-2">
            <template v-for="cuisine in CUISINES" :key="cuisine">
              <input
                :id="`social-cuisine-${cuisine}`"
                v-model="preferredCuisines"
                type="checkbox"
                class="btn-check"
                :value="cuisine"
                autocomplete="off"
              />
              <label :for="`social-cuisine-${cuisine}`" class="btn btn-sm btn-choice">
                {{ cuisine }}
              </label>
            </template>
          </div>
        </fieldset>

        <p v-if="errorMessage" class="alert alert-danger small py-2 mb-0" role="alert">
          {{ errorMessage }}
        </p>
        <BaseButton type="submit" size="lg" block :disabled="isSaving">
          {{ isSaving ? '가입하는 중…' : '시작하기' }}
        </BaseButton>
        <p class="small text-body-secondary text-center mb-0">
          이메일로 가입한 계정이 있다면
          <RouterLink :to="{ name: 'login' }" class="fw-bold">이메일로 로그인</RouterLink>해 주세요.
          두 계정은 합쳐지지 않아요.
        </p>
      </div>
    </form>

    <!-- 취소·실패 -->
    <div v-else class="text-center">
      <p class="mb-3" role="alert">{{ errorMessage }}</p>
      <BaseButton :to="{ name: 'login' }">로그인 화면으로</BaseButton>
    </div>
  </section>
</template>

<script setup>
import { nextTick, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { socialLogin, socialSignup } from '@/api/auth'
import fridgeImageUrl from '@/assets/images/fridge-open.webp'
import BaseButton from '@/components/common/BaseButton.vue'
import RegionSelect from '@/components/common/RegionSelect.vue'
import { CUISINES } from '@/utils/cuisines'
import {
  createEntranceVideo,
  isEntranceReady,
  playEntrance,
  waitForEntrance,
} from '@/utils/fridgeEntrance'
import { finishSocialLogin, PROVIDER_NAMES } from '@/utils/socialLogin'

const route = useRoute()
const router = useRouter()
const { provider } = route.params

const isChecking = ref(true)
const errorMessage = ref('')
let target = { name: 'fridge' } // 로그인한 뒤 갈 화면

// 냉장고로 들어가는 효과 (내 재료 화면으로 갈 때만)
const picture = ref(null)
const image = ref(null)
let video = null

// 가입 (처음 온 사람만)
const signupToken = ref(null)
const nickname = ref('')
const regionCode = ref('')
const householdSize = ref('')
const preferredCuisines = ref([])
const fieldErrors = ref({})
const isSaving = ref(false)

check()

// 돌아온 주소 확인 → 로그인
async function check() {
  const { code, state } = route.query
  const started = finishSocialLogin(provider, state)
  try {
    if (!started) throw new Error('로그인 요청을 확인하지 못했어요. 다시 로그인해 주세요.')
    if (!code) throw new Error('로그인을 취소했어요.') // 동의하지 않고 돌아오면 code 대신 error가 옴
    if (started.redirect) target = started.redirect
    if (router.resolve(target).name === 'fridge') video = createEntranceVideo()

    signupToken.value = await socialLogin(provider, code, state)
    if (signupToken.value === null) await enter()
    else isChecking.value = false
  } catch (error) {
    errorMessage.value = error.message
    isChecking.value = false
  }
}

// 로그인이 끝나면 이동
async function enter() {
  isChecking.value = true // 가입 칸에서 온 경우 냉장고 그림으로 바꿈
  await Promise.all([nextTick(), waitForEntrance(video)])
  if (isEntranceReady(video)) {
    playEntrance(video, picture.value, image.value, () => router.replace(target))
  } else {
    router.replace(target)
  }
}

async function submit() {
  errorMessage.value = ''
  fieldErrors.value = {}
  isSaving.value = true
  try {
    await socialSignup({
      signup_token: signupToken.value,
      nickname: nickname.value,
      region_code: regionCode.value || null,
      household_size: householdSize.value || null,
      preferred_cuisines: preferredCuisines.value,
    })
    await enter()
  } catch (error) {
    fieldErrors.value = error.fields ?? {}
    // 가입 시간이 지났거나 이미 가입한 경우: 처음부터 다시 로그인
    if (error.status === 409) signupToken.value = null
    if (!fieldErrors.value.nickname) errorMessage.value = error.message
  } finally {
    isSaving.value = false
  }
}
</script>

<style scoped>
.checking {
  display: grid;
  min-height: 100vh;
  align-content: center;
  justify-items: center;
  gap: 16px;
  overflow: hidden;
  background: var(--color-primary-soft);
}

/* 그림 비율(가로 3 : 세로 4)을 지키면서 화면 안에 맞춤 */
.checking img {
  width: min(80%, 480px, 60vh);
  height: auto;
}

.callback-card {
  max-width: 440px;
}
</style>
