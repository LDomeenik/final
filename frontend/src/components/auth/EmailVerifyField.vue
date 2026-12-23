<!--
  이메일 입력과 인증입니다. (AUTH-01 회원가입, AUTH-07 비밀번호 찾기)
  번호 받기 → 메일로 온 6자리 입력 → 확인을 마치면 token에 인증 토큰이 들어갑니다.
  이메일을 고치면 인증도 처음부터 다시 합니다.
-->
<template>
  <div>
    <label :for="`${purpose}-email`" class="form-label">이메일</label>
    <div class="input-group">
      <input
        :id="`${purpose}-email`"
        ref="emailInput"
        v-model="email"
        type="email"
        autocomplete="email"
        maxlength="254"
        required
        class="form-control"
        :aria-describedby="`${purpose}-email-hint`"
        @input="reset"
        @blur="checkDuplicate"
      />
      <button
        type="button"
        class="btn btn-outline-primary px-3"
        :disabled="sending || waitSeconds > 0 || Boolean(token)"
        @click="send"
      >
        {{ sendLabel }}
      </button>
    </div>

    <!-- 메일을 보낸 뒤에만 보이는 인증번호 칸 (Enter를 누르면 저장 대신 번호를 확인) -->
    <div v-if="sent && !token" class="input-group mt-2">
      <input
        :id="`${purpose}-email-code`"
        ref="codeInput"
        v-model="code"
        type="text"
        inputmode="numeric"
        autocomplete="one-time-code"
        maxlength="6"
        placeholder="인증번호 6자리"
        aria-label="인증번호 6자리"
        :aria-describedby="`${purpose}-email-hint`"
        class="form-control"
        @keydown.enter.prevent="verify"
      />
      <button
        type="button"
        class="btn btn-primary"
        :disabled="verifying || code.trim().length !== 6"
        @click="verify"
      >
        확인
      </button>
    </div>

    <div
      :id="`${purpose}-email-hint`"
      :class="['form-text hint', hint.ok ? 'text-success' : 'text-danger']"
      role="status"
    >
      {{ hint.text }}
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onUnmounted, ref } from 'vue'

import { checkEmail, sendEmailCode, sendResetCode, verifyEmailCode } from '@/api/auth'

const email = defineModel('email', { type: String, required: true })
const token = defineModel('token', { type: String, required: true }) // 인증을 마쳤을 때만 값이 있음

const props = defineProps({
  // signup(가입하지 않은 이메일만) | reset(가입한 이메일만)
  purpose: { type: String, default: 'signup' },
  // 저장 버튼을 눌렀을 때 서버가 보낸 이메일 오류
  error: { type: String, default: '' },
})
const emit = defineEmits(['clear-error'])

const emailInput = ref(null)
const codeInput = ref(null)

const code = ref('')
const sent = ref(false) // 지금 이메일로 번호를 보냈는지
const sending = ref(false)
const verifying = ref(false)
const status = ref({ ok: false, text: '' }) // 칸 아래 메시지

// 저장할 때 받은 오류가 있으면 먼저 보여줌
const hint = computed(() => (props.error ? { ok: false, text: props.error } : status.value))

const sendLabel = computed(() => {
  if (token.value) return '인증 완료'
  if (sending.value) return '보내는 중...'
  if (waitSeconds.value > 0) return `재전송 ${waitSeconds.value}초`
  return sent.value ? '재전송' : '번호 받기'
})

// ----- 다시 받기까지 남은 시간 -----
const waitSeconds = ref(0)
let timer = null

function startWaiting(seconds) {
  const endAt = Date.now() + seconds * 1000 // 탭이 뒤에 있으면 타이머가 느려져서 시각으로 계산
  clearInterval(timer)
  waitSeconds.value = seconds
  timer = setInterval(() => {
    waitSeconds.value = Math.max(0, Math.ceil((endAt - Date.now()) / 1000))
    if (waitSeconds.value === 0) clearInterval(timer)
  }, 1000)
}

function stopWaiting() {
  clearInterval(timer)
  waitSeconds.value = 0
}

onUnmounted(stopWaiting)

// ----- 이메일 -----
// 이메일을 고치면 이전 이메일로 한 인증은 버림
function reset() {
  token.value = ''
  code.value = ''
  sent.value = false
  status.value = { ok: false, text: '' }
  stopWaiting()
  emit('clear-error')
}

// 중복 확인 (회원가입에서만, 입력칸을 벗어날 때, 인증을 시작했으면 안내 문구를 덮지 않음)
async function checkDuplicate() {
  const value = email.value
  if (props.purpose !== 'signup' || !value || sent.value || sending.value) return
  try {
    const result = await checkEmail(value)
    if (email.value === value && !sent.value && !sending.value) {
      status.value = { ok: result.available, text: result.message }
    }
  } catch {
    // 확인에 실패해도 인증번호를 보낼 때 서버가 다시 검사하므로 넘어감
  }
}

// ----- 인증번호 -----
async function send() {
  // 비었거나 형식이 틀리면 브라우저의 안내를 보여줌
  if (!emailInput.value.reportValidity()) return

  const value = email.value
  emit('clear-error')
  status.value = { ok: true, text: '' }
  sending.value = true
  try {
    const result = await (props.purpose === 'reset' ? sendResetCode : sendEmailCode)(value)
    if (email.value !== value) return // 기다리는 동안 이메일을 고쳤으면 버림
    sent.value = true
    code.value = ''
    startWaiting(result.resend_after)
    status.value = {
      ok: true,
      text: result.is_console
        ? '개발 모드: 백엔드 터미널에 출력된 인증번호를 입력해 주세요.'
        : `메일로 보낸 번호를 ${result.expires_in / 60}분 안에 입력해 주세요. 안 보이면 스팸함도 확인해 주세요.`,
    }
    await nextTick()
    codeInput.value?.focus()
  } catch (error) {
    if (email.value !== value) return
    status.value = { ok: false, text: error.fields?.email?.join(' ') ?? error.message }
  } finally {
    sending.value = false
  }
}

async function verify() {
  if (verifying.value || code.value.trim().length !== 6) return

  const value = email.value
  emit('clear-error')
  verifying.value = true
  try {
    const verified = await verifyEmailCode(value, code.value.trim())
    if (email.value !== value) return
    token.value = verified
    stopWaiting()
    status.value = { ok: true, text: '이메일을 인증했어요.' }
  } catch (error) {
    if (email.value !== value) return
    status.value = { ok: false, text: error.fields?.code?.join(' ') ?? error.message }
  } finally {
    verifying.value = false
  }
}
</script>

<style scoped>
/* 메시지 자리를 미리 잡아 두어 버튼 위치가 밀리지 않음 */
.hint {
  min-height: 20px;
}
</style>
