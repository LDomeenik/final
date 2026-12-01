<!--
  앱의 최상위 화면입니다.
  주소에 맞는 레이아웃과 화면을 router/index.js 설정대로 보여주고,
  모든 화면에서 쓰는 토스트를 한 번만 넣어 둡니다.
-->
<template>
  <RouterView />
  <AppToast />
</template>

<script setup>
import AppToast from '@/components/common/AppToast.vue'
</script>
