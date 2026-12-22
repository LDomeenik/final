<!--
  커뮤니티 피드 화면입니다. (COM-01, 로그인 필요)
  고른 범위와 탭은 주소(?scope=following&type=brag)에 두어 새로고침해도 남고, 아래로 내리면 다음 10개를 이어서 불러옵니다.
-->
<template>
  <section class="feed mx-auto">
    <div class="d-flex align-items-center justify-content-between mb-3">
      <h1 class="h4 fw-bolder mb-0">커뮤니티</h1>
      <BaseButton size="sm" :to="{ name: 'post-new' }">글쓰기</BaseButton>
    </div>

    <!-- 범위: 전체 글 / 팔로잉 -->
    <ul class="nav nav-underline mb-3" aria-label="글 범위">
      <li v-for="scope in SCOPES" :key="scope.label" class="nav-item">
        <RouterLink
          :to="{ query: { ...route.query, scope: scope.value } }"
          :class="['nav-link', { active: route.query.scope === scope.value }]"
          :aria-current="route.query.scope === scope.value ? 'page' : undefined"
        >
          {{ scope.label }}
        </RouterLink>
      </li>
    </ul>

    <!-- 글 종류 탭 -->
    <div class="d-flex gap-2 mb-3" role="group" aria-label="글 종류">
      <button
        v-for="tab in TABS"
        :key="tab.label"
        type="button"
        :class="['btn btn-sm rounded-pill', isSelected(tab) ? 'btn-primary' : 'btn-white']"
        :aria-pressed="isSelected(tab)"
        @click="selectTab(tab)"
      >
        {{ tab.label }}
      </button>
    </div>

    <!-- 글 목록 -->
    <ul class="list-unstyled d-grid gap-4 mb-4">
      <li v-for="post in posts" :key="post.post_id">
        <FeedCard :post="post" @like="updateLike(post, $event)" />
      </li>
    </ul>

    <!-- 목록 아래 상태: 실패 / 불러오는 중 / 글 없음 / 마지막 -->
    <div v-if="errorMessage" class="alert alert-danger" role="alert">
      <p class="mb-2">{{ errorMessage }}</p>
      <BaseButton variant="outline" size="sm" @click="loadMore">다시 불러오기</BaseButton>
    </div>
    <p v-else-if="loading" class="text-body-secondary text-center py-4" role="status">
      글을 불러오는 중이에요.
    </p>
    <p
      v-else-if="posts.length === 0"
      class="text-body-secondary text-center py-5 mb-0"
      role="status"
    >
      {{
        route.query.scope === 'following'
          ? '팔로우한 사람의 글이 아직 없어요. 전체 글에서 마음에 드는 사람을 팔로우해 보세요.'
          : '아직 올라온 글이 없어요'
      }}
    </p>
    <p v-else-if="!hasNext" class="small text-body-secondary text-center mb-0">마지막 글이에요</p>

    <!-- 화면에 들어오면 다음 글을 불러오는 자리 -->
    <div ref="bottom" aria-hidden="true"></div>
  </section>
</template>

<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { fetchFeed } from '@/api/community'
import BaseButton from '@/components/common/BaseButton.vue'
import FeedCard from '@/components/community/FeedCard.vue'

const route = useRoute()
const router = useRouter()

// 글 범위 (value: API의 scope, 전체는 보내지 않음)
const SCOPES = [
  { label: '전체 글', value: undefined },
  { label: '팔로잉', value: 'following' },
]

// 글 종류 탭 (value: API의 type, 전체는 보내지 않음)
const TABS = [
  { label: '전체', value: undefined },
  { label: '자랑', value: 'brag' },
  { label: '레시피', value: 'recipe' },
]

const posts = ref([])
const nextCursor = ref(null) // 다음 글을 부를 때 보낼 값
const hasNext = ref(true)
const loading = ref(false)
const errorMessage = ref('')
const bottom = ref(null) // 목록 맨 아래 자리

let requestId = 0 // 탭을 바꾸면 늘려서, 이전 탭의 늦은 응답을 버림
let observer = null

// 범위나 탭이 바뀔 때마다 처음부터 다시 불러옴 (처음 열 때 포함)
watch(() => [route.query.scope, route.query.type], reset, { immediate: true })

function reset() {
  // 다른 화면으로 나갈 때도 주소가 바뀌므로 그때는 요청하지 않음
  if (route.name !== 'community') return

  requestId += 1
  posts.value = []
  nextCursor.value = null
  hasNext.value = true
  loading.value = false
  loadMore()
}

async function loadMore() {
  if (loading.value || !hasNext.value) return

  const id = requestId
  loading.value = true
  errorMessage.value = ''
  try {
    const data = await fetchFeed({
      scope: route.query.scope,
      type: route.query.type,
      cursor: nextCursor.value ?? undefined,
    })
    if (id !== requestId) return
    posts.value.push(...data.results)
    nextCursor.value = data.next
    hasNext.value = data.has_next
  } catch (error) {
    if (id !== requestId) return
    errorMessage.value = error.message
  } finally {
    if (id === requestId) loading.value = false
  }

  // 글이 짧아 맨 아래 자리가 계속 화면 안에 있으면 관찰 알림이 다시 오지 않으므로 새로 관찰
  await nextTick()
  if (id === requestId && !errorMessage.value) watchBottom()
}

// 맨 아래 자리가 화면 가까이 오면 다음 글을 불러옴
function watchBottom() {
  if (!observer || !bottom.value) return
  observer.unobserve(bottom.value)
  observer.observe(bottom.value)
}

onMounted(() => {
  observer = new IntersectionObserver(
    (entries) => {
      // 실패한 뒤에는 자동으로 다시 부르지 않고 버튼으로만 (같은 오류가 반복되지 않게)
      if (entries[0].isIntersecting && !errorMessage.value) loadMore()
    },
    { rootMargin: '400px' },
  )
  watchBottom()
})
onBeforeUnmount(() => observer.disconnect())

// 좋아요 결과를 카드에 반영
function updateLike(post, result) {
  post.is_liked = result.is_reacted
  post.like_cnt = result.reaction_cnt
}

function isSelected(tab) {
  return route.query.type === tab.value
}

function selectTab(tab) {
  router.push({ query: { ...route.query, type: tab.value } })
}
</script>

<style scoped>
/* 인스타그램처럼 한 줄에 카드 하나 */
.feed {
  max-width: 560px;
}
</style>
