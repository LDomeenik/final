<!--
  댓글 또는 답글 하나입니다. (COM-07)
  - 답글 버튼은 최상위 댓글에만, 수정·삭제 버튼은 작성자에게만 보입니다.
  - 삭제된 댓글은 서버가 보낸 "삭제된 댓글입니다"만 보입니다.
-->
<template>
  <p v-if="comment.is_deleted" class="small text-body-secondary mb-0">{{ comment.content }}</p>

  <div v-else>
    <AuthorLine :author="comment.author" :created-at="comment.created_at" />

    <CommentForm
      v-if="mode === 'edit'"
      class="mt-2"
      label="댓글 수정"
      submit-label="수정"
      :initial="comment.content"
      cancelable
      :save="saveEdit"
      @cancel="mode = ''"
    />
    <template v-else>
      <p class="comment-content mt-2 mb-1">{{ comment.content }}</p>
      <div class="d-flex gap-3">
        <button
          v-if="comment.parent_id === null"
          type="button"
          class="text-button"
          :aria-expanded="mode === 'reply'"
          @click="mode = mode === 'reply' ? '' : 'reply'"
        >
          답글
        </button>
        <template v-if="comment.is_mine">
          <button type="button" class="text-button" @click="mode = 'edit'">수정</button>
          <button type="button" class="text-button" @click="emit('remove')">삭제</button>
        </template>
      </div>
    </template>

    <CommentForm
      v-if="mode === 'reply'"
      class="mt-2"
      label="답글"
      submit-label="답글 등록"
      placeholder="답글을 남겨 보세요"
      cancelable
      :save="saveReply"
      @cancel="mode = ''"
    />
  </div>
</template>

<script setup>
import { ref } from 'vue'

import AuthorLine from './AuthorLine.vue'
import CommentForm from './CommentForm.vue'

const props = defineProps({
  comment: { type: Object, required: true },
  // (댓글, 내용)을 받아 수정하는 함수
  update: { type: Function, required: true },
  // (댓글, 내용)을 받아 답글을 다는 함수
  reply: { type: Function, required: true },
})

const emit = defineEmits(['remove'])

const mode = ref('') // 열려 있는 입력칸: '' | 'edit' | 'reply'

async function saveEdit(content) {
  await props.update(props.comment, content)
  mode.value = ''
}

async function saveReply(content) {
  await props.reply(props.comment, content)
  mode.value = ''
}
</script>

<style scoped>
.comment-content {
  white-space: pre-line;
  overflow-wrap: anywhere;
}

.text-button {
  min-height: 32px;
  padding: 0;
  border: 0;
  background: none;
  color: var(--bs-secondary-color);
  font-size: 14px;
  font-weight: 700;
}
</style>
