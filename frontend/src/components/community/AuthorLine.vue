<!--
  작성자 한 줄입니다. (프로필 원 + 닉네임 + 작성 시각)
  피드 카드, 게시글 상세, 댓글에서 사용합니다. 누르면 그 사용자의 프로필로 이동합니다.
-->
<template>
  <div class="d-flex align-items-center gap-2">
    <RouterLink :to="profileLink" tabindex="-1" aria-hidden="true">
      <UserAvatar :user="author" />
    </RouterLink>
    <div>
      <RouterLink :to="profileLink" class="d-block fw-bold text-body">
        {{ author.nickname }}
      </RouterLink>
      <time class="small text-body-secondary" :datetime="createdAt">
        {{ formatDateTime(createdAt) }}
      </time>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

import UserAvatar from '@/components/profile/UserAvatar.vue'
import { formatDateTime } from '@/utils/format'

const props = defineProps({
  // { id, nickname, profile_image_url }
  author: { type: Object, required: true },
  // 작성 시각 (API의 created_at)
  createdAt: { type: String, required: true },
})

const profileLink = computed(() => ({ name: 'user-profile', params: { id: props.author.id } }))
</script>
