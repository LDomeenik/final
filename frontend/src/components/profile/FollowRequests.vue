<!--
  받은 팔로우 요청 목록입니다. (COM-09, 마이페이지) 요청이 없으면 그리지 않습니다.
-->
<template>
  <p v-if="errorMessage" class="alert alert-warning" role="alert">{{ errorMessage }}</p>
  <section
    v-else-if="requests.length > 0"
    id="follow-requests"
    class="card mb-4"
    aria-labelledby="follow-requests-title"
  >
    <div class="card-body p-4">
      <h2 id="follow-requests-title" class="h5 fw-bolder mb-3">받은 팔로우 요청</h2>
      <ul class="list-unstyled d-grid gap-3 mb-0">
        <li v-for="user in requests" :key="user.id" class="d-flex align-items-center gap-2">
          <RouterLink
            :to="{ name: 'user-profile', params: { id: user.id } }"
            class="d-flex align-items-center gap-2 flex-grow-1 fw-bold text-body text-break"
          >
            <UserAvatar :user="user" />
            {{ user.nickname }}
          </RouterLink>
          <BaseButton
            size="sm"
            :disabled="sendingId === user.id"
            :aria-label="`${user.nickname}님의 요청 승인`"
            @click="answer(user, acceptFollowRequest, '승인')"
          >
            승인
          </BaseButton>
          <BaseButton
            variant="outline"
            size="sm"
            :disabled="sendingId === user.id"
            :aria-label="`${user.nickname}님의 요청 거절`"
            @click="answer(user, rejectFollowRequest, '거절')"
          >
            거절
          </BaseButton>
        </li>
      </ul>
      <BaseButton v-if="hasNext" variant="outline" size="sm" block class="mt-3" @click="load">
        더 보기
      </BaseButton>
    </div>
  </section>
</template>

<script setup>
import { ref } from 'vue'

import { acceptFollowRequest, fetchFollowRequests, rejectFollowRequest } from '@/api/users'
import BaseButton from '@/components/common/BaseButton.vue'
import { useToastStore } from '@/stores/toast'

import UserAvatar from './UserAvatar.vue'

// changed: 요청을 처리해 팔로워 수가 바뀌었을 수 있을 때
const emit = defineEmits(['changed'])

const toast = useToastStore()
const requests = ref([])
const nextCursor = ref(null)
const hasNext = ref(false)
const errorMessage = ref('')
const sendingId = ref(null)

load()

async function load() {
  errorMessage.value = ''
  try {
    const data = await fetchFollowRequests(nextCursor.value ?? undefined)
    requests.value.push(...data.results)
    nextCursor.value = data.next
    hasNext.value = data.has_next
  } catch (error) {
    errorMessage.value = error.message
  }
}

async function answer(user, request, label) {
  sendingId.value = user.id
  try {
    await request(user.id)
    toast.show(`${user.nickname}님의 요청을 ${label}했어요`)
  } catch (error) {
    // 그 사이 상대가 취소한 요청이면 목록에서 빼면 됨
    toast.show(error.message, { type: 'warning' })
    if (error.status !== 404) return
  } finally {
    sendingId.value = null
  }
  requests.value.splice(requests.value.indexOf(user), 1)
  emit('changed')
}
</script>
