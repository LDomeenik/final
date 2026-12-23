<!--
  구글·카카오·네이버로 시작하기 버튼입니다. (AUTH-06, 로그인·회원가입 화면에서 사용)
  서버에 키가 있는 서비스만 보이고, 하나도 없으면 아무것도 그리지 않습니다.
  사용: <SocialLoginButtons :redirect="route.query.redirect" />
-->
<template>
  <div v-if="providers.length > 0" class="mt-4">
    <p class="divider small text-body-secondary">간편하게 시작하기</p>
    <div class="d-grid gap-2">
      <button
        v-for="row in providers"
        :key="row.provider"
        type="button"
        :class="['btn social-button', row.provider]"
        :disabled="isLeaving"
        @click="start(row)"
      >
        <img v-if="ICONS[row.provider]" :src="ICONS[row.provider]" alt="" />
        {{ PROVIDER_NAMES[row.provider] }}로 계속하기
      </button>
    </div>
  </div>
</template>

<script setup>
import kakaoIcon from 'bootstrap-icons/icons/chat-fill.svg'
import googleIcon from 'bootstrap-icons/icons/google.svg'
import { onBeforeUnmount, onMounted, ref } from 'vue'

import { fetchSocialProviders } from '@/api/auth'
import { PROVIDER_NAMES, startSocialLogin } from '@/utils/socialLogin'

const props = defineProps({
  // 로그인한 뒤 갈 주소 (없으면 내 재료)
  redirect: { type: String, default: undefined },
})

const emit = defineEmits(['ready']) // 버튼을 보여 줄지 정해짐 (자리가 더 바뀌지 않음)

const ICONS = { google: googleIcon, kakao: kakaoIcon }

const providers = ref([]) // [{ provider, authorize_url }]
const isLeaving = ref(false) // 로그인 화면으로 이동하는 중

load()

async function load() {
  try {
    providers.value = await fetchSocialProviders()
  } catch {
    // 이메일 로그인은 그대로 쓸 수 있으므로 버튼만 보여 주지 않음
  }
  emit('ready')
}

function start(row) {
  isLeaving.value = true
  startSocialLogin(row, props.redirect)
}

// 로그인 화면에서 뒤로 가기로 돌아오면 버튼을 다시 누를 수 있게 (브라우저가 화면을 그대로 되살린 경우)
function onPageShow() {
  isLeaving.value = false
}
onMounted(() => window.addEventListener('pageshow', onPageShow))
onBeforeUnmount(() => window.removeEventListener('pageshow', onPageShow))
</script>

<style scoped>
/* 글자 양옆에 선 */
.divider {
  display: flex;
  align-items: center;
  gap: 12px;
}

.divider::before,
.divider::after {
  flex: 1;
  height: 1px;
  background: var(--color-border);
  content: '';
}

.social-button {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
}

.social-button img {
  width: 18px;
}

/* 서비스마다 정해진 바탕색 */
.social-button.google,
.social-button.google:hover {
  border-color: var(--color-border-strong);
  background: #fff;
  color: #1f1f1f;
}

.social-button.kakao,
.social-button.kakao:hover {
  background: #fee500;
  color: #191919;
}

.social-button.naver,
.social-button.naver:hover {
  background: #03c75a;
  color: #fff;
}
</style>
