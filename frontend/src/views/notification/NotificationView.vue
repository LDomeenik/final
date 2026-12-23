<!--
  알림 목록 화면입니다. (NOTI-02, 로그인 필요)
  최근 30일의 알림을 최신순으로 보여 줍니다. 상단 종을 눌러 펼친 목록의 "알림 전체 보기"로 들어옵니다.
  알림을 누르면 읽음 처리한 뒤 해당 글이나 프로필로 이동합니다.
  알림에 커서를 올리면 삭제 버튼이 나오고, 위쪽 "전체 삭제"는 한 번 확인한 뒤 모두 지웁니다.
-->
<template>
  <section class="notifications mx-auto">
    <div class="d-flex align-items-center justify-content-between mb-3">
      <h1 class="h4 fw-bolder mb-0">알림</h1>
      <div class="d-flex gap-2">
        <BaseButton
          variant="outline"
          size="sm"
          :disabled="notification.unreadCount === 0 || saving"
          @click="readAll"
        >
          모두 읽음
        </BaseButton>
        <BaseButton
          variant="outline"
          size="sm"
          :disabled="rows.length === 0 || saving"
          @click="isConfirmOpen = true"
        >
          전체 삭제
        </BaseButton>
      </div>
    </div>

    <ul v-if="rows.length > 0" class="list-unstyled mb-3">
      <li
        v-for="row in rows"
        :key="row.notification_id"
        :class="['notification-row', { unread: !row.is_read }]"
      >
        <NotificationRow :row="row" />
        <button
          type="button"
          class="delete-button btn btn-sm btn-white"
          :disabled="saving"
          :aria-label="`알림 삭제: ${row.message}`"
          @click="remove(row)"
        >
          삭제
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

    <!-- 전체 삭제 확인 (되돌릴 수 없음) -->
    <BaseModal
      :open="isConfirmOpen"
      title="알림을 모두 지울까요?"
      :closable="!saving"
      @close="isConfirmOpen = false"
    >
      안 읽은 알림도 함께 지워지고, 지운 알림은 다시 볼 수 없어요.
      <template #footer>
        <BaseButton variant="outline" :disabled="saving" @click="isConfirmOpen = false">
          취소
        </BaseButton>
        <BaseButton variant="danger" :disabled="saving" @click="removeAll">전체 삭제</BaseButton>
      </template>
    </BaseModal>
  </section>
</template>

<script setup>
import { ref, watch } from 'vue'

import { fetchNotifications } from '@/api/notifications'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseModal from '@/components/common/BaseModal.vue'
import NotificationRow from '@/components/notification/NotificationRow.vue'
import { useNotificationStore } from '@/stores/notification'
import { useToastStore } from '@/stores/toast'

const notification = useNotificationStore()
const toast = useToastStore()

const rows = ref([])
const nextCursor = ref(undefined)
const hasNext = ref(false)
const loading = ref(false)
const errorMessage = ref('')
const saving = ref(false) // 읽음 처리·삭제 중 (두 번 누르기 방지)
const isConfirmOpen = ref(false)

load()

// 읽거나 지운 알림을 목록에 반영 (상단에 펼친 목록에서 읽어도 함께 바뀜)
watch(
  () => notification.lastChange,
  () => {
    rows.value = notification.applyLastChange(rows.value)
  },
)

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

// 저장 공통 흐름: 요청 → 실패하면 이유 안내
async function save(request) {
  saving.value = true
  try {
    await request()
  } catch (error) {
    toast.show(error.message, { type: 'warning' })
  } finally {
    saving.value = false
  }
}

function readAll() {
  save(notification.readAll)
}

// 하나 삭제: 보이던 알림을 다 지웠는데 뒤에 더 있으면 이어서 불러옴
async function remove(row) {
  await save(() => notification.removeOne(row.notification_id))
  if (rows.value.length === 0 && hasNext.value && !loading.value) load()
}

// 전체 삭제: 아직 불러오지 않은 뒤쪽 알림도 함께 지워지므로 "더 보기"도 없앰
async function removeAll() {
  await save(async () => {
    await notification.removeAll()
    hasNext.value = false
  })
  isConfirmOpen.value = false
}
</script>

<style scoped>
.notifications {
  max-width: 640px;
}

/* 알림(남는 너비) + 삭제 버튼 */
.notification-row {
  display: flex;
  align-items: center;
  overflow: hidden;
  border-radius: var(--radius-lg);
}

.notification-row + .notification-row {
  margin-top: 4px;
}

.notification-row:hover {
  background: var(--color-surface-muted);
}

/* 안 읽은 알림의 바탕색을 삭제 버튼 자리까지 이어지게 */
.notification-row.unread {
  background: var(--color-primary-soft);
}

/* 삭제 버튼: 커서를 올리거나 키보드로 옮겨 오면 보임 (자리는 늘 있어서 글자가 밀리지 않음) */
.delete-button {
  flex-shrink: 0;
  margin-right: 16px;
  opacity: 0;
}

.notification-row:hover .delete-button,
.notification-row:focus-within .delete-button {
  opacity: 1;
}

/* 커서를 올릴 수 없는 터치 화면에서는 늘 보임 */
@media (hover: none) {
  .delete-button {
    opacity: 1;
  }
}
</style>
