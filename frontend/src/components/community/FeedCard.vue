<!--
  피드 카드 한 장입니다. (COM-01)
  작성자, 대표 사진, 소진 배지, 본문 일부, 연결된 레시피, 좋아요·댓글 수를 보여 줍니다.
-->
<template>
  <article>
    <AuthorLine :author="post.author" :created-at="post.created_at" class="mb-2" />

    <!-- 사진을 누르면 상세로 (사진이 없으면 같은 크기의 칸에 본문을 크게) -->
    <RouterLink :to="detailLink">
      <img
        v-if="post.thumbnail_url"
        :src="post.thumbnail_url"
        :alt="`${post.author.nickname}님이 올린 요리 사진`"
        loading="lazy"
        class="feed-image"
      />
      <p v-else class="feed-image feed-note">{{ post.content_preview }}</p>
    </RouterLink>

    <div class="actions">
      <LikeButton
        :target-id="post.post_id"
        :liked="post.is_liked"
        :count="post.like_cnt"
        @change="emit('like', $event)"
      />
      <RouterLink :to="detailLink" class="comments">댓글 {{ post.comment_cnt }}</RouterLink>
      <CompletionBadge :badge="post.completion_badge" class="ms-auto" />
    </div>
    <RouterLink
      v-if="post.content_preview && post.thumbnail_url"
      :to="detailLink"
      class="feed-content text-body"
    >
      {{ post.content_preview }}
    </RouterLink>
    <BadgeTags :tags="post.badge_tags" class="mb-1" />
    <RouterLink
      v-if="post.recipe"
      :to="{ name: 'recipe-detail', params: { id: post.recipe.recipe_id } }"
      class="small fw-bold"
    >
      {{ post.recipe.recipe_name }} 레시피 보기
    </RouterLink>
  </article>
</template>

<script setup>
import { computed } from 'vue'

import AuthorLine from './AuthorLine.vue'
import BadgeTags from './BadgeTags.vue'
import CompletionBadge from './CompletionBadge.vue'
import LikeButton from './LikeButton.vue'

const props = defineProps({
  // GET /posts/feed/의 results 한 건
  post: { type: Object, required: true },
})

// like: 좋아요를 누르거나 취소한 뒤의 상태 { is_reacted, reaction_cnt }
const emit = defineEmits(['like'])

const detailLink = computed(() => ({
  name: 'post-detail',
  params: { id: props.post.post_id },
}))
</script>

<style scoped>
/* 대표 사진: 글까지 한눈에 들어오게 가로로 긴 비율로 자름 */
.feed-image {
  display: block;
  width: 100%;
  aspect-ratio: 4 / 3;
  border-radius: var(--radius-md);
  object-fit: cover;
  background: var(--color-surface-muted);
}

/* 사진 없는 글: 메모지처럼 본문을 보여 줌 */
.feed-note {
  overflow: hidden;
  margin: 0;
  padding: 24px;
  background: var(--color-butter);
  color: var(--color-text);
  font-size: 18px;
  font-weight: 600;
  line-height: 1.6;
  white-space: pre-line;
  overflow-wrap: anywhere;
}

.actions {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 2px 0 2px -8px; /* 버튼 안쪽 여백만큼 당겨 사진과 줄을 맞춤 */
}

.comments {
  padding: 8px 0;
  color: var(--color-text-muted);
  font-size: 13px;
  font-weight: 700;
}

/* 본문은 두 줄까지 (전체는 상세에서) */
.feed-content {
  display: -webkit-box;
  overflow: hidden;
  margin-bottom: 4px;
  overflow-wrap: anywhere;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

/* 휴대폰 너비: 사진을 화면 끝까지, 정사각형으로 */
@media (max-width: 767.98px) {
  .feed-image {
    width: calc(100% + var(--content-padding-x) * 2);
    max-width: none;
    aspect-ratio: 1;
    margin: 0 calc(var(--content-padding-x) * -1);
    border-radius: 0;
  }
}
</style>
