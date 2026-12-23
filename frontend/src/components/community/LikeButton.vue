<!--
  좋아요 버튼입니다. (COM-08, REC-04) 피드 카드, 게시글 상세, 레시피 카드에서 사용하고, 나눔 글에서는 관심으로 읽힙니다.
  요청 중에는 눌리지 않고, 끝나면 서버가 보낸 현재 상태를 change 이벤트로 넘깁니다.

  사용 예:
    <LikeButton :target-id="3" :liked="post.is_liked" :count="post.like_cnt" @change="onLike" />
  게시글이 아니면 add와 remove에 요청 함수를 넘깁니다.
-->
<template>
  <button
    type="button"
    :class="['like-button d-inline-flex align-items-center gap-1', { liked }]"
    :aria-pressed="liked"
    :aria-label="`${label} ${count}개`"
    :disabled="sending"
    @click="toggle"
  >
    <svg
      width="22"
      height="22"
      viewBox="0 0 24 24"
      :fill="liked ? 'currentColor' : 'none'"
      stroke="currentColor"
      stroke-width="1.8"
      stroke-linejoin="round"
      aria-hidden="true"
    >
      <path
        d="M12 20.5S3.5 15.6 3.5 9.3A4.8 4.8 0 0 1 12 6.4a4.8 4.8 0 0 1 8.5 2.9c0 6.3-8.5 11.2-8.5 11.2z"
      />
    </svg>
    <span class="small fw-bold">{{ count }}</span>
  </button>
</template>

<script setup>
import { ref } from 'vue'

import { addReaction, removeReaction } from '@/api/community'
import { useToastStore } from '@/stores/toast'

const props = defineProps({
  // 게시글 번호 (add·remove를 넘기면 그 함수가 받을 번호)
  targetId: { type: Number, required: true },
  // 내가 눌렀는지
  liked: { type: Boolean, required: true },
  // 좋아요 수
  count: { type: Number, required: true },
  // 화면 낭독기가 읽을 이름 (나눔 글이면 관심)
  label: { type: String, default: '좋아요' },
  // 누르기·취소 요청 함수 (기본값은 게시글)
  add: { type: Function, default: addReaction },
  remove: { type: Function, default: removeReaction },
})

// change: 요청 함수의 응답 (게시글은 { is_reacted, reaction_cnt })
const emit = defineEmits(['change'])

const toast = useToastStore()
const sending = ref(false)

async function toggle() {
  if (sending.value) return
  sending.value = true
  try {
    const request = props.liked ? props.remove : props.add
    emit('change', await request(props.targetId))
  } catch (error) {
    toast.show(error.message, { type: 'warning' })
  } finally {
    sending.value = false
  }
}
</script>

<style scoped>
/* 누르기 쉬운 44px 높이 */
.like-button {
  min-height: 44px;
  padding: 0 8px;
  border: 0;
  background: none;
  color: var(--bs-secondary-color);
}

.like-button.liked {
  color: var(--color-primary);
}

.like-button:disabled {
  opacity: 0.6;
}
</style>
