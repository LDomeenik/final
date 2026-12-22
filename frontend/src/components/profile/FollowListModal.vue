<!--
  팔로워·팔로잉 목록 창입니다. (COM-09)
  내 팔로워 목록이면 팔로워를 삭제할 수 있습니다.
-->
<template>
  <BaseModal :open="kind !== ''" :title="TITLES[kind]" scrollable @close="emit('close')">
    <ul class="list-unstyled d-grid gap-3 mb-0">
      <li v-for="user in users" :key="user.id" class="d-flex align-items-center gap-2">
        <RouterLink
          :to="{ name: 'user-profile', params: { id: user.id } }"
          class="d-flex align-items-center gap-2 flex-grow-1 fw-bold text-body text-break"
          @click="emit('close')"
        >
          <UserAvatar :user="user" />
          {{ user.nickname }}
        </RouterLink>
        <FollowButton
          v-if="!user.is_me"
          :user-id="user.id"
          :nickname="user.nickname"
          :status="user.follow_status"
          @change="updateStatus(user, $event)"
        />
        <BaseButton
          v-if="isMe && kind === 'followers'"
          variant="outline"
          size="sm"
          :disabled="removingId === user.id"
          :aria-label="`${user.nickname}님을 팔로워에서 삭제`"
          @click="remove(user)"
        >
          삭제
        </BaseButton>
      </li>
    </ul>

    <!-- 목록 아래 상태: 실패 / 불러오는 중 / 없음 / 더 보기 -->
    <p v-if="errorMessage" class="alert alert-warning mt-3 mb-0" role="alert">{{ errorMessage }}</p>
    <p v-else-if="loading" class="text-body-secondary text-center my-3" role="status">
      불러오는 중이에요.
    </p>
    <p v-else-if="users.length === 0" class="text-body-secondary text-center my-3" role="status">
      {{ kind === 'followers' ? '아직 팔로워가 없어요' : '아직 팔로우한 사람이 없어요' }}
    </p>
    <BaseButton v-else-if="hasNext" variant="outline" size="sm" block class="mt-3" @click="load">
      더 보기
    </BaseButton>
  </BaseModal>
</template>

<script setup>
import { ref, watch } from 'vue'

import { fetchFollowList, removeFollower } from '@/api/users'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseModal from '@/components/common/BaseModal.vue'
import { useToastStore } from '@/stores/toast'

import FollowButton from './FollowButton.vue'
import UserAvatar from './UserAvatar.vue'

const props = defineProps({
  // 목록 주인
  userId: { type: Number, required: true },
  isMe: { type: Boolean, default: false },
  // '' (닫힘) | 'followers' | 'followings'
  kind: { type: String, default: '' },
})

// changed: 팔로워·팔로잉 수가 바뀌었을 때
const emit = defineEmits(['close', 'changed'])

const TITLES = { followers: '팔로워', followings: '팔로잉' }

const toast = useToastStore()
const users = ref([])
const nextCursor = ref(null)
const hasNext = ref(false)
const loading = ref(false)
const errorMessage = ref('')
const removingId = ref(null)

let requestId = 0 // 목록을 바꿔 열면 늘려서, 이전 목록의 늦은 응답을 버림

// 열 때마다 처음부터 다시 불러옴
watch(
  () => props.kind,
  (kind) => {
    if (kind === '') return
    requestId += 1
    users.value = []
    nextCursor.value = null
    hasNext.value = false
    load()
  },
)

async function load() {
  const id = requestId
  loading.value = true
  errorMessage.value = ''
  try {
    const data = await fetchFollowList(props.userId, props.kind, nextCursor.value ?? undefined)
    if (id !== requestId) return
    users.value.push(...data.results)
    nextCursor.value = data.next
    hasNext.value = data.has_next
  } catch (error) {
    if (id === requestId) errorMessage.value = error.message
  } finally {
    if (id === requestId) loading.value = false
  }
}

function updateStatus(user, result) {
  user.follow_status = result.follow_status
  emit('changed')
}

async function remove(user) {
  removingId.value = user.id
  try {
    await removeFollower(user.id)
    users.value.splice(users.value.indexOf(user), 1)
    toast.show(`${user.nickname}님을 팔로워에서 삭제했어요`)
    emit('changed')
  } catch (error) {
    toast.show(error.message, { type: 'warning' })
  } finally {
    removingId.value = null
  }
}
</script>
