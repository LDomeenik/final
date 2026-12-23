<!--
  채팅 메시지 하나입니다. (COM-10)
  - 내 메시지는 오른쪽에 두고 수정·삭제 버튼과 읽음 표시를, 상대 메시지에는 신고 버튼을 보여 줍니다.
  - 삭제된 메시지는 서버가 보낸 "삭제된 메시지입니다"만 보입니다.
-->
<template>
  <div :class="['message', { mine: message.is_mine }]">
    <CommentForm
      v-if="isEditing"
      class="w-100"
      label="메시지 수정"
      submit-label="수정"
      :initial="message.content"
      cancelable
      :save="save"
      @cancel="isEditing = false"
    />
    <template v-else>
      <p v-if="message.is_deleted" class="bubble deleted mb-0">{{ message.content }}</p>
      <template v-else>
        <a
          v-if="message.image_url"
          :href="message.image_url"
          target="_blank"
          rel="noopener"
          aria-label="사진 크게 보기 (새 탭)"
        >
          <img :src="message.image_url" alt="채팅으로 보낸 사진" class="photo" />
        </a>
        <p v-if="message.content" class="bubble mb-0">{{ message.content }}</p>
      </template>

      <div class="d-flex flex-wrap align-items-center gap-2 small text-body-secondary">
        <span v-if="message.is_mine && isRead && !message.is_deleted" class="fw-bold">읽음</span>
        <time :datetime="message.created_at">{{ formatDateTime(message.created_at) }}</time>
        <template v-if="!message.is_deleted">
          <span v-if="message.is_edited">수정됨</span>
          <template v-if="message.is_mine">
            <button
              v-if="message.content && editable"
              type="button"
              class="text-button"
              @click="isEditing = true"
            >
              수정
            </button>
            <button type="button" class="text-button" @click="emit('remove')">삭제</button>
          </template>
          <button v-else type="button" class="text-button" @click="emit('report')">신고</button>
        </template>
      </div>
    </template>
  </div>
</template>

<script setup>
import { ref } from 'vue'

import CommentForm from '@/components/community/CommentForm.vue'
import { formatDateTime } from '@/utils/format'

const props = defineProps({
  // { message_id, content, image_url, is_mine, is_edited, is_deleted, created_at }
  message: { type: Object, required: true },
  // 상대가 읽었는지 (내 메시지에만 표시)
  isRead: { type: Boolean, required: true },
  // 수정할 수 있는 채팅방인지 (차단·탈퇴·글 삭제면 false)
  editable: { type: Boolean, required: true },
  // (메시지, 내용)을 받아 수정하는 함수
  update: { type: Function, required: true },
})

const emit = defineEmits(['remove', 'report'])

const isEditing = ref(false)

async function save(content) {
  await props.update(props.message, content)
  isEditing.value = false
}
</script>

<style scoped>
.message {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
  max-width: 80%;
}

.mine {
  align-items: flex-end;
  margin-left: auto;
}

.bubble {
  padding: 10px 14px;
  border-radius: var(--radius-lg);
  background: var(--color-surface-muted);
  white-space: pre-line;
  overflow-wrap: anywhere;
}

.mine .bubble {
  background: var(--color-primary-soft);
}

.message .deleted {
  background: none;
  border: 1px solid var(--bs-border-color);
  color: var(--bs-secondary-color);
}

/* 불러오는 동안에도 자리가 바뀌지 않게 크기를 고정 (누르면 원본) */
.photo {
  display: block;
  width: 200px;
  height: 200px;
  border-radius: var(--radius-lg);
  object-fit: cover;
  background: var(--color-avatar-bg);
}

.text-button {
  min-height: 32px;
  padding: 0;
  border: 0;
  background: none;
  color: var(--bs-secondary-color);
  font-weight: 700;
}
</style>
