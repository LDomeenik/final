<!--
  커뮤니티의 제목·글쓰기 버튼과 탭입니다. (COM-01·05·10)
  넓은 화면에서는 왼쪽 메뉴로, 좁은 화면에서는 위쪽 탭으로 보입니다. 탭 아래에 넣을 내용은 slot으로 받습니다.
  피드(전체 글·팔로잉), 나눔 목록, 채팅 목록에서 같이 사용합니다.
-->
<template>
  <div class="menu">
    <div class="menu-head">
      <h1 class="h4 fw-bolder mb-0">커뮤니티</h1>
      <BaseButton size="sm" :to="writeLink">글쓰기</BaseButton>
    </div>

    <ul class="tabs nav nav-underline scroll-row mb-3" aria-label="게시판">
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

    <slot />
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

<style scoped>
.menu-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
}

/* 넓은 화면: 피드를 내려도 따라오는 왼쪽 메뉴 */
@media (min-width: 992px) {
  .menu {
    position: sticky;
    top: calc(var(--header-height) + 37px); /* 처음 놓인 자리와 같은 높이 */
    align-self: start;
  }

  .menu-head {
    flex-direction: column;
    align-items: stretch;
    gap: 20px;
  }

  .tabs {
    flex-direction: column;
    gap: 4px;
    margin: 0 0 24px !important;
    padding: 0;
  }

  .tabs .nav-link {
    padding: 10px 14px;
    border: 0;
    border-radius: var(--radius-md);
  }

  .tabs .nav-link:hover,
  .tabs .nav-link.active {
    background: var(--color-surface-muted);
  }
}
</style>
