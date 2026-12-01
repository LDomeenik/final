<!--
  상단 메뉴가 없는 화면들의 공통 틀입니다.
  시작 화면·로그인·회원가입에서 사용하며, 여백·정렬은 각 화면에서 직접 정합니다.
-->
<template>
  <!-- 주소에 맞는 화면이 이 자리에 들어옴 -->
  <main class="layout">
    <RouterView />
  </main>
</template>

<style scoped>
.layout {
  min-height: 100vh;
}
</style>
