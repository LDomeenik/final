<!--
  회원가입 화면입니다. (AUTH-01)
  이메일은 메일로 받은 번호로 인증하고, 닉네임은 입력칸을 벗어날 때 중복을 확인합니다.
  가입에 성공하면 로그인된 상태로 내 재료 화면으로 이동합니다.
-->
<template>
  <!-- 화면 가운데에 카드 하나 -->
  <section class="min-vh-100 d-flex align-items-center justify-content-center p-4">
    <form class="card w-100 signup-card" @submit.prevent="submit">
      <div class="card-body d-flex flex-column gap-2 px-4 py-5">
        <h1 class="fs-4 fw-bolder text-center mb-3">회원가입</h1>

        <!-- 필수 입력 -->
        <EmailVerifyField
          v-model:email="form.email"
          v-model:token="form.email_token"
          :error="message('email')"
          @clear-error="clearMessage('email')"
        />

        <div>
          <label for="signup-nickname" class="form-label">닉네임 (2~20자)</label>
          <input
            id="signup-nickname"
            v-model="form.nickname"
            type="text"
            autocomplete="nickname"
            minlength="2"
            maxlength="20"
            required
            class="form-control"
            @input="clearMessage('nickname')"
            @blur="check('nickname', checkNickname)"
          />
          <div :class="['form-text hint', hintColor('nickname')]" role="status">
            {{ message('nickname') }}
          </div>
        </div>

        <div>
          <label for="signup-password" class="form-label">비밀번호 (8자 이상)</label>
          <input
            id="signup-password"
            v-model="form.password"
            type="password"
            autocomplete="new-password"
            required
            class="form-control"
            @input="clearMessage('password')"
          />
          <div class="form-text hint text-danger" role="status">{{ message('password') }}</div>
        </div>

        <div>
          <label for="signup-password-confirm" class="form-label">비밀번호 확인</label>
          <input
            id="signup-password-confirm"
            v-model="form.password_confirm"
            type="password"
            autocomplete="new-password"
            required
            class="form-control"
            @input="clearMessage('password_confirm')"
          />
          <div class="form-text hint text-danger" role="status">
            {{ message('password_confirm') }}
          </div>
        </div>

        <!-- 선택 입력 -->
        <fieldset>
          <legend class="form-label">활동 지역 (선택)</legend>
          <div class="row g-2">
            <div class="col">
              <select
                v-model="sidoName"
                class="form-select"
                aria-label="시·도"
                @change="changeSido"
              >
                <option value="">시·도</option>
                <option v-for="sido in regions" :key="sido.sido_name" :value="sido.sido_name">
                  {{ sido.sido_name }}
                </option>
              </select>
            </div>
            <div class="col">
              <!-- 시·도를 골랐으면 시·군·구도 골라야 함 -->
              <select
                v-model="form.region_code"
                class="form-select"
                aria-label="시·군·구"
                :disabled="!sidoName"
                :required="sidoName !== ''"
              >
                <option value="">시·군·구</option>
                <option
                  v-for="sigungu in sigunguList"
                  :key="sigungu.region_code"
                  :value="sigungu.region_code"
                >
                  {{ sigungu.sigungu_name }}
                </option>
              </select>
            </div>
          </div>
          <div class="form-text hint text-danger" role="status">{{ message('region_code') }}</div>
        </fieldset>

        <div>
          <label for="signup-household" class="form-label">가구 인원 (선택)</label>
          <select id="signup-household" v-model="form.household_size" class="form-select">
            <option value="">선택 안 함</option>
            <option v-for="count in 10" :key="count" :value="count">{{ count }}명</option>
          </select>
        </div>

        <!-- 선호 요리: 체크박스를 누를 수 있는 칩 모양으로 (Bootstrap .btn-check) -->
        <fieldset class="mt-3">
          <legend class="form-label">선호 요리 (선택, 여러 개 가능)</legend>
          <div class="d-flex flex-wrap gap-2">
            <template v-for="cuisine in CUISINES" :key="cuisine">
              <input
                :id="`cuisine-${cuisine}`"
                v-model="form.preferred_cuisines"
                type="checkbox"
                class="btn-check"
                :value="cuisine"
                autocomplete="off"
              />
              <label
                :for="`cuisine-${cuisine}`"
                class="btn btn-sm btn-outline-primary rounded-pill"
              >
                {{ cuisine }}
              </label>
            </template>
          </div>
        </fieldset>

        <!-- 가입 실패 메시지 (role="alert": 화면 낭독기가 바로 읽어줌) -->
        <p v-if="errorMessage" class="alert alert-danger small py-2 mt-3 mb-0" role="alert">
          {{ errorMessage }}
        </p>

        <BaseButton type="submit" block :disabled="loading" class="mt-3">
          {{ loading ? '가입 중...' : '가입하기' }}
        </BaseButton>

        <SocialLoginButtons />

        <p class="small text-body-secondary text-center mt-2 mb-0">
          이미 회원이신가요?
          <RouterLink :to="{ name: 'login' }">로그인</RouterLink>
        </p>
      </div>
    </form>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { checkNickname, signup } from '@/api/auth'
