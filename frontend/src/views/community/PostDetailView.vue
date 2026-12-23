<!--
  게시글 상세 화면입니다. (COM-04, 로그인 필요)
  삭제된 글과 비공개 글은 서버가 보낸 안내 문구를 그대로 보여 줍니다.
-->
<template>
  <section :class="['post mx-auto', { 'has-photo': post?.images.length > 0 }]">
    <BaseButton variant="outline" size="sm" :to="listLink" class="mb-3">
      {{ post?.share ? '나눔 목록으로' : '피드로' }}
    </BaseButton>

    <!-- 불러오는 중 / 실패 / 내용 -->
    <p v-if="loading" class="text-body-secondary text-center py-5" role="status">
      글을 불러오는 중이에요.
    </p>
    <p v-else-if="errorMessage" class="alert alert-warning" role="alert">{{ errorMessage }}</p>

    <div v-else class="layout">
      <div class="author">
        <AuthorLine :author="post.author" :created-at="post.created_at" />
        <!-- 수정·삭제는 작성자에게만 -->
        <div v-if="post.is_mine" class="d-flex gap-2">
          <BaseButton variant="outline" size="sm" :to="editLink"> 수정 </BaseButton>
          <BaseButton variant="outline" size="sm" @click="isDeleteOpen = true">삭제</BaseButton>
        </div>
      </div>

      <PostImages
        v-if="post.images.length > 0"
        :key="post.post_id"
        class="photo"
        :images="post.images"
        :alt="`${post.author.nickname}님이 올린 사진`"
      />

      <div>
        <ShareInfo
          v-if="post.share"
          :post-id="post.post_id"
          :share="post.share"
          :is-mine="post.is_mine"
          class="mb-3"
          @changed="load(route.params.id)"
        />
        <CompletionBadge v-else :badge="post.feed.completion_badge" class="mb-2" />
        <p v-if="post.content" class="post-content mb-3">{{ post.content }}</p>
        <BadgeTags v-if="post.feed" :tags="post.feed.badge_tags" class="mb-3" />
        <RouterLink
          v-if="post.feed?.recipe"
          :to="{ name: 'recipe-detail', params: { id: post.feed.recipe.recipe_id } }"
          class="small fw-bold"
        >
          {{ post.feed.recipe.recipe_name }} 레시피 보기
        </RouterLink>
        <div class="like-row d-flex align-items-center gap-2 mt-2">
          <LikeButton
            :target-id="post.post_id"
            :liked="post.is_reacted"
            :count="post.reaction_cnt"
            :label="post.share ? '관심' : '좋아요'"
            @change="updateLike"
          />
          <span class="small text-body-secondary">댓글 {{ post.comment_cnt }}</span>
        </div>
      </div>

      <!-- 댓글 (글이 바뀌면 새로 불러오도록 key 지정) -->
      <CommentSection
        :key="post.post_id"
        :post-id="post.post_id"
        @count="post.comment_cnt = $event"
      />
    </div>

    <!-- 삭제 확인 창 -->
    <BaseModal
      :open="isDeleteOpen"
      title="글을 삭제할까요?"
      :closable="!deleting"
      @close="isDeleteOpen = false"
    >
      삭제한 글은 되돌릴 수 없어요.
      <template v-if="post.feed?.recipe_form">레시피 탭에서도 함께 사라져요.</template>
      <template v-if="post.share?.item?.is_active">연결한 재료는 내 재료에 그대로 남아요.</template>
      <template #footer>
        <BaseButton variant="outline" :disabled="deleting" @click="isDeleteOpen = false">
          취소
        </BaseButton>
        <BaseButton variant="danger" :disabled="deleting" @click="remove">삭제</BaseButton>
      </template>
    </BaseModal>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { deletePost, fetchPost } from '@/api/community'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseModal from '@/components/common/BaseModal.vue'
import AuthorLine from '@/components/community/AuthorLine.vue'
import BadgeTags from '@/components/community/BadgeTags.vue'
import CommentSection from '@/components/community/CommentSection.vue'
import CompletionBadge from '@/components/community/CompletionBadge.vue'
import LikeButton from '@/components/community/LikeButton.vue'
import PostImages from '@/components/community/PostImages.vue'
import ShareInfo from '@/components/community/ShareInfo.vue'
import { useToastStore } from '@/stores/toast'

const route = useRoute()
const router = useRouter()
const toast = useToastStore()

const post = ref(null)
const loading = ref(true)
const errorMessage = ref('')
const isDeleteOpen = ref(false)
const deleting = ref(false)

const listLink = computed(() => ({ name: post.value?.share ? 'share' : 'community' }))

// 글 종류마다 수정 양식이 다름
const editLink = computed(() => {
  let name = 'post-edit'
  if (post.value.share) name = 'share-edit'
  else if (post.value.feed.recipe_form) name = 'recipe-post-edit'
  return { name, params: { id: post.value.post_id } }
})

// 주소의 글 번호가 바뀔 때마다 다시 불러옴 (처음 열 때 포함)
watch(() => route.params.id, load, { immediate: true })

async function load(id) {
  // 다른 화면으로 나갈 때도 번호가 바뀌므로 그때는 요청하지 않음
  if (route.name !== 'post-detail') return

  // 거래 상태를 바꾼 뒤 다시 불러올 때는 화면을 그대로 둠 (댓글 입력이 지워지지 않게)
  if (String(post.value?.post_id) !== id) loading.value = true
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

// 좋아요 결과를 화면에 반영
function updateLike(result) {
  post.value.is_reacted = result.is_reacted
  post.value.reaction_cnt = result.reaction_cnt
}

async function remove() {
  deleting.value = true
  try {
    await deletePost(post.value.post_id)
    toast.show('글을 삭제했어요')
    router.replace(listLink.value)
  } catch (error) {
    toast.show(error.message, { type: 'warning' })
  } finally {
    deleting.value = false
    isDeleteOpen.value = false
  }
}
</script>

<style scoped>
.post {
  max-width: 640px;
}

.post.has-photo {
  max-width: 1080px;
}

.author {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
}

/* 사진은 왼쪽 칸을 다 쓰고, 작성자·본문·댓글은 오른쪽에 차례로 */
.has-photo .layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 400px;
  grid-template-rows: auto auto 1fr;
  column-gap: 40px;
}

.has-photo .layout > * {
  grid-column: 2;
}

.has-photo .photo {
  grid-row: 1 / -1;
  grid-column: 1;
  align-self: start;
}

/* 본문의 줄바꿈을 그대로 보여 주고, 긴 영문·주소는 칸 안에서 끊음 */
.post-content {
  line-height: 1.7;
  white-space: pre-line;
  overflow-wrap: anywhere;
}

/* 버튼 안쪽 여백만큼 왼쪽으로 당겨 본문과 줄을 맞춤 */
.like-row {
  margin-left: -8px;
}

/* 좁은 화면: 한 줄로 */
@media (max-width: 991.98px) {
  .has-photo .layout {
    display: block;
  }

  .has-photo .photo {
    margin-bottom: 16px;
  }
}

/* 휴대폰 너비: 사진을 화면 끝까지 */
@media (max-width: 767.98px) {
  .has-photo .photo {
    margin-right: calc(var(--content-padding-x) * -1);
    margin-left: calc(var(--content-padding-x) * -1);
  }
}
</style>
