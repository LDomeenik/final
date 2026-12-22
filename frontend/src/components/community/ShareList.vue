<!--
  나눔 글 목록입니다. (COM-05) 나눔 게시판과 프로필에서 같이 사용합니다.
  조건이 바뀌면 key를 바꿔 처음부터 다시 불러옵니다.

  사용 예: <ShareList :key="filterKey" :fetch-page="fetchPage" />
-->
<template>
  <div>
    <ul v-if="posts.length > 0" class="list-unstyled card mb-3">
      <li v-for="post in posts" :key="post.post_id" class="share-row">
        <RouterLink
          :to="{ name: 'post-detail', params: { id: post.post_id } }"
          class="d-flex gap-3 p-3 text-body"
        >
          <img
            v-if="post.thumbnail_url"
            :src="post.thumbnail_url"
            alt=""
            loading="lazy"
            class="thumbnail"
          />
          <span
            v-else
            class="thumbnail d-flex align-items-center justify-content-center small text-body-secondary"
          >
            사진 없음
          </span>
          <span class="flex-grow-1 d-flex flex-column gap-1">
            <span :class="['fw-bold text-break', { done: post.trade_status === 'done' }]">
              {{ post.title }}
            </span>
            <span class="small text-body-secondary">
              {{ post.region.sido_name }} {{ post.region.sigungu_name }} ·
              {{ formatDateTime(post.created_at) }}
            </span>
            <span class="d-flex align-items-center gap-2 small mt-auto">
              <span :class="['badge', findOption(TRADE_STATUSES, post.trade_status).badge]">
                {{ findOption(TRADE_STATUSES, post.trade_status).label }}
              </span>
              <span>{{ findOption(SHARE_TYPES, post.share_type).label }}</span>
              <span class="ms-auto text-body-secondary">
                관심 {{ post.interest_cnt }} · 댓글 {{ post.comment_cnt }}
              </span>
            </span>
          </span>
        </RouterLink>
      </li>
    </ul>

    <!-- 목록 아래 상태: 실패 / 불러오는 중 / 글 없음 / 더 보기 -->
    <div v-if="errorMessage" class="alert alert-warning mb-0" role="alert">
      <p class="mb-2">{{ errorMessage }}</p>
      <BaseButton variant="outline" size="sm" @click="load">다시 불러오기</BaseButton>
    </div>
    <p v-else-if="loading" class="text-body-secondary text-center py-4 mb-0" role="status">
      글을 불러오는 중이에요.
    </p>
    <p
      v-else-if="posts.length === 0"
      class="text-body-secondary text-center py-5 mb-0"
      role="status"
    >
      {{ emptyText }}
    </p>
    <BaseButton v-else-if="hasNext" variant="outline" size="sm" block @click="load">
      더 보기
    </BaseButton>
  </div>
</template>

<script setup>
import { ref } from 'vue'

import BaseButton from '@/components/common/BaseButton.vue'
import { formatDateTime } from '@/utils/format'
import { SHARE_TYPES, TRADE_STATUSES, findOption } from '@/utils/share'

const props = defineProps({
  // 한 페이지를 불러오는 함수: (cursor) => { results, next, has_next }
  fetchPage: { type: Function, required: true },
  emptyText: { type: String, default: '아직 올라온 나눔 글이 없어요' },
})

const posts = ref([])
const nextCursor = ref(undefined)
const hasNext = ref(false)
const loading = ref(false)
const errorMessage = ref('')

load()

async function load() {
  loading.value = true
  errorMessage.value = ''
  try {
    const data = await props.fetchPage(nextCursor.value)
    posts.value.push(...data.results)
    nextCursor.value = data.next ?? undefined
    hasNext.value = data.has_next
  } catch (error) {
    errorMessage.value = error.message
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.share-row + .share-row {
  border-top: 1px solid var(--bs-border-color);
}

.thumbnail {
  flex: none;
  width: 96px;
  height: 96px;
  border-radius: 8px;
  object-fit: cover;
  background: var(--color-surface-muted);
}

/* 거래가 끝난 글은 흐리게 */
.done {
  color: var(--bs-secondary-color);
}
</style>
