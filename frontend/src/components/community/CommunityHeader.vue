<!--
  커뮤니티 화면 위쪽의 제목·글쓰기 버튼과 탭입니다. (COM-01·05·10)
  피드(전체 글·팔로잉), 나눔 목록, 채팅 목록에서 같이 사용합니다.
-->
<template>
  <div>
    <div class="d-flex align-items-center justify-content-between mb-3">
      <h1 class="h4 fw-bolder mb-0">커뮤니티</h1>
      <BaseButton size="sm" :to="writeLink">글쓰기</BaseButton>
    </div>

    <ul class="nav nav-underline scroll-row mb-3" aria-label="게시판">
      <li v-for="tab in tabs" :key="tab.label" class="nav-item">
        <RouterLink
          :to="tab.to"
          :class="['nav-link', { active: tab.isActive }]"
          :aria-current="tab.isActive ? 'page' : undefined"
        >
          {{ tab.label }}
        </RouterLink>
      </li>
    </ul>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'

import BaseButton from '@/components/common/BaseButton.vue'

defineProps({
  // 글쓰기 버튼을 누르면 갈 화면
  writeLink: { type: Object, required: true },
})

const route = useRoute()

// 전체 글과 팔로잉은 같은 화면에서 주소의 scope로 구분 (고른 글 종류는 그대로 둠)
const tabs = computed(() => {
  const isFeed = route.name === 'community'
  const type = isFeed ? route.query.type : undefined
  const isFollowing = route.query.scope === 'following'
  return [
    {
      label: '전체 글',
      to: { name: 'community', query: { type } },
      isActive: isFeed && !isFollowing,
    },
    {
      label: '팔로잉',
      to: { name: 'community', query: { type, scope: 'following' } },
      isActive: isFeed && isFollowing,
    },
    { label: '나눔·교환', to: { name: 'share' }, isActive: route.name === 'share' },
    { label: '채팅', to: { name: 'chats' }, isActive: route.name === 'chats' },
  ]
})
</script>
