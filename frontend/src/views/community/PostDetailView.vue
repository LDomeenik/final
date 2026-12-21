<!--
  게시글 상세 화면입니다. (COM-04, 로그인 필요)
  삭제된 글과 비공개 글은 서버가 보낸 안내 문구를 그대로 보여 줍니다.
-->
<template>
  <section class="post mx-auto">
    <BaseButton variant="outline" size="sm" :to="{ name: 'community' }" class="mb-3">
      피드로
    </BaseButton>

    <!-- 불러오는 중 / 실패 / 내용 -->
    <p v-if="loading" class="text-body-secondary text-center py-5" role="status">
      글을 불러오는 중이에요.
    </p>
    <p v-else-if="errorMessage" class="alert alert-warning" role="alert">{{ errorMessage }}</p>

    <article v-else class="card overflow-hidden">
      <AuthorLine :author="post.author" :created-at="post.created_at" class="p-3" />

      <PostImages
        v-if="post.images.length > 0"
        :key="post.post_id"
        :images="post.images"
        :alt="`${post.author.nickname}님이 올린 요리 사진`"
      />

      <div class="card-body">
        <CompletionBadge :badge="post.feed.completion_badge" class="mb-2" />
        <p class="post-content mb-3">{{ post.content }}</p>
        <RouterLink
          v-if="post.feed.recipe"
          :to="{ name: 'recipe-detail', params: { id: post.feed.recipe.recipe_id } }"
          class="small fw-bold"
        >
          레시피 보기 · {{ post.feed.recipe.recipe_name }}
        </RouterLink>
        <p class="small text-body-secondary mt-2 mb-0">
          좋아요 {{ post.reaction_cnt }} · 댓글 {{ post.comment_cnt }}
        </p>
      </div>
    </article>
  </section>
</template>

<script setup>
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import { fetchPost } from '@/api/community'
import BaseButton from '@/components/common/BaseButton.vue'
import AuthorLine from '@/components/community/AuthorLine.vue'
import CompletionBadge from '@/components/community/CompletionBadge.vue'
import PostImages from '@/components/community/PostImages.vue'

const route = useRoute()

const post = ref(null)
const loading = ref(true)
const errorMessage = ref('')

// 주소의 글 번호가 바뀔 때마다 다시 불러옴 (처음 열 때 포함)
watch(() => route.params.id, load, { immediate: true })

async function load(id) {
  // 다른 화면으로 나갈 때도 번호가 바뀌므로 그때는 요청하지 않음
  if (route.name !== 'post-detail') return

  loading.value = true
  errorMessage.value = ''
  try {
    const data = await fetchPost(id)
    if (id !== route.params.id) return
    post.value = data
  } catch (error) {
    if (id !== route.params.id) return
    errorMessage.value = error.message
  } finally {
    if (id === route.params.id) loading.value = false
  }
}
</script>

<style scoped>
.post {
  max-width: 640px;
}

/* 본문의 줄바꿈을 그대로 보여 주고, 긴 영문·주소는 카드 안에서 끊음 */
.post-content {
  white-space: pre-line;
  overflow-wrap: anywhere;
}
</style>
