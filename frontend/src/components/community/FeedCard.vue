<!--
  피드 카드 한 장입니다. (COM-01)
  작성자, 대표 사진, 소진 배지, 본문 일부, 연결된 레시피, 좋아요·댓글 수를 보여 줍니다.
-->
<template>
  <article class="card overflow-hidden">
    <AuthorLine :author="post.author" :created-at="post.created_at" class="p-3" />

    <!-- 사진과 본문을 누르면 상세로 (사진이 없으면 같은 크기의 빈칸) -->
    <RouterLink :to="detailLink">
      <img
        v-if="post.thumbnail_url"
        :src="post.thumbnail_url"
        :alt="`${post.author.nickname}님이 올린 요리 사진`"
        loading="lazy"
        class="feed-image"
      />
      <div v-else class="feed-image"></div>
    </RouterLink>

    <div class="card-body">
      <CompletionBadge :badge="post.completion_badge" class="mb-2" />
      <RouterLink
        v-if="post.content_preview"
        :to="detailLink"
        class="feed-content d-block text-body mb-2"
      >
        {{ post.content_preview }}
      </RouterLink>
      <RouterLink
        v-if="post.recipe"
        :to="{ name: 'recipe-detail', params: { id: post.recipe.recipe_id } }"
        class="small fw-bold"
      >
        레시피 보기 · {{ post.recipe.recipe_name }}
      </RouterLink>
      <div class="like-row d-flex align-items-center gap-2 mt-2">
        <LikeButton
          :target-id="post.post_id"
          :liked="post.is_liked"
          :count="post.like_cnt"
          @change="emit('like', $event)"
        />
        <RouterLink :to="detailLink" class="small text-body-secondary">
          댓글 {{ post.comment_cnt }}
        </RouterLink>
      </div>
    </div>
  </article>
</template>

<script setup>
import { computed } from 'vue'

import AuthorLine from './AuthorLine.vue'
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
/* 대표 사진: 정사각형으로 자름 */
.feed-image {
  display: block;
  width: 100%;
  aspect-ratio: 1;
  object-fit: cover;
  background: var(--color-avatar-bg);
}

/* 본문의 줄바꿈을 그대로 보여 주고, 긴 영문·주소는 카드 안에서 끊음 */
.feed-content {
  white-space: pre-line;
  overflow-wrap: anywhere;
}

/* 버튼 안쪽 여백만큼 왼쪽으로 당겨 본문과 줄을 맞춤 */
.like-row {
  margin-left: -8px;
}
</style>
