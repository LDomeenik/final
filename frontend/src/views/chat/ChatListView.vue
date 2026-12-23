<!--
  내 채팅 목록 화면입니다. (COM-10, 로그인 필요)
  메시지가 오간 채팅방을 최근에 대화한 순서로 보여 줍니다.
-->
<template>
  <section class="community-layout">
    <CommunityHeader :write-link="{ name: 'share-new' }" />

    <div>
      <ul v-if="rows.length > 0" class="chats list-unstyled mb-3">
        <li v-for="row in rows" :key="row.room_id" class="chat-row d-flex align-items-center">
          <RouterLink
            :to="{ name: 'chat-room', params: { id: row.room_id } }"
            class="room text flex-grow-1 d-flex align-items-center gap-3 py-3 text-body"
          >
            <UserAvatar :user="row.partner" />
            <span class="text flex-grow-1">
              <span class="d-block fw-bold text-truncate">{{ row.partner.nickname }}</span>
              <span class="d-block small text-body-secondary text-truncate">
                {{ row.post.is_deleted ? '삭제된 글' : row.post.title }}
              </span>
              <span class="d-block text-truncate">{{ preview(row.last_message) }}</span>
            </span>
            <span class="meta d-flex flex-column align-items-end gap-1">
              <time
                class="small text-body-secondary text-nowrap"
                :datetime="row.last_message.created_at"
              >
                {{ formatDateTime(row.last_message.created_at) }}
              </time>
              <span
                v-if="row.unread_cnt > 0"
                class="badge rounded-pill text-bg-danger"
                :aria-label="`안 읽은 메시지 ${row.unread_cnt}개`"
              >
                {{ row.unread_cnt > 99 ? '99+' : row.unread_cnt }}
              </span>
            </span>
          </RouterLink>
          <BaseButton
            variant="outline"
            size="sm"
            class="ms-3"
            :aria-label="`${row.partner.nickname}님과의 채팅방 삭제`"
            @click="removing = row"
          >
            삭제
          </BaseButton>
        </li>
      </ul>

      <!-- 목록 아래 상태: 실패 / 불러오는 중 / 없음 / 더 보기 -->
      <div v-if="errorMessage" class="alert alert-warning" role="alert">
        <p class="mb-2">{{ errorMessage }}</p>
        <BaseButton variant="outline" size="sm" @click="load">다시 불러오기</BaseButton>
      </div>
      <p v-else-if="loading" class="text-body-secondary text-center py-4" role="status">
        채팅을 불러오는 중이에요.
      </p>
      <p v-else-if="rows.length === 0" class="text-body-secondary text-center py-5" role="status">
        아직 나눈 대화가 없어요. 나눔 글에서 채팅을 시작해 보세요.
      </p>
      <BaseButton v-else-if="hasNext" variant="outline" size="sm" block @click="load">
        더 보기
      </BaseButton>
    </div>

    <!-- 채팅방 삭제 확인 창 -->
    <BaseModal
      :open="removing !== null"
      title="채팅방을 삭제할까요?"
      :closable="!saving"
      @close="removing = null"
    >
      내 목록과 지난 대화가 사라지고 되돌릴 수 없어요. 상대에게는 대화가 그대로 남고, 상대가 새
      메시지를 보내면 다시 나타나요.
      <template #footer>
        <BaseButton variant="outline" :disabled="saving" @click="removing = null">취소</BaseButton>
        <BaseButton variant="danger" :disabled="saving" @click="remove">삭제</BaseButton>
      </template>
    </BaseModal>
  </section>
</template>

<script setup>
import { ref } from 'vue'

import { deleteChat, fetchChats } from '@/api/chats'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseModal from '@/components/common/BaseModal.vue'
import CommunityHeader from '@/components/community/CommunityHeader.vue'
import UserAvatar from '@/components/profile/UserAvatar.vue'
import { useNotificationStore } from '@/stores/notification'
import { useToastStore } from '@/stores/toast'
import { formatDateTime } from '@/utils/format'

const notification = useNotificationStore()
const toast = useToastStore()

const rows = ref([])
const nextCursor = ref(undefined)
const hasNext = ref(false)
const loading = ref(false)
const errorMessage = ref('')
const removing = ref(null) // 삭제하려는 채팅방 (null이면 확인 창 닫힘)
const saving = ref(false) // 삭제 처리 중

load()

async function load() {
  loading.value = true
  errorMessage.value = ''
  try {
    const data = await fetchChats(nextCursor.value)
    rows.value.push(...data.results)
    nextCursor.value = data.next ?? undefined
    hasNext.value = data.has_next
  } catch (error) {
    errorMessage.value = error.message
  } finally {
    loading.value = false
  }
}

async function remove() {
  saving.value = true
  try {
    await deleteChat(removing.value.room_id)
    rows.value.splice(rows.value.indexOf(removing.value), 1)
    notification.refresh() // 이 방의 안 읽은 알림도 읽음 처리됨
  } catch (error) {
    toast.show(error.message, { type: 'warning' })
  } finally {
    saving.value = false
    removing.value = null
  }
}

// 마지막 메시지 한 줄 (사진만 보냈으면 내용이 비어 있음)
function preview(message) {
  const text = message.content || '사진을 보냈어요'
  return message.is_mine ? `나: ${text}` : text
}
</script>

<style scoped>
.chats {
  max-width: 760px;
}

/* 긴 메시지가 줄을 밀어내지 않고 …으로 줄어들게 */
.text {
  min-width: 0;
}

/* 휴대폰 너비: 시각을 메시지 아래 줄로 내려 글 자리를 넓힘 */
@media (max-width: 767.98px) {
  .room {
    flex-wrap: wrap;
    row-gap: 4px !important;
  }

  .room > .text {
    flex-basis: 60%;
  }

  .meta {
    flex: 0 0 100%;
    flex-direction: row !important;
    padding-left: 56px; /* 프로필 원 너비와 간격 */
  }
}
</style>
