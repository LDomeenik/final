<!--
  다른 사용자의 프로필 화면입니다. (AUTH-05, 로그인 필요)
-->
<template>
  <section class="profile-page mx-auto">
    <UserProfile :key="route.params.id" :user-id="Number(route.params.id)" />
  </section>
</template>

<script setup>
import { useRoute } from 'vue-router'

import UserProfile from '@/components/profile/UserProfile.vue'

const route = useRoute()
</script>

<style scoped>
.profile-page {
  max-width: 640px;
}
</style>
