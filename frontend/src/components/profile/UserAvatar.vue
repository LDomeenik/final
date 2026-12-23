<!--
  프로필 원입니다. 프로필 사진이 없으면 닉네임 첫 글자를 보여 줍니다.
  글·댓글의 작성자 줄, 프로필, 팔로워 목록에서 사용합니다.
-->
<template>
  <img
    v-if="user.profile_image_url"
    :src="user.profile_image_url"
    alt=""
    class="avatar"
    :style="{ width: size, height: size }"
  />
  <span
    v-else
    class="avatar d-flex align-items-center justify-content-center fw-bolder"
    :style="{ width: size, height: size }"
    aria-hidden="true"
  >
    {{ initial }}
  </span>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  // { nickname, profile_image_url }
  user: { type: Object, required: true },
  // 지름
  size: { type: String, default: '40px' },
})

// 이모지도 깨지지 않게 글자 단위로 나눔
const initial = computed(() => Array.from(props.user.nickname)[0])
</script>

<style scoped>
.avatar {
  flex-shrink: 0;
  border-radius: 50%;
  object-fit: cover;
  background: var(--color-avatar-bg);
  color: var(--color-primary-dark);
  font-size: 14px;
}
</style>
