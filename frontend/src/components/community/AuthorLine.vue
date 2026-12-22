<!--
  작성자 한 줄입니다. (프로필 원 + 닉네임 + 작성 시각)
  피드 카드, 게시글 상세에서 사용합니다. 프로필 사진이 없으면 닉네임 첫 글자를 보여 줍니다.
-->
<template>
  <div class="d-flex align-items-center gap-2">
    <img v-if="author.profile_image_url" :src="author.profile_image_url" alt="" class="avatar" />
    <span
      v-else
      class="avatar d-flex align-items-center justify-content-center fw-bolder"
      aria-hidden="true"
    >
      {{ initial }}
    </span>
    <div>
      <p class="fw-bold mb-0">{{ author.nickname }}</p>
      <time class="small text-body-secondary" :datetime="createdAt">
        {{ formatDateTime(createdAt) }}
      </time>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

import { formatDateTime } from '@/utils/format'

const props = defineProps({
  // { id, nickname, profile_image_url }
  author: { type: Object, required: true },
  // 작성 시각 (API의 created_at)
  createdAt: { type: String, required: true },
})

// 이모지도 깨지지 않게 글자 단위로 나눔
const initial = computed(() => Array.from(props.author.nickname)[0])
</script>

<style scoped>
.avatar {
  flex-shrink: 0;
  width: 40px;
  height: 40px;
  border-radius: 50%;
  object-fit: cover;
  background: var(--color-avatar-bg);
  color: var(--color-primary-dark);
  font-size: 14px;
}
</style>
