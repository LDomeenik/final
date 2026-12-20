<!--
  마이페이지 화면입니다.
  TODO(AUTH-05): 실제 화면 구현
-->
<template>
  <section>
    <h1>마이페이지</h1>
    <p>AUTH-05에서 구현할 화면이에요.</p>

    <!-- TODO(AUTH-03): 설정 화면이 생기면 그쪽으로 옮김 -->
    <BaseButton variant="outline" @click="onLogout">로그아웃</BaseButton>
  </section>
</template>

<script setup>
import { useRouter } from 'vue-router'

import { logout } from '@/api/auth'
import BaseButton from '@/components/common/BaseButton.vue'

const router = useRouter()

async function onLogout() {
  try {
    await logout()
  } finally {
    // 서버 요청이 실패해도 토큰은 이미 지워졌으므로 레시피 화면으로 (비회원도 볼 수 있는 화면)
    router.push({ name: 'recipes' })
  }
}
</script>