import { getRegions } from '@/api/regions'
import EmailVerifyField from '@/components/auth/EmailVerifyField.vue'
import SocialLoginButtons from '@/components/auth/SocialLoginButtons.vue'
import BaseButton from '@/components/common/BaseButton.vue'

import { CUISINES } from '@/utils/cuisines'

const router = useRouter()

// 입력값 (이름은 회원가입 API의 필드와 같음)
const form = ref({
  email: '',
  email_token: '', // 이메일 인증을 마치면 받는 값
  nickname: '',
  password: '',
  password_confirm: '',
  region_code: '',
  household_size: '',
  preferred_cuisines: [],
})

const checks = ref({}) // 중복 확인 결과 { nickname: { available, message } }
const fieldErrors = ref({}) // 서버가 보낸 칸별 오류 { email: ['...'], password: ['...'] }
const errorMessage = ref('') // 버튼 위에 보여줄 전체 오류
const loading = ref(false) // 요청 중에는 버튼을 막아 두 번 눌리지 않게 함

// ----- 지역 2단계 선택 -----
const regions = ref([])
const sidoName = ref('')

// 고른 시·도의 시·군·구 목록
const sigunguList = computed(() => {
  for (const sido of regions.value) {
    if (sido.sido_name === sidoName.value) {
      return sido.sigungu
    }
  }
  return []
})

// 시·도를 바꾸면 이전에 고른 시·군·구는 비움
function changeSido() {
  form.value.region_code = ''
}

onMounted(async () => {
  try {
    regions.value = await getRegions()
  } catch {
    fieldErrors.value.region_code = ['지역 목록을 불러오지 못했어요. 지역 없이도 가입할 수 있어요.']
  }
})

// ----- 칸 아래 메시지 -----
// 서버 오류가 있으면 먼저, 없으면 중복 확인 결과를 보여줌
function message(name) {
  if (fieldErrors.value[name]) {
    return fieldErrors.value[name].join(' ')
  }
  return checks.value[name]?.message ?? ''
}

// 사용할 수 있는 값이면 초록색으로 표시
function isAvailable(name) {
  return !fieldErrors.value[name] && checks.value[name]?.available
}

// 칸 아래 메시지 색: 사용 가능하면 초록, 아니면 오렌지 (Bootstrap 글자색 클래스)
function hintColor(name) {
  return isAvailable(name) ? 'text-success' : 'text-danger'
}

// 값을 고치는 중에는 이전 메시지를 지움
function clearMessage(name) {
  delete fieldErrors.value[name]
  delete checks.value[name]
}

// 중복 확인 (입력칸을 벗어날 때)
async function check(name, request) {
  const value = form.value[name]
  if (!value) return

  try {
    const result = await request(value)
    // 응답을 기다리는 동안 값이 바뀌었으면 이전 결과는 버림
    if (form.value[name] === value) {
      checks.value[name] = result
    }
  } catch {
    // 확인에 실패해도 가입할 때 서버가 다시 검사하므로 넘어감
  }
}

// ----- 가입 -----
async function submit() {
  errorMessage.value = ''
  fieldErrors.value = {}
  if (!form.value.email_token) {
    fieldErrors.value = { email: ['이메일 인증을 해 주세요.'] }
    errorMessage.value = '이메일 인증을 마치면 가입할 수 있어요.'
    return
  }
  loading.value = true
  try {
    await signup({
      ...form.value,
      // 고르지 않은 선택 항목은 빈 글자 대신 null로 보냄
      region_code: form.value.region_code || null,
      household_size: form.value.household_size || null,
    })
    router.push({ name: 'fridge' })
  } catch (error) {
    fieldErrors.value = error.fields ?? {}
    // 인증한 지 30분이 지났거나 그사이 가입된 이메일이면 인증부터 다시
    if (fieldErrors.value.email) form.value.email_token = ''
    // 특정 칸의 오류가 아니면 그 문구를, 아니면 공통 문구를 보여줌
    errorMessage.value = fieldErrors.value.non_field_errors?.join(' ') ?? error.message
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
/* 카드 너비 (Bootstrap에 480px 유틸리티가 없어서 여기서 정함) */
.signup-card {
  max-width: 480px;
}

/* 칸 아래 메시지: 자리를 미리 잡아 두어 메시지가 떠도 버튼 위치가 밀리지 않음 */
.hint {
  min-height: 20px;
}
</style>
