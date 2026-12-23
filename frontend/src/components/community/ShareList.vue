<!--
  나눔 글 목록입니다. (COM-05) 나눔 게시판과 프로필에서 같이 사용합니다.
  조건이 바뀌면 key를 바꿔 처음부터 다시 불러옵니다.

  사용 예: <ShareList :key="filterKey" :fetch-page="fetchPage" />
-->
<template>
  <div>
    <ul v-if="posts.length > 0" class="shares list-unstyled mb-4">
      <li v-for="post in posts" :key="post.post_id">
        <RouterLink
          :to="{ name: 'post-detail', params: { id: post.post_id } }"
          :class="['share text-body', { 'is-done': post.trade_status === 'done' }]"
        >
          <img
            v-if="post.thumbnail_url"
            :src="post.thumbnail_url"
            alt=""
            loading="lazy"
            class="thumbnail"
          />
          <span v-else class="thumbnail no-photo">사진 없음</span>
          <span class="text">
            <span class="title">{{ post.title }}</span>
            <span class="meta">
              {{ post.region.sido_name }} {{ post.region.sigungu_name }}
              <time :datetime="post.created_at">{{ formatDateTime(post.created_at) }}</time>
            </span>
            <span class="state">
              <span :class="['badge', findOption(TRADE_STATUSES, post.trade_status).badge]">
                {{ findOption(TRADE_STATUSES, post.trade_status).label }}
              </span>
              <span>{{ findOption(SHARE_TYPES, post.share_type).label }}</span>
              <span class="counts">
                <span>관심 {{ post.interest_cnt }}</span>
                <span>댓글 {{ post.comment_cnt }}</span>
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
/* 놓인 칸의 너비에 맞춰 한 줄에 들어가는 만큼 */
.shares {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 36px 12px;
}

.share {
  display: block;
}

.thumbnail {
  display: block;
  width: 100%;
  aspect-ratio: 1;
  object-fit: cover;
  background: var(--color-surface-muted);
}

.no-photo {
  display: grid;
  place-items: center;
  color: var(--color-text-muted);
  font-size: 14px;
}

.text {
  display: block;
  margin-top: 12px;
}

.title {
  display: block;
  font-size: 16px;
  font-weight: 700;
  line-height: 1.4;
  overflow-wrap: anywhere;
}

.meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0 8px;
  color: var(--color-text-muted);
  font-size: 13px;
}

.state {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 8px;
  margin-top: 8px;
  font-size: 13px;
}

.counts {
  display: flex;
  gap: 8px;
  margin-left: auto;
  color: var(--color-text-muted);
}

/* 거래가 끝난 글은 흐리게 */
.is-done .title {
  color: var(--color-text-muted);
}

.is-done .thumbnail {
  opacity: 0.55;
}

/* 휴대폰 너비: 작은 사진 옆에 글 */
@media (max-width: 767.98px) {
  .shares {
    grid-template-columns: minmax(0, 1fr);
    gap: 20px;
  }

  .share {
    display: grid;
    grid-template-columns: 108px minmax(0, 1fr);
    gap: 14px;
  }

  .text {
    display: flex;
    flex-direction: column;
    margin-top: 0;
  }

  .state {
    margin-top: auto;
  }
}
</style>
