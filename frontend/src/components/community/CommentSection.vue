<!--
  게시글 상세의 댓글 영역입니다. (COM-07)
  쓰기·수정·삭제 뒤에는 목록을 다시 불러와 서버와 맞추고, 댓글 수를 count 이벤트로 알립니다.

  사용 예: <CommentSection :post-id="3" @count="post.comment_cnt = $event" />
-->
<template>
  <section class="card mt-3" aria-label="댓글">
    <div class="card-body">
      <CommentForm
        label="댓글"
        submit-label="등록"
        placeholder="댓글을 남겨 보세요"
        :save="addComment"
      />

      <!-- 불러오는 중 / 실패 / 없음 / 목록 -->
      <p v-if="loading" class="text-body-secondary text-center py-3 mb-0" role="status">
        댓글을 불러오는 중이에요.
      </p>
      <div v-else-if="errorMessage" class="text-center py-3">
        <p class="mb-2" role="alert">{{ errorMessage }}</p>
        <BaseButton variant="outline" size="sm" @click="load">다시 불러오기</BaseButton>
      </div>
      <p v-else-if="comments.length === 0" class="text-body-secondary text-center py-3 mb-0">
        아직 댓글이 없어요. 첫 댓글을 남겨 보세요.
      </p>
      <ul v-else class="list-unstyled mb-0">
        <li v-for="comment in comments" :key="comment.comment_id" class="border-top py-3">
          <CommentItem
            :comment="comment"
            :update="editComment"
            :reply="addReply"
            @remove="removing = comment"
          />
          <ul v-if="comment.replies.length > 0" class="replies list-unstyled mt-3 mb-0">
            <li v-for="item in comment.replies" :key="item.comment_id" class="py-2">
              <CommentItem
                :comment="item"
                :update="editComment"
                :reply="addReply"
                @remove="removing = item"
              />
            </li>
          </ul>
        </li>
      </ul>
    </div>

    <!-- 삭제 확인 창 -->
    <BaseModal
      :open="removing !== null"
      title="댓글을 삭제할까요?"
      :closable="!deleting"
      @close="removing = null"
    >
      삭제한 댓글은 되돌릴 수 없어요.
      <template #footer>
        <BaseButton variant="outline" :disabled="deleting" @click="removing = null">
          취소
        </BaseButton>
        <BaseButton variant="danger" :disabled="deleting" @click="remove">삭제</BaseButton>
      </template>
    </BaseModal>
  </section>
</template>

<script setup>
import { ref } from 'vue'

import { createComment, deleteComment, fetchComments, updateComment } from '@/api/community'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseModal from '@/components/common/BaseModal.vue'
import { useToastStore } from '@/stores/toast'

import CommentForm from './CommentForm.vue'
import CommentItem from './CommentItem.vue'

const props = defineProps({
  postId: { type: Number, required: true },
})

// count: 삭제되지 않은 댓글·답글 수
const emit = defineEmits(['count'])

const toast = useToastStore()

const comments = ref([])
const loading = ref(true)
const errorMessage = ref('')
const removing = ref(null) // 삭제하려는 댓글 (null이면 확인 창 닫힘)
const deleting = ref(false)

load()

async function load() {
  errorMessage.value = ''
  try {
    comments.value = await fetchComments(props.postId)
    emit('count', countComments())
  } catch (error) {
    errorMessage.value = error.message
  } finally {
    loading.value = false
  }
}

// 서버의 comment_cnt와 같은 기준 (답글 포함, 삭제된 댓글 제외)
function countComments() {
  let count = 0
  for (const comment of comments.value) {
    if (!comment.is_deleted) count += 1
    for (const reply of comment.replies) {
      if (!reply.is_deleted) count += 1
    }
  }
  return count
}

async function addComment(content) {
  await createComment(props.postId, { content })
  await load()
}

async function addReply(parent, content) {
  await createComment(props.postId, { content, parent_id: parent.comment_id })
  await load()
}

async function editComment(comment, content) {
  await updateComment(comment.comment_id, content)
  await load()
}

async function remove() {
  deleting.value = true
  try {
    await deleteComment(removing.value.comment_id)
    await load()
  } catch (error) {
    toast.show(error.message, { type: 'warning' })
  } finally {
    deleting.value = false
    removing.value = null
  }
}
</script>

<style scoped>
/* 답글은 한 단계 들여 씀 */
.replies {
  padding-left: 16px;
  border-left: 2px solid var(--bs-border-color);
}
</style>
