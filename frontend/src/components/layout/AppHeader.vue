<!--
  화면 맨 위 상단 메뉴입니다. (로고 · 주요 메뉴 · 알림 종 · 마이페이지)
  메뉴를 추가하거나 순서를 바꾸려면 script의 menus 배열을 고칩니다.
  비회원에게는 알림·마이페이지 대신 로그인·회원가입 버튼을 보여 줍니다.
-->

<template>
  <header class="bg-white border-bottom">
    <div class="header-inner d-flex align-items-center gap-5 mx-auto">
      <!-- 로고: 누르면 레시피 화면으로 -->
      <RouterLink :to="{ name: 'recipes' }" class="d-flex align-items-center gap-2 text-body">
        <span class="logo-icon d-flex align-items-center justify-content-center bg-primary">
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
        <span class="fs-5 fw-bolder">냉장고 레시피</span>
      </RouterLink>

      <!-- 주요 메뉴: 남는 공간을 차지해서 오른쪽 묶음을 끝으로 밀어냄 (Bootstrap .nav-pills) -->
      <nav class="nav nav-pills flex-grow-1 gap-1" aria-label="주요 메뉴">
        <RouterLink
          v-for="menu in menus"
          :key="menu.to"
          :to="menu.to"
          :class="['nav-link', { active: isMenuActive(menu.to) }]"
        >
          {{ menu.label }}
        </RouterLink>
      </nav>

      <!-- 로그인: 알림 종 + 프로필 -->
      <div v-if="isLoggedIn" class="d-flex align-items-center gap-2">
        <RouterLink
          to="/notifications"
          class="bell position-relative d-flex align-items-center justify-content-center text-body"
          :aria-label="`안 읽은 알림 ${unreadCount}개`"
        >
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
          <span
            v-if="unreadCount > 0"
            class="bell-badge position-absolute d-flex align-items-center justify-content-center rounded-pill bg-danger text-white fw-bold"
          >
            {{ unreadCount > 99 ? '99+' : unreadCount }}
          </span>
        </RouterLink>
        <RouterLink
          to="/mypage"
          class="profile d-flex align-items-center justify-content-center rounded-circle fw-bolder"
          aria-label="마이페이지"
        >
          {{ profileInitial }}
        </RouterLink>
      </div>

      <!-- 비회원: 로그인(보던 화면으로 돌아오게, 레시피 목록에서는 내 재료 화면으로) + 회원가입 -->
      <div v-else class="d-flex align-items-center gap-2">
        <RouterLink
          :to="{
            name: 'login',
            query: route.name === 'recipes' ? {} : { redirect: route.fullPath },
          }"
          class="btn btn-sm btn-white"
        >
          로그인
        </RouterLink>
        <RouterLink :to="{ name: 'signup' }" class="btn btn-sm btn-primary">회원가입</RouterLink>
      </div>
    </div>
  </header>
</template>

<script setup>
import { storeToRefs } from 'pinia'
import { computed, onBeforeUnmount, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'

import { loadMe } from '@/api/auth'
import { getRefresh } from '@/api/token'
import { useAuthStore } from '@/stores/auth'
import { useNotificationStore } from '@/stores/notification'

const auth = useAuthStore()
const route = useRoute()

// 상단 메뉴 (주소는 router/index.js와 맞춰야 함)
const menus = [
  { label: '레시피', to: '/recipes' },
  { label: '내 재료', to: '/fridge' },
  { label: '커뮤니티', to: '/community' },
  { label: '랭킹', to: '/ranking' },
]

// 지금 주소가 이 메뉴 아래인지 (예: /recipes/3 이면 '레시피' 메뉴 선택)
// router-link-active는 부모·자식 라우트만 보므로, 형제 라우트인 상세 화면을 위해 주소로 직접 판단
function isMenuActive(to) {
  return route.path === to || route.path.startsWith(`${to}/`)
}

// 로그인 여부 (refresh가 있으면 로그인, router 가드와 같은 기준)
// localStorage는 바뀌어도 화면이 다시 그려지지 않으므로, 주소가 바뀔 때마다 다시 확인 (로그아웃하면 레시피 화면으로 이동함)
const isLoggedIn = computed(() => {
  void route.fullPath
  return getRefresh() !== null
})

// 안 읽은 알림 수: 화면을 옮길 때와 30초마다 확인 (NOTI-02)
const notification = useNotificationStore()
const { unreadCount } = storeToRefs(notification)
watch(() => route.path, notification.refresh, { immediate: true })
const timer = setInterval(notification.refresh, 30 * 1000)
onBeforeUnmount(() => clearInterval(timer))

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
/* 가운데 정렬 영역: 로고 | 메뉴 | 오른쪽 묶음 (본문과 같은 너비·여백) */
.header-inner {
  max-width: var(--content-max-width);
  height: var(--header-height);
  padding: 0 var(--content-padding-x);
}

/* 로고 아이콘 (Bootstrap에 32px 크기 유틸리티가 없어서 여기서 정함) */
.logo-icon {
  width: 32px;
  height: 32px;
  border-radius: 10px;
}

/* 선택된 메뉴는 굵게 (색·배경은 bootstrap.scss의 $nav-pills-*) */
.nav-link.active {
  font-weight: 800;
}

/* 알림 종: 누르기 쉬운 44px 영역 */
.bell {
  width: 44px;
  height: 44px;
}

/* 안 읽은 알림 숫자 (종 오른쪽 위에 겹침) */
.bell-badge {
  top: 7px;
  right: 6px;
  min-width: 17px;
  height: 17px;
  padding: 0 4px;
  font-size: 11px;
}

/* 프로필 원 */
.profile {
  width: 38px;
  height: 38px;
  background: var(--color-avatar-bg);
  color: var(--color-primary-dark);
  font-size: 13px;
}
</style>
