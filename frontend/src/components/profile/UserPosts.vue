<!--
  한 사용자의 피드 글 목록입니다. (AUTH-05) 대표 사진을 한 줄에 3장씩 보여 줍니다.
-->
<template>
  <div>
    <ul v-if="posts.length > 0" class="post-grid list-unstyled mb-3">
      <li v-for="post in posts" :key="post.post_id">
        <RouterLink :to="{ name: 'post-detail', params: { id: post.post_id } }">
          <img
            v-if="post.thumbnail_url"
            :src="post.thumbnail_url"
            :alt="post.content_preview || post.recipe?.recipe_name || '요리 사진'"
            loading="lazy"
            class="post-thumbnail"
          />
          <span v-else class="post-thumbnail p-2 small text-body">{{ post.content_preview }}</span>
        </RouterLink>
      </li>
    </ul>

    <p v-if="errorMessage" class="alert alert-warning mb-0" role="alert">{{ errorMessage }}</p>
    <p v-else-if="loading" class="text-body-secondary text-center py-4 mb-0" role="status">
      글을 불러오는 중이에요.
    </p>
    <p
      v-else-if="posts.length === 0"
      class="text-body-secondary text-center py-5 mb-0"
      role="status"
    >
      아직 올린 글이 없어요
    </p>
    <BaseButton v-else-if="hasNext" variant="outline" size="sm" block @click="load">
      더 보기
    </BaseButton>
  </div>
</template>

<script setup>
import { ref } from 'vue'

import { fetchUserPosts } from '@/api/users'
import BaseButton from '@/components/common/BaseButton.vue'

const props = defineProps({
  userId: { type: Number, required: true },
})

const posts = ref([])
const nextCursor = ref(null)
const hasNext = ref(false)
const loading = ref(false)
const errorMessage = ref('')

load()

async function load() {
  loading.value = true
  errorMessage.value = ''
  try {
    const data = await fetchUserPosts(props.userId, 'feed', nextCursor.value ?? undefined)
    posts.value.push(...data.results)
    nextCursor.value = data.next
    hasNext.value = data.has_next
  } catch (error) {
    errorMessage.value = error.message
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.post-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
}

/* 대표 사진: 정사각형으로 자름 */
.post-thumbnail {
  display: block;
  width: 100%;
  aspect-ratio: 1;
  border-radius: 8px;
  object-fit: cover;
  overflow: hidden;
  background: var(--color-avatar-bg);
}
</style>
