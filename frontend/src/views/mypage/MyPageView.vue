<!--
  마이페이지 화면입니다. (AUTH-05)
  내 프로필에 이번 주 점수(SCR-02), 최근 완료한 요리(INV-07), 받은 팔로우 요청, 계정 공개 설정, 비밀번호 변경, 로그아웃, 탈퇴를 더해 보여 줍니다.
-->
<template>
  <section class="mypage mx-auto">
    <p v-if="errorMessage" class="alert alert-warning" role="alert">{{ errorMessage }}</p>

    <UserProfile v-if="auth.user" :key="profileKey" ref="profile" :user-id="auth.user.id">
      <div class="panels">
        <WeeklyScoreCard />
        <div>
          <RecentCookingCard @cancelled="profileKey += 1" />
          <FollowRequests :key="requestsKey" @changed="profile.reload()" />

          <!-- 공개 설정은 내 정보 전체를 받은 뒤에 (로그인 직후의 사용자 정보에는 공개 여부가 없음) -->
          <div v-if="isLoaded" class="card mb-4">
            <div class="card-body">
              <h2 class="h5 fw-bolder mb-3">계정 공개</h2>
              <div class="form-check form-switch">
                <input
                  id="is-public"
                  class="form-check-input"
                  type="checkbox"
                  role="switch"
                  :checked="auth.user.is_public"
                  :disabled="saving"
                  aria-describedby="is-public-help"
                  @click.prevent="onSwitch"
                />
                <label class="form-check-label fw-bold" for="is-public">공개 계정</label>
              </div>
              <p id="is-public-help" class="small text-body-secondary mt-2 mb-0">
                {{
                  auth.user.is_public
                    ? '누구나 내 피드 글과 점수를 볼 수 있어요.'
                    : '승인한 팔로워만 내 피드 글과 점수를 볼 수 있어요.'
                }}
              </p>
            </div>
          </div>
        </div>
      </div>
    </UserProfile>

    <div class="card mt-5">
      <div class="card-body">
        <h2 class="h5 fw-bolder mb-3">계정</h2>
        <div class="d-flex flex-wrap gap-2">
          <!-- 소셜로 가입한 계정은 비밀번호가 없음 -->
          <BaseButton
            v-if="auth.user?.has_password"
            variant="outline"
            size="sm"
            @click="isPasswordOpen = true"
          >
            비밀번호 변경
          </BaseButton>
          <BaseButton variant="outline" size="sm" @click="onLogout">로그아웃</BaseButton>
          <BaseButton
            variant="outline"
            size="sm"
            :disabled="!auth.user"
            @click="isWithdrawOpen = true"
          >
            회원 탈퇴
          </BaseButton>
        </div>
      </div>
    </div>

    <PasswordChangeModal v-if="isPasswordOpen" @close="isPasswordOpen = false" />
    <WithdrawModal v-if="isWithdrawOpen" @close="isWithdrawOpen = false" />

    <!-- 공개로 바꿀 때: 받은 요청이 있으면 자동 승인된다고 미리 확인 -->
    <BaseModal
      :open="isConfirmOpen"
      title="공개 계정으로 바꿀까요?"
      :closable="!saving"
      @close="isConfirmOpen = false"
    >
      누구나 내 피드 글과 점수를 볼 수 있게 되고, 받은 팔로우 요청은 모두 승인돼요.
      <template #footer>
        <BaseButton variant="outline" :disabled="saving" @click="isConfirmOpen = false">
          취소
        </BaseButton>
        <BaseButton :disabled="saving" @click="changeVisibility(true)">공개로 바꾸기</BaseButton>
      </template>
    </BaseModal>
  </section>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'

import { loadMe, logout } from '@/api/auth'
import { updateVisibility } from '@/api/users'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseModal from '@/components/common/BaseModal.vue'
import FollowRequests from '@/components/profile/FollowRequests.vue'
import PasswordChangeModal from '@/components/profile/PasswordChangeModal.vue'
import UserProfile from '@/components/profile/UserProfile.vue'
import WithdrawModal from '@/components/profile/WithdrawModal.vue'
import RecentCookingCard from '@/components/recipe/RecentCookingCard.vue'
import WeeklyScoreCard from '@/components/score/WeeklyScoreCard.vue'
import { useAuthStore } from '@/stores/auth'
import { useToastStore } from '@/stores/toast'

const router = useRouter()
const auth = useAuthStore()
const toast = useToastStore()

const profile = ref(null)
const isLoaded = ref(false)
const errorMessage = ref('')
const isConfirmOpen = ref(false)
const isPasswordOpen = ref(false)
const isWithdrawOpen = ref(false)
const saving = ref(false)
const requestsKey = ref(0) // 늘리면 받은 요청 목록을 다시 불러옴
const profileKey = ref(0) // 늘리면 프로필·점수·글을 모두 다시 불러옴 (요리 완료를 취소했을 때)

load()

async function load() {
  try {
    await loadMe()
    isLoaded.value = true
  } catch (error) {
    errorMessage.value = error.message
  }
}

// 비공개 → 공개는 되돌리기 어려운 변화(자동 승인)가 있어 먼저 확인
function onSwitch() {
  if (auth.user.is_public) {
    changeVisibility(false)
  } else {
    isConfirmOpen.value = true
  }
}

async function changeVisibility(isPublic) {
  saving.value = true
  try {
    const data = await updateVisibility(isPublic)
    let message = isPublic ? '공개 계정으로 바꿨어요' : '비공개 계정으로 바꿨어요'
    if (data.auto_accepted_cnt > 0) message += `. 요청 ${data.auto_accepted_cnt}개를 승인했어요`
    toast.show(message, { type: 'success' })
    requestsKey.value += 1
    profile.value.reload()
  } catch (error) {
    toast.show(error.message, { type: 'warning' })
  } finally {
    saving.value = false
    isConfirmOpen.value = false
  }
}

async function onLogout() {
  try {
    await logout()
  } finally {
    // 서버 요청이 실패해도 토큰은 이미 지워졌으므로 레시피 화면으로 (비회원도 볼 수 있는 화면)
    router.push({ name: 'recipes' })
  }
}
</script>

<style scoped>
.mypage {
  max-width: 960px;
}

/* 넓은 화면: 점수는 왼쪽, 최근 요리와 공개 설정은 오른쪽 */
.panels {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 0 56px;
  margin-bottom: 24px;
}

.panels .card {
  margin-bottom: 40px !important;
}

@media (max-width: 767.98px) {
  .panels {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
