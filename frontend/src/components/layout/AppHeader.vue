<!--
  화면 맨 위 상단 메뉴입니다. (로고 · 주요 메뉴 · 알림 종 · 프로필)
  메뉴를 추가하거나 순서를 바꾸려면 utils/menus.js를 고칩니다. 휴대폰 너비에서는 메뉴를 하단 탭(BottomTabs)이 대신합니다.
  알림 종과 펼쳐지는 알림 목록은 notification/NotificationMenu.vue가 맡고, 프로필 사진과 펼쳐지는 메뉴는 profile/ProfileMenu.vue가 맡습니다.
  비회원에게는 알림·프로필 대신 로그인·회원가입 버튼을 보여 줍니다.
-->

<template>
  <header class="bg-white border-bottom">
    <div class="header-inner d-flex align-items-center mx-auto">
      <!-- 로고: 누르면 레시피 화면으로 -->
      <RouterLink :to="{ name: 'recipes' }" class="logo d-flex align-items-center gap-2 text-body">
        <span class="logo-icon" aria-hidden="true"></span>
        <span class="logo-text" translate="no">Dumb Fridge</span>
      </RouterLink>

      <!-- 주요 메뉴: 남는 공간을 차지해서 오른쪽 묶음을 끝으로 밀어냄 (Bootstrap .nav-pills) -->
      <nav class="menus nav nav-pills flex-grow-1 gap-1" aria-label="주요 메뉴">
        <RouterLink
          v-for="menu in MENUS"
          :key="menu.to"
          :to="menu.to"
          :class="['nav-link', { active: isMenuActive(route.path, menu.to) }]"
          :aria-current="isMenuActive(route.path, menu.to) ? 'page' : undefined"
        >
          {{ menu.label }}
        </RouterLink>
      </nav>

      <!-- 로그인: 알림 종 + 프로필 -->
      <div v-if="isLoggedIn" class="d-flex align-items-center gap-2">
        <NotificationMenu />
        <ProfileMenu />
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
import { computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'

import { loadMe } from '@/api/auth'
import { getRefresh } from '@/api/token'
import NotificationMenu from '@/components/notification/NotificationMenu.vue'
import ProfileMenu from '@/components/profile/ProfileMenu.vue'
import { useAuthStore } from '@/stores/auth'
import { isMenuActive, MENUS } from '@/utils/menus'

const auth = useAuthStore()
const route = useRoute()

// 로그인 여부 (refresh가 있으면 로그인, router 가드와 같은 기준)
// localStorage는 바뀌어도 화면이 다시 그려지지 않으므로, 주소가 바뀔 때마다 다시 확인 (로그아웃하면 레시피 화면으로 이동함)
const isLoggedIn = computed(() => {
  void route.fullPath
  return getRefresh() !== null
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

.logo {
  margin-right: 28px;
}

/* 지금 보는 메뉴: 헤더 맨 아래에 메인 색 선 */
.menus {
  align-self: stretch;
}

.menus .nav-link {
  position: relative;
  display: flex;
  align-items: center;
}

.menus .nav-link::after {
  position: absolute;
  right: 12px; /* 글자 너비에 맞춤 ($nav-link-padding-x) */
  bottom: -1px; /* 헤더 아래 선 위에 겹침 */
  left: 12px;
  height: 3px;
  background: var(--color-primary);
  content: '';
  transform: scaleX(0);
  transition: transform 0.2s ease-out;
}

.menus .nav-link.active::after {
  transform: none;
}

/* 로고: 작은 냉장고 (가로줄은 냉동실·냉장실 사이, 세로줄은 손잡이) */
.logo-icon {
  position: relative;
  width: 20px;
  height: 26px;
  border-radius: 6px;
  background: var(--color-fridge);
}

.logo-icon::before,
.logo-icon::after {
  position: absolute;
  background: #fff;
  content: '';
}

.logo-icon::before {
  top: 8px;
  right: 0;
  left: 0;
  height: 2px;
}

.logo-icon::after {
  top: 13px;
  right: 4px;
  width: 2px;
  height: 6px;
  border-radius: 2px;
}

.logo-text {
  font-size: 20px;
  font-weight: 800;
  letter-spacing: -0.03em;
}

/* 휴대폰 너비: 메뉴는 하단 탭으로 */
@media (max-width: 767.98px) {
  .menus {
    display: none;
  }

  .logo {
    margin-right: auto;
  }
}
</style>
