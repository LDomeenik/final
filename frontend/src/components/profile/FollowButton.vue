<!--
  팔로우 버튼입니다. (COM-09) 상태에 따라 팔로우 / 요청됨 / 팔로잉으로 보입니다.
  요청 중에는 눌리지 않고, 끝나면 서버가 보낸 현재 상태를 change 이벤트로 넘깁니다.
-->
<template>
  <BaseButton
    size="sm"
    :variant="status === 'none' ? 'primary' : 'outline'"
    :disabled="sending"
    :aria-label="`${nickname}님 ${ACTIONS[status]}`"
    @click="toggle"
  >
    {{ LABELS[status] }}
  </BaseButton>
</template>

<script setup>
import { ref } from 'vue'

import { followUser, unfollowUser } from '@/api/users'
import BaseButton from '@/components/common/BaseButton.vue'
import { useToastStore } from '@/stores/toast'

const props = defineProps({
  userId: { type: Number, required: true },
  nickname: { type: String, required: true },
  // none | requested | accepted
  status: { type: String, required: true },
})

// change: { follow_status, follower_cnt }
const emit = defineEmits(['change'])

// 버튼에 보이는 지금 상태와, 누르면 일어나는 일(화면 낭독기용)
const LABELS = { none: '팔로우', requested: '요청됨', accepted: '팔로잉' }
const ACTIONS = { none: '팔로우', requested: '팔로우 요청 취소', accepted: '팔로우 취소' }

const toast = useToastStore()
const sending = ref(false)

async function toggle() {
  sending.value = true
  try {
    const request = props.status === 'none' ? followUser : unfollowUser
    emit('change', await request(props.userId))
  } catch (error) {
    toast.show(error.message, { type: 'warning' })
  } finally {
    sending.value = false
  }
}
</script>
