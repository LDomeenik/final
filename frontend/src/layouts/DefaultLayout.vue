<!--
  상단 메뉴가 있는 화면들의 공통 틀입니다. (상단 메뉴 + 가운데 정렬된 본문)
  홈·냉장고·레시피·커뮤니티·리포트·알림·마이페이지에서 사용합니다.
-->

<template>
  <div class="layout">
    <AppHeader />
    <!-- 주소에 맞는 화면이 이 자리에 들어옴 -->
    <main class="content">
      <RouterView />
    </main>
  </div>
</template>

<script setup>
import AppHeader from '@/components/layout/AppHeader.vue'
</script>

<style scoped>
.layout {
  min-height: 100vh;
}

/* 본문 영역 */
.content {
  max-width: var(--content-max-width); /* 본문 최대 너비 */
  margin: 0 auto;
  padding: 32px var(--content-padding-x); /* 위아래, 좌우 여백 */
}
</style>
