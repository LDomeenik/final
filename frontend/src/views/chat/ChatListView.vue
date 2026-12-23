<!--
  내 채팅 목록 화면입니다. (COM-10, 로그인 필요)
  메시지가 오간 채팅방을 최근에 대화한 순서로 보여 줍니다.
-->
<template>
  <section class="chats mx-auto">
    <CommunityHeader :write-link="{ name: 'share-new' }" />

    <ul v-if="rows.length > 0" class="list-unstyled card overflow-hidden mb-3">
      <li v-for="row in rows" :key="row.room_id" class="chat-row">
        <RouterLink
          :to="{ name: 'chat-room', params: { id: row.room_id } }"
          class="d-flex align-items-center gap-3 p-3 text-body"
        >
          <UserAvatar :user="row.partner" />
          <span class="text flex-grow-1">
            <span class="d-block fw-bold text-truncate">{{ row.partner.nickname }}</span>
            <span class="d-block small text-body-secondary text-truncate">
              {{ row.post.is_deleted ? '삭제된 글' : row.post.title }}
            </span>
            <span class="d-block text-truncate">{{ preview(row.last_message) }}</span>
          </span>
          <span class="d-flex flex-column align-items-end gap-1">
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
  </section>
</template>

<script setup>
import { ref } from 'vue'

import { fetchChats } from '@/api/chats'
import BaseButton from '@/components/common/BaseButton.vue'
import CommunityHeader from '@/components/community/CommunityHeader.vue'
import UserAvatar from '@/components/profile/UserAvatar.vue'
import { formatDateTime } from '@/utils/format'

const rows = ref([])
const nextCursor = ref(undefined)
const hasNext = ref(false)
const loading = ref(false)
const errorMessage = ref('')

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

// 마지막 메시지 한 줄 (사진만 보냈으면 내용이 비어 있음)
function preview(message) {
  const text = message.content || '사진을 보냈어요'
  return message.is_mine ? `나: ${text}` : text
}
</script>

<style scoped>
.chats {
  max-width: 640px;
}

.chat-row + .chat-row {
  border-top: 1px solid var(--bs-border-color);
}

/* 긴 메시지가 줄을 밀어내지 않고 …으로 줄어들게 */
.text {
  min-width: 0;
}
</style>
