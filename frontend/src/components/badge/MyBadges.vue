<!--
  랭킹 화면 오른쪽의 "내 뱃지"입니다. (SCR-03)
  받은 뱃지는 보너스 점수를, 아직인 뱃지는 진행(3/4)을 보여 줍니다.
-->
<template>
  <div class="card">
    <div class="card-body p-4">
      <h2 class="small fw-normal text-body-secondary mb-2">내 뱃지</h2>

      <div v-if="errorMessage" role="alert">
        <p class="small mb-2">{{ errorMessage }}</p>
        <BaseButton variant="outline" size="sm" @click="load">다시 불러오기</BaseButton>
      </div>
      <p v-else-if="!badges" class="small text-body-secondary mb-0" role="status">
        뱃지를 불러오는 중이에요.
      </p>

      <ul v-else class="list-unstyled mb-0">
        <li v-for="badge in badges" :key="badge.code" class="badge-row">
          <BadgeIcon :icon="badge.icon" :locked="!badge.is_earned" />
          <div class="flex-grow-1">
            <p class="fw-bold mb-0">{{ badge.name }}</p>
            <p class="small text-body-secondary mb-0">{{ badge.description }}</p>
          </div>
          <span
            :class="[
              'small text-nowrap',
              badge.is_earned ? 'text-primary fw-bold' : 'text-body-secondary',
            ]"
          >
            {{ statusText(badge) }}
          </span>
        </li>
      </ul>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'

import { fetchBadges } from '@/api/scores'
import BaseButton from '@/components/common/BaseButton.vue'

import BadgeIcon from './BadgeIcon.vue'

const badges = ref(null) // 서버 응답 (불러오는 중이면 null)
const errorMessage = ref('')

load()

async function load() {
  errorMessage.value = ''
  try {
    badges.value = await fetchBadges()
  } catch (error) {
    errorMessage.value = error.message
  }
}

// 오른쪽 글자: 받았으면 점수, 아직이면 진행 (한 번에 되는 뱃지는 "아직")
function statusText({ is_earned: isEarned, bonus_points: points, progress }) {
  if (isEarned) return `획득 · +${points}점`
  if (progress.target === 1) return '아직'
  return `${progress.current}/${progress.target}`
}
</script>

<style scoped>
.badge-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 0;
}

.badge-row + .badge-row {
  border-top: 1px solid var(--color-border);
}
</style>
