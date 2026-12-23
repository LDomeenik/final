<!--
  상단 메뉴의 알림 종과, 누르면 아래로 펼쳐지는 최근 알림 목록입니다. (NOTI-02)
  최근 10개를 보여 주고, "알림 전체 보기"를 누르면 알림 화면으로 이동합니다.
  종을 다시 누르거나, 바깥을 누르거나, Esc를 누르거나, 화면이 바뀌면 닫힙니다.
-->
<template>
  <div ref="menu" class="position-relative">
    <button
      ref="bell"
      type="button"
      class="bell position-relative d-flex align-items-center justify-content-center text-body"
      :aria-label="`알림, 안 읽은 알림 ${unreadCount}개`"
      :aria-expanded="isOpen"
      aria-controls="notification-panel"
      @click="toggle"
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
    </button>

    <section
      v-if="isOpen"
      id="notification-panel"
      class="panel card shadow overflow-hidden"
      aria-label="최근 알림"
    >
      <div class="d-flex align-items-center justify-content-between border-bottom px-3 py-2">
        <h2 class="h6 fw-bolder mb-0">알림</h2>
        <button
          type="button"
          class="btn btn-sm btn-link"
          :disabled="unreadCount === 0 || isReading"
          @click="readAll"
        >
          모두 읽음
        </button>
      </div>

      <!-- 목록 자리: 실패 / 불러오는 중 / 알림 없음 / 목록 -->
      <div class="panel-list">
        <div v-if="errorMessage" class="text-center p-4" role="alert">
          <p class="small mb-2">{{ errorMessage }}</p>
          <BaseButton variant="outline" size="sm" @click="load">다시 불러오기</BaseButton>
        </div>
        <p v-else-if="!rows" class="small text-body-secondary text-center p-4 mb-0" role="status">
          알림을 불러오는 중이에요.
        </p>
        <p
          v-else-if="rows.length === 0"
          class="small text-body-secondary text-center p-4 mb-0"
          role="status"
        >
          최근 30일 동안 받은 알림이 없어요
        </p>
        <ul v-else class="list-unstyled mb-0">
          <li v-for="row in rows" :key="row.notification_id" class="panel-row">
            <NotificationRow :row="row" @moved="close" />
          </li>
        </ul>
      </div>

      <RouterLink
        :to="{ name: 'notifications' }"
        class="panel-more border-top text-center fw-bold"
        @click="close"
      >
        알림 전체 보기
      </RouterLink>
    </section>
  </div>
</template>

<script setup>
import { storeToRefs } from 'pinia'
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import { fetchNotifications } from '@/api/notifications'
import BaseButton from '@/components/common/BaseButton.vue'
import { useNotificationStore } from '@/stores/notification'
import { useToastStore } from '@/stores/toast'

import NotificationRow from './NotificationRow.vue'

// 펼친 목록에 보여 줄 개수 (서버는 한 번에 20개를 줌)
const MAX_ROWS = 10

const route = useRoute()
const notification = useNotificationStore()
const toast = useToastStore()
const { unreadCount } = storeToRefs(notification)

const menu = ref(null) // 종 + 펼친 목록 (바깥을 눌렀는지 확인할 기준)
const bell = ref(null)
const isOpen = ref(false)
const rows = ref(null) // 최근 알림 (아직 받지 않았으면 null)
const errorMessage = ref('')
const isReading = ref(false) // 모두 읽음 처리 중

// 안 읽은 알림 수: 화면을 옮길 때와 30초마다 확인
watch(() => route.path, notification.refresh, { immediate: true })
const timer = setInterval(notification.refresh, 30 * 1000)

// 알림 화면에서 읽거나 지워도 이 목록에 반영
watch(
  () => notification.lastChange,
  () => {
    if (rows.value) rows.value = notification.applyLastChange(rows.value)
  },
)

// 화면이 바뀌면 닫음 (뒤로 가기 포함)
watch(() => route.fullPath, close)

function toggle() {
  if (isOpen.value) {
    close()
    return
  }
  isOpen.value = true
  load()
}

function close() {
  isOpen.value = false
}

// 열 때마다 새로 받음 (전에 받은 목록이 있으면 받는 동안 그대로 보여 줌)
async function load() {
  errorMessage.value = ''
  try {
    const data = await fetchNotifications()
    rows.value = data.results.slice(0, MAX_ROWS)
  } catch (error) {
    errorMessage.value = error.message
  }
  notification.refresh() // 종의 숫자도 목록과 맞춤
}

async function readAll() {
  isReading.value = true
  try {
    await notification.readAll()
  } catch (error) {
    toast.show(error.message, { type: 'warning' })
  } finally {
    isReading.value = false
  }
}

// 바깥을 누르면 닫음
function onPointerDown(event) {
  if (isOpen.value && !menu.value.contains(event.target)) close()
}

// Esc를 누르면 닫고, 키보드로 이어서 쓸 수 있게 종으로 돌아감
function onKeydown(event) {
  if (event.key !== 'Escape' || !isOpen.value) return
  close()
  bell.value.focus()
}

onMounted(() => {
  document.addEventListener('pointerdown', onPointerDown)
  document.addEventListener('keydown', onKeydown)
})
onBeforeUnmount(() => {
  clearInterval(timer)
  document.removeEventListener('pointerdown', onPointerDown)
  document.removeEventListener('keydown', onKeydown)
})
</script>

<style scoped>
/* 알림 종: 누르기 쉬운 44px 영역 */
.bell {
  width: 44px;
  height: 44px;
  padding: 0;
  border: 0;
  border-radius: 50%;
  background: none;
}

.bell:hover,
.bell[aria-expanded='true'] {
  background: var(--color-surface-muted);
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

/* 펼친 목록: 종 바로 아래, 오른쪽 끝을 맞춤 (모달보다는 아래) */
.panel {
  position: absolute;
  top: calc(100% + 8px);
  right: 0;
  z-index: 1000;
  width: 380px;
}

/* 알림이 많으면 이 안에서만 스크롤 */
.panel-list {
  max-height: 420px;
  overflow-y: auto;
}

.panel-row + .panel-row {
  border-top: 1px solid var(--color-border);
}

.panel-more {
  padding: 14px;
}

.panel-more:hover {
  background: var(--color-surface-muted);
}

/* 휴대폰 너비: 화면 너비에 맞춰 상단 메뉴 바로 아래에 */
@media (max-width: 767.98px) {
  .panel {
    position: fixed;
    top: calc(var(--header-height) + 8px);
    right: 12px;
    left: 12px;
    width: auto;
  }
}
</style>
