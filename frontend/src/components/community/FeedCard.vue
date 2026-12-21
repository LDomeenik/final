<!--
  피드 카드 한 장입니다. (COM-01)
  작성자, 대표 사진, 소진 배지, 본문 일부, 연결된 레시피, 좋아요·댓글 수를 보여 줍니다.
-->
<template>
  <article class="card overflow-hidden">
    <AuthorLine :author="post.author" :created-at="post.created_at" class="p-3" />

    <!-- 사진이 없으면 같은 크기의 빈칸 -->
    <img
      v-if="post.thumbnail_url"
      :src="post.thumbnail_url"
      :alt="`${post.author.nickname}님이 올린 요리 사진`"
      loading="lazy"
      class="feed-image"
    />
    <div v-else class="feed-image"></div>

    <div class="card-body">
      <CompletionBadge :badge="post.completion_badge" class="mb-2" />
      <p class="feed-content mb-2">{{ post.content_preview }}</p>
      <RouterLink
        v-if="post.recipe"
        :to="{ name: 'recipe-detail', params: { id: post.recipe.recipe_id } }"
        class="small fw-bold"
      >
        레시피 보기 · {{ post.recipe.recipe_name }}
      </RouterLink>
      <p class="small text-body-secondary mt-2 mb-0">
        좋아요 {{ post.like_cnt }} · 댓글 {{ post.comment_cnt }}
      </p>
    </div>
  </article>
</template>

<script setup>
import AuthorLine from './AuthorLine.vue'
import CompletionBadge from './CompletionBadge.vue'

defineProps({
  // GET /posts/feed/의 results 한 건
  post: { type: Object, required: true },
})
</script>

<style scoped>
/* 대표 사진: 정사각형으로 자름 */
.feed-image {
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
</style>
