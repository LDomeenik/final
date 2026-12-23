<!--
  알림 목록 화면입니다. (NOTI-02, 로그인 필요)
  최근 30일의 알림을 최신순으로 보여 주고, 누르면 읽음 처리한 뒤 해당 글이나 프로필로 이동합니다.
-->
<template>
  <section class="notifications mx-auto">
    <div class="d-flex align-items-center justify-content-between mb-3">
      <h1 class="h4 fw-bolder mb-0">알림</h1>
      <BaseButton
        variant="outline"
        size="sm"
        :disabled="notification.unreadCount === 0 || reading"
        @click="readAll"
      >
        모두 읽음
      </BaseButton>
    </div>

    <ul v-if="rows.length > 0" class="list-unstyled card overflow-hidden mb-3">
      <li v-for="row in rows" :key="row.notification_id" class="notification-row">
        <button
          type="button"
          :class="['notification-button d-flex align-items-center gap-3', { unread: !row.is_read }]"
          @click="open(row)"
        >
          <UserAvatar v-if="row.actor" :user="row.actor" />
          <span class="flex-grow-1">
            <span class="d-block text-break">{{ row.message }}</span>
            <time class="small text-body-secondary" :datetime="row.created_at">
              {{ formatDateTime(row.created_at) }}
            </time>
          </span>
          <span v-if="!row.is_read" class="badge text-bg-primary">새 알림</span>
        </button>
      </li>
    </ul>

    <!-- 목록 아래 상태: 실패 / 불러오는 중 / 알림 없음 / 더 보기 -->
    <div v-if="errorMessage" class="alert alert-warning" role="alert">
      <p class="mb-2">{{ errorMessage }}</p>
      <BaseButton variant="outline" size="sm" @click="load">다시 불러오기</BaseButton>
    </div>
    <p v-else-if="loading" class="text-body-secondary text-center py-4" role="status">
      알림을 불러오는 중이에요.
    </p>
    <p v-else-if="rows.length === 0" class="text-body-secondary text-center py-5" role="status">
      최근 30일 동안 받은 알림이 없어요
    </p>
    <BaseButton v-else-if="hasNext" variant="outline" size="sm" block @click="load">
      더 보기
    </BaseButton>
  </section>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'

import { fetchNotifications, readAllNotifications, readNotification } from '@/api/notifications'
import BaseButton from '@/components/common/BaseButton.vue'
import UserAvatar from '@/components/profile/UserAvatar.vue'
import { useNotificationStore } from '@/stores/notification'
import { useToastStore } from '@/stores/toast'
import { formatDateTime } from '@/utils/format'

const router = useRouter()
const notification = useNotificationStore()
const toast = useToastStore()

const rows = ref([])
const nextCursor = ref(undefined)
const hasNext = ref(false)
const loading = ref(false)
const errorMessage = ref('')
const reading = ref(false) // 모두 읽음 처리 중

load()

async function load() {
  loading.value = true
  errorMessage.value = ''
  try {
    const data = await fetchNotifications(nextCursor.value)
    rows.value.push(...data.results)
    nextCursor.value = data.next ?? undefined
    hasNext.value = data.has_next
  } catch (error) {
    errorMessage.value = error.message
  } finally {
    loading.value = false
  }
}

// 이동할 화면 (갈 곳이 없는 알림이면 null)
function targetLink({ type, id }) {
  if (type === 'post') return { name: 'post-detail', params: { id } }
  if (type === 'user') return { name: 'user-profile', params: { id } }
  if (type === 'follow_request') return { name: 'mypage' }
  if (type === 'chat_room') return { name: 'chat-room', params: { id } }
  if (type === 'badge') return { name: 'ranking' }
  return null
}

async function open(row) {
  if (!row.is_read) {
    try {
      await readNotification(row.notification_id)
      row.is_read = true
      notification.refresh()
    } catch {
      // 읽음 처리에 실패해도 이동은 함 (다음에 누르면 다시 처리)
    }
  }

  if (!row.target.exists) {
    toast.show('삭제된 콘텐츠예요')
    return
  }
  const link = targetLink(row.target)
  if (link) router.push(link)
}

async function readAll() {
  reading.value = true
  try {
    await readAllNotifications()
    for (const row of rows.value) {
      row.is_read = true
    }
    await notification.refresh()
  } catch (error) {
    toast.show(error.message, { type: 'warning' })
  } finally {
    reading.value = false
  }
}
</script>

<style scoped>
.notifications {
  max-width: 640px;
}

.notification-row + .notification-row {
  border-top: 1px solid var(--bs-border-color);
}

.notification-button {
  width: 100%;
  padding: 16px;
  border: 0;
  background: none;
  color: inherit;
  text-align: left;
}

.notification-button:hover {
  background: var(--color-surface-muted);
}

/* 안 읽은 알림은 바탕색과 "새 알림" 배지로 구분 */
.notification-button.unread {
  background: var(--color-primary-soft);
}
</style>
