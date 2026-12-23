<!--
  없는 주소로 들어왔을 때 보여 주는 화면입니다. (비회원도 볼 수 있음)
  상단 메뉴가 함께 보이고, 바로 갈 수 있는 버튼을 둡니다.
-->
<template>
  <section class="text-center py-5">
    <p class="display-3 fw-bolder text-primary mb-2" aria-hidden="true">404</p>
    <h1 class="h4 fw-bolder mb-2">페이지를 찾을 수 없어요</h1>
    <p class="text-body-secondary mb-4">주소가 잘못됐거나, 없어진 페이지예요.</p>
    <div class="d-flex justify-content-center gap-2">
      <BaseButton :to="{ name: 'recipes' }">레시피 보기</BaseButton>
      <BaseButton v-if="canGoBack" variant="outline" @click="router.back()">이전 화면</BaseButton>
    </div>
  </section>
</template>

<script setup>
import { useRouter } from 'vue-router'

import BaseButton from '@/components/common/BaseButton.vue'

const router = useRouter()

// 주소를 직접 입력해 들어왔으면 서비스 안에서 돌아갈 화면이 없음 (back은 vue-router가 넣어 줌)
const canGoBack = Boolean(window.history.state?.back)
</script>
