<!--
  상단 메뉴의 프로필 사진과, 누르면 아래로 펼쳐지는 마이페이지·로그아웃 메뉴입니다. (AUTH-02, AUTH-05)
  사진을 다시 누르거나, 바깥을 누르거나, Esc를 누르거나, 화면이 바뀌면 닫힙니다.
-->
<template>
  <div ref="menu" class="position-relative">
    <button
      ref="photo"
      type="button"
      class="photo rounded-circle"
      aria-label="내 메뉴"
      :aria-expanded="isOpen"
      aria-controls="profile-panel"
      @click="isOpen = !isOpen"
    >
      <UserAvatar v-if="auth.user" :user="auth.user" size="38px" />
    </button>

    <ul v-if="isOpen" id="profile-panel" class="panel shadow list-unstyled mb-0">
      <li>
        <RouterLink :to="{ name: 'mypage' }" class="item text-body" @click="close">
          마이페이지
        </RouterLink>
      </li>
      <li>
        <button type="button" class="item text-body" :disabled="isLeaving" @click="onLogout">
          로그아웃
        </button>
      </li>
    </ul>
  </div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { logout } from '@/api/auth'
import UserAvatar from '@/components/profile/UserAvatar.vue'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const menu = ref(null) // 사진 + 펼친 메뉴 (바깥을 눌렀는지 확인할 기준)
const photo = ref(null)
const isOpen = ref(false)
const isLeaving = ref(false) // 로그아웃 처리 중

// 화면이 바뀌면 닫음 (뒤로 가기 포함)
watch(() => route.fullPath, close)

function close() {
  isOpen.value = false
}

async function onLogout() {
  isLeaving.value = true
  try {
    await logout()
  } catch {
    // 서버 요청이 실패해도 이 브라우저의 토큰은 이미 지워졌으므로 그대로 이동
  }
  // 레시피 화면에서 로그아웃하면 주소가 그대로라 로그인한 모습이 남으므로, 이동 대신 페이지를 새로 불러옴
  window.location.assign(router.resolve({ name: 'recipes' }).href)
}

// 바깥을 누르면 닫음
function onPointerDown(event) {
  if (isOpen.value && !menu.value.contains(event.target)) close()
}

// Esc를 누르면 닫고, 키보드로 이어서 쓸 수 있게 사진으로 돌아감
function onKeydown(event) {
  if (event.key !== 'Escape' || !isOpen.value) return
  close()
  photo.value.focus()
}

onMounted(() => {
  document.addEventListener('pointerdown', onPointerDown)
  document.addEventListener('keydown', onKeydown)
})
onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', onPointerDown)
  document.removeEventListener('keydown', onKeydown)
})
</script>

<style scoped>
/* 프로필 원 (사용자 정보를 받기 전에는 빈 원) */
.photo {
  position: relative;
  display: block;
  width: 38px;
  height: 38px;
  padding: 0;
  border: 0;
  background: var(--color-avatar-bg);
}

/* 누르는 영역은 알림 종과 같은 44px */
.photo::after {
  position: absolute;
  inset: -3px;
  content: '';
}

/* 펼친 메뉴: 사진 바로 아래, 오른쪽 끝을 맞춤 (알림 목록과 같은 높이) */
.panel {
  position: absolute;
  top: calc(100% + 11px);
  right: 0;
  z-index: 1000;
  width: 168px;
  padding: 8px;
  border-radius: var(--radius-xl);
  background: var(--color-surface);
}

.item {
  display: block;
  width: 100%;
  padding: 11px 14px;
  border: 0;
  border-radius: var(--radius-lg);
  background: none;
  font-weight: 600;
  text-align: left;
}

.item:hover {
  background: var(--color-surface-muted);
}
</style>
