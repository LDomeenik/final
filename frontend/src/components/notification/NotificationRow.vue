<!--
  알림 한 줄입니다. (NOTI-02, 상단 알림 목록과 알림 화면에서 같이 사용)
  누르면 읽음 처리한 뒤 해당 글, 레시피, 프로필로 이동합니다.
  사용: <NotificationRow :row="row" @moved="close" />
-->
<template>
  <button
    type="button"
    :class="['notification-button d-flex align-items-center gap-3', { unread: !row.is_read }]"
    @click="open"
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
</template>

<script setup>
import { useRouter } from 'vue-router'

import UserAvatar from '@/components/profile/UserAvatar.vue'
import { useNotificationStore } from '@/stores/notification'
import { useToastStore } from '@/stores/toast'
import { formatDateTime } from '@/utils/format'

const props = defineProps({
  row: { type: Object, required: true }, // { notification_id, message, actor, target, is_read, created_at }
})

// moved: 해당 화면으로 이동함 (삭제된 콘텐츠라 이동하지 않았으면 부르지 않음)
const emit = defineEmits(['moved'])

const router = useRouter()
const notification = useNotificationStore()
const toast = useToastStore()

// 이동할 화면 (갈 곳이 없는 알림이면 null)
function targetLink({ type, id }) {
  if (type === 'post') return { name: 'post-detail', params: { id } }
  if (type === 'user') return { name: 'user-profile', params: { id } }
  if (type === 'follow_request') return { name: 'mypage' }
  if (type === 'chat_room') return { name: 'chat-room', params: { id } }
  if (type === 'recipe') return { name: 'recipe-detail', params: { id } }
  if (type === 'badge') return { name: 'ranking' }
  return null
}

async function open() {
  const { notification_id: id, is_read: isRead, target } = props.row
  if (!isRead) {
    try {
      await notification.readOne(id)
    } catch {
      // 읽음 처리에 실패해도 이동은 함 (다음에 누르면 다시 처리)
    }
  }

  if (!target.exists) {
    toast.show('삭제된 콘텐츠예요')
    return
  }
  const link = targetLink(target)
  if (!link) return
  router.push(link)
  emit('moved')
}
</script>

<style scoped>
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
