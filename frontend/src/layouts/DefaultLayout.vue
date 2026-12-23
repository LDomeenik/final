<!--
  상단 메뉴가 있는 화면들의 공통 틀입니다. (상단 메뉴 + 가운데 정렬된 본문 + 맨 위로 버튼 + 휴대폰 하단 탭)
  레시피·내 재료·커뮤니티·랭킹·알림·마이페이지에서 사용합니다.
-->

<template>
  <div class="layout">
    <AppHeader />
    <!-- 주소에 맞는 화면이 이 자리에 들어옴 -->
    <main class="content">
      <RouterView />
    </main>
    <ScrollTopButton />
    <BottomTabs />
  </div>
</template>

<script setup>
import AppHeader from '@/components/layout/AppHeader.vue'
import BottomTabs from '@/components/layout/BottomTabs.vue'
import ScrollTopButton from '@/components/layout/ScrollTopButton.vue'
</script>

<style scoped>
.layout {
  min-height: 100vh;
}

/* 본문 영역 */
.content {
  max-width: var(--content-max-width); /* 본문 최대 너비 */
  margin: 0 auto;
  padding: 36px var(--content-padding-x) 64px; /* 위, 좌우, 아래 여백 */
}

/* 휴대폰 너비: 마지막 내용이 하단 탭에 가리지 않게 */
@media (max-width: 767.98px) {
  .content {
    padding-top: 20px;
    padding-bottom: calc(var(--tabbar-height) + 32px);
  }
}
</style>
