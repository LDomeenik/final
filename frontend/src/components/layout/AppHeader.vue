<!--
  화면 맨 위 상단 메뉴입니다. (로고 · 주요 메뉴 · 알림 종 · 마이페이지)
  메뉴를 추가하거나 순서를 바꾸려면 script의 menus 배열을 고칩니다.
-->

<template>
  <header class="header">
    <div class="header-inner">
      <!-- 로고: 누르면 홈으로 -->
      <RouterLink to="/home" class="logo">
        <span class="logo-icon">
          <svg
            width="17"
            height="17"
            viewBox="0 0 24 24"
            fill="none"
            stroke="#fff"
            stroke-width="2.2"
            stroke-linecap="round"
            aria-hidden="true"
          >
            <rect x="5" y="2" width="14" height="20" rx="3" />
            <path d="M5 10h14M9 6v1M9 13v3" />
          </svg>
        </span>
        <span class="logo-text">냉장고 레시피</span>
      </RouterLink>

      <!-- 주요 메뉴 -->
      <nav class="menu" aria-label="주요 메뉴">
        <RouterLink v-for="menu in menus" :key="menu.to" :to="menu.to" class="menu-item">
          {{ menu.label }}
        </RouterLink>
      </nav>

      <!-- 알림 종 + 프로필 -->
      <div class="actions">
        <RouterLink to="/notifications" class="bell" :aria-label="`알림 ${unreadCount}개`">
          <svg
            width="23"
            height="23"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="1.8"
            stroke-linecap="round"
            aria-hidden="true"
          >
            <path d="M6 9a6 6 0 0 1 12 0c0 6 2.5 7.5 2.5 7.5h-17S6 15 6 9M10 20a2 2 0 0 0 4 0" />
          </svg>
          <!-- 안 읽은 알림이 있을 때만 숫자 표시 -->
          <span v-if="unreadCount > 0" class="bell-badge">{{ unreadCount }}</span>
        </RouterLink>
        <RouterLink to="/mypage" class="profile" aria-label="마이페이지">
          {{ profileInitial }}
        </RouterLink>
      </div>
    </div>
  </header>
</template>

<script setup>
import { computed, onMounted } from 'vue'

import { loadMe } from '@/api/auth'
import { getRefresh } from '@/api/token'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
// 상단 메뉴 (주소는 router/index.js와 맞춰야 함)
const menus = [
  { label: '홈', to: '/home' },
  { label: '냉장고', to: '/fridge' },
  { label: '레시피', to: '/recipes' },
  { label: '커뮤니티', to: '/community' },
  { label: '리포트', to: '/report' },
]

// TODO(NOTI-02): 안 읽은 알림 수를 API 값으로 연결
const unreadCount = 0

// 프로필 원에 보여줄 닉네임 첫 글자 (사용자 정보가 없으면 빈칸)
const profileInitial = computed(() => {
  if (!auth.user) return ''
  return Array.from(auth.user.nickname)[0] // 이모지도 깨지지 않게 글자 단위로 나눔
})

// 새로고침하면 스토어가 비므로, 로그인 상태(refresh 있음)면 사용자 정보를 다시 받아 옴
onMounted(async () => {
  if (auth.user || !getRefresh()) return

  try {
    await loadMe()
  } catch {
    // 401은 api/client.js가 처리하고, 그 밖의 실패는 빈칸으로 둠
  }
})
</script>

<style scoped>
/* 상단 메뉴 띠 */
.header {
  background: var(--color-surface); /* 배경색 */
  border-bottom: 1px solid var(--color-border); /* 아래 구분선 */
}

/* 가운데 정렬 영역: 로고 | 메뉴 | 알림·프로필 */
.header-inner {
  max-width: var(--content-max-width);
  height: var(--header-height); /* 메뉴 높이 */
  margin: 0 auto;
  padding: 0 var(--content-padding-x);
  display: flex;
  align-items: center;
  gap: 40px; /* 묶음 사이 간격 */
}

/* 로고 */
.logo {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--color-text);
}

.logo-icon {
  width: 32px;
  height: 32px;
  border-radius: 10px;
  background: var(--color-primary); /* 로고 배경색 */
  display: flex;
  align-items: center;
  justify-content: center;
}

.logo-text {
  font-size: 18px;
  font-weight: 800;
}

/* 주요 메뉴: 남는 공간을 차지해서 알림·프로필을 오른쪽 끝으로 밀어냄 */
.menu {
  flex: 1;
  display: flex;
  gap: 4px;
}

.menu-item {
  padding: 10px 14px;
  border-radius: 10px;
  color: var(--color-text-sub); /* 선택 안 된 메뉴 글자 */
  font-size: 15px;
  font-weight: 500;
}

/* 현재 페이지 메뉴 (RouterLink가 클래스를 자동으로 붙임) */
.menu-item.router-link-active {
  background: var(--color-primary-soft); /* 선택된 메뉴 배경 */
  color: var(--color-primary-dark); /* 선택된 메뉴 글자 */
  font-weight: 800;
}

/* 알림 종 + 프로필 */
.actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.bell {
  position: relative; /* 숫자 배지를 겹치기 위한 기준 */
  width: 44px;
  height: 44px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--color-text); /* 종 아이콘 색 */
}

/* 안 읽은 알림 숫자 */
.bell-badge {
  position: absolute;
  top: 7px;
  right: 6px;
  min-width: 17px;
  height: 17px;
  padding: 0 4px;
  border-radius: 9px;
  background: var(--color-warning); /* 배지 배경 */
  color: #fff;
  font-size: 11px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
}

/* 프로필 원 */
.profile {
  width: 38px;
  height: 38px;
  border-radius: 50%;
  background: var(--color-avatar-bg); /* 프로필 배경 */
  color: var(--color-primary-dark);
  font-size: 13px;
  font-weight: 800;
  display: flex;
  align-items: center;
  justify-content: center;
}
</style>
