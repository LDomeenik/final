<!--
  회원가입 화면입니다. (AUTH-01)
  이메일·닉네임은 입력칸을 벗어날 때 중복을 확인하고,
  가입에 성공하면 로그인된 상태로 홈으로 이동합니다.
-->
<template>
  <section class="signup">
    <form class="card" @submit.prevent="submit">
      <h1 class="title">회원가입</h1>

      <!-- 필수 입력 -->
      <label class="field">
        <span class="label">이메일</span>
        <input
          v-model="form.email"
          type="email"
          autocomplete="email"
          required
          class="input"
          @input="clearMessage('email')"
          @blur="check('email', checkEmail)"
        />
        <span class="hint" :class="{ ok: isAvailable('email') }" role="status">
          {{ message('email') }}
        </span>
      </label>

      <label class="field">
        <span class="label">닉네임 (2~20자)</span>
        <input
          v-model="form.nickname"
          type="text"
          autocomplete="nickname"
          minlength="2"
          maxlength="20"
          required
          class="input"
          @input="clearMessage('nickname')"
          @blur="check('nickname', checkNickname)"
        />
        <span class="hint" :class="{ ok: isAvailable('nickname') }" role="status">
          {{ message('nickname') }}
        </span>
      </label>

      <label class="field">
        <span class="label">비밀번호 (8자 이상)</span>
        <input
          v-model="form.password"
          type="password"
          autocomplete="new-password"
          required
          class="input"
          @input="clearMessage('password')"
        />
        <span class="hint" role="status">{{ message('password') }}</span>
      </label>

      <label class="field">
        <span class="label">비밀번호 확인</span>
        <input
          v-model="form.password_confirm"
          type="password"
          autocomplete="new-password"
          required
          class="input"
          @input="clearMessage('password_confirm')"
        />
        <span class="hint" role="status">{{ message('password_confirm') }}</span>
      </label>

      <!-- 선택 입력 -->
      <fieldset class="field">
        <legend class="label">활동 지역 (선택)</legend>
        <div class="row">
          <select v-model="sidoName" class="input" aria-label="시·도" @change="changeSido">
            <option value="">시·도</option>
            <option v-for="sido in regions" :key="sido.sido_name" :value="sido.sido_name">
              {{ sido.sido_name }}
            </option>
          </select>
          <!-- 시·도를 골랐으면 시·군·구도 골라야 함 -->
          <select
            v-model="form.region_code"
            class="input"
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
        <span class="hint" role="status">{{ message('region_code') }}</span>
      </fieldset>

      <label class="field">
        <span class="label">가구 인원 (선택)</span>
        <select v-model="form.household_size" class="input">
          <option value="">선택 안 함</option>
          <option v-for="count in 10" :key="count" :value="count">{{ count }}명</option>
        </select>
      </label>

      <fieldset class="field">
        <legend class="label">선호 요리 (선택, 여러 개 가능)</legend>
        <div class="row">
          <label v-for="cuisine in CUISINES" :key="cuisine" class="checkbox">
            <input v-model="form.preferred_cuisines" type="checkbox" :value="cuisine" />
            {{ cuisine }}
          </label>
        </div>
      </fieldset>

      <!-- 가입 실패 메시지 (role="alert": 화면 낭독기가 바로 읽어줌) -->
      <p v-if="errorMessage" class="error" role="alert">{{ errorMessage }}</p>

      <BaseButton type="submit" block :disabled="loading">
        {{ loading ? '가입 중...' : '가입하기' }}
      </BaseButton>

      <p class="login">
        이미 회원이신가요?
        <RouterLink :to="{ name: 'login' }">로그인</RouterLink>
      </p>
    </form>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { checkEmail, checkNickname, signup } from '@/api/auth'
import { getRegions } from '@/api/regions'
import BaseButton from '@/components/common/BaseButton.vue'

// 선호 요리 (백엔드 CUISINE_CHOICES와 같은 값)
const CUISINES = ['밥', '국&찌개', '반찬', '일품', '후식']

const router = useRouter()

// 입력값 (이름은 회원가입 API의 필드와 같음)
const form = ref({
  email: '',
  nickname: '',
  password: '',
  password_confirm: '',
  region_code: '',
  household_size: '',
  preferred_cuisines: [],
})

const checks = ref({}) // 중복 확인 결과 { email: { available, message }, nickname: ... }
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
// TODO(REC-07): 시작 화면에서 고른 재료가 있으면 가입 직후 냉장고에 넣을지 안내
async function submit() {
  errorMessage.value = ''
  fieldErrors.value = {}
  loading.value = true
  try {
    await signup({
      ...form.value,
      // 고르지 않은 선택 항목은 빈 글자 대신 null로 보냄
      region_code: form.value.region_code || null,
      household_size: form.value.household_size || null,
    })
    router.push({ name: 'home' })
  } catch (error) {
    fieldErrors.value = error.fields ?? {}
    // 특정 칸의 오류가 아니면 그 문구를, 아니면 공통 문구를 보여줌
    errorMessage.value = fieldErrors.value.non_field_errors?.join(' ') ?? error.message
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
/* 화면 가운데에 카드 하나 */
.signup {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
}

.card {
  width: 100%;
  max-width: 480px;
  padding: 40px 32px;
  border-radius: var(--radius-xl);
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  display: flex;
  flex-direction: column;
  gap: 12px;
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
  /* fieldset의 기본 테두리·여백 제거 */
  min-width: 0;
  margin: 0;
  padding: 0;
  border: 0;
}

.label {
  padding: 0;
  font-size: 14px;
  font-weight: 700;
  color: var(--color-text-sub);
}

.input {
  width: 100%;
  height: 46px; /* 버튼과 같은 높이 */
  padding: 0 14px;
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  font-size: 15px;
}

.input:focus {
  outline: 2px solid var(--color-primary);
  outline-offset: -1px;
}

.input:disabled {
  background: var(--color-surface-muted);
}

/* 가로로 나란히 (지역 선택, 선호 요리) */
.row {
  display: flex;
  gap: 12px;
  margin-top: 6px;
}

.checkbox {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 14px;
}

/* 칸 아래 메시지: 자리를 미리 잡아 두어 메시지가 떠도 버튼 위치가 밀리지 않음 */
.hint {
  min-height: 20px;
  font-size: 13px;
  line-height: 20px;
  color: var(--color-warning-text);
}

.hint.ok {
  color: var(--color-primary);
}

.error {
  padding: 10px 14px;
  border-radius: var(--radius-md);
  background: var(--color-warning-soft);
  color: var(--color-warning-text);
  font-size: 14px;
}

.login {
  font-size: 14px;
  color: var(--color-text-muted);
  text-align: center;
}
</style>
