<!--
  사용자 프로필입니다. (AUTH-05) 다른 사람의 프로필과 마이페이지에서 같이 사용합니다.
  비공개 계정이고 승인된 팔로워가 아니면 점수와 글 대신 안내를 보여 줍니다.
-->
<template>
  <p v-if="loading" class="text-body-secondary text-center py-5" role="status">
    프로필을 불러오는 중이에요.
  </p>
  <p v-else-if="errorMessage" class="alert alert-warning" role="alert">{{ errorMessage }}</p>
  <p v-else-if="profile.is_withdrawn" class="text-body-secondary text-center py-5" role="status">
    탈퇴한 사용자입니다
  </p>

  <div v-else>
    <div class="mb-5">
      <div class="head">
        <UserAvatar :user="profile" size="72px" />
        <div class="info">
          <div class="name-row">
            <h1 class="h4 fw-bolder text-break mb-0">{{ profile.nickname }}</h1>
            <!-- 프로필에 붙인 업적 뱃지 ("뱃지 고르기" 창이나 랭킹 화면의 내 뱃지에서 고름) -->
            <ul
              v-if="profile.badges.length > 0"
              class="badges list-unstyled mb-0"
              aria-label="업적 뱃지"
            >
              <li v-for="badge in profile.badges" :key="badge.code" class="equipped">
                <BadgeIcon :icon="badge.icon" size="26px" />
                <span>
                  {{ badge.name }}
                  <strong v-if="badge.count > 1">{{ badge.count }}회</strong>
                </span>
              </li>
            </ul>
          </div>
          <p v-if="profile.region" class="small text-body-secondary mb-1">
            {{ profile.region.sido_name }} {{ profile.region.sigungu_name }}
          </p>
          <p v-if="profile.bio" class="text-break mb-2">{{ profile.bio }}</p>

          <!-- 팔로워·팔로잉 수: 볼 수 있는 계정이면 눌러서 목록 열기 -->
          <div class="d-flex flex-wrap align-items-center gap-3 mt-2">
            <button
              type="button"
              class="count-button"
              :disabled="!profile.can_view"
              @click="listKind = 'followers'"
            >
              팔로워 <strong>{{ profile.follower_cnt }}</strong>
            </button>
            <button
              type="button"
              class="count-button"
              :disabled="!profile.can_view"
              @click="listKind = 'followings'"
            >
              팔로잉 <strong>{{ profile.following_cnt }}</strong>
            </button>
            <span v-if="profile.can_view">
              이번 주 점수 <strong>{{ profile.this_week_score }}</strong>
            </span>
            <button
              v-if="profile.is_me"
              type="button"
              class="count-button text-primary"
              @click="isBadgeOpen = true"
            >
              뱃지 고르기
            </button>
          </div>
        </div>
        <FollowButton
          v-if="!profile.is_me"
          :user-id="profile.id"
          :nickname="profile.nickname"
          :status="profile.follow_status"
          @change="load(false)"
        />
        <BaseButton v-else variant="outline" size="sm" :to="{ name: 'profile-edit' }">
          프로필 수정
        </BaseButton>
      </div>
    </div>

    <!-- 마이페이지에서만 끼워 넣는 내용 (받은 요청, 공개 설정) -->
    <slot />

    <!-- 글 종류: 나눔 글은 비공개 계정이어도 모두에게 보임 -->
    <div class="d-flex gap-2 mb-3" role="group" aria-label="글 종류">
      <button
        v-for="tab in BOARDS"
        :key="tab.value"
        type="button"
        class="btn btn-sm btn-choice"
        :aria-pressed="board === tab.value"
        @click="board = tab.value"
      >
        {{ tab.label }}
      </button>
    </div>
    <ShareList
      v-if="board === 'share'"
      :fetch-page="fetchSharePage"
      empty-text="아직 올린 나눔 글이 없어요"
    />
    <div v-else-if="!profile.can_view" class="card">
      <div class="card-body text-center py-5">
        <p class="fw-bold mb-1">비공개 계정입니다</p>
        <p class="small text-body-secondary mb-0">
          팔로우 요청이 승인되면 글과 점수를 볼 수 있어요
        </p>
      </div>
    </div>
    <UserPosts v-else :user-id="profile.id" />

    <BadgeEquipModal
      v-if="profile.is_me"
      :open="isBadgeOpen"
      @close="isBadgeOpen = false"
      @changed="load(false)"
    />
    <FollowListModal
      :kind="listKind"
      :user-id="profile.id"
      :is-me="profile.is_me"
      @close="listKind = ''"
      @changed="load(false)"
    />
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'

import { fetchProfile, fetchUserPosts } from '@/api/users'

import BaseButton from '@/components/common/BaseButton.vue'

import BadgeEquipModal from '@/components/badge/BadgeEquipModal.vue'
import BadgeIcon from '@/components/badge/BadgeIcon.vue'

import ShareList from '@/components/community/ShareList.vue'
import { useToastStore } from '@/stores/toast'

import FollowButton from './FollowButton.vue'
import FollowListModal from './FollowListModal.vue'
import UserAvatar from './UserAvatar.vue'
import UserPosts from './UserPosts.vue'

const props = defineProps({
  userId: { type: Number, required: true },
})

// 글 종류 (value: API의 board)
const BOARDS = [
  { label: '피드 글', value: 'feed' },
  { label: '나눔 글', value: 'share' },
]

const toast = useToastStore()
const board = ref('feed')
const profile = ref(null)
const loading = ref(true)
const errorMessage = ref('')
const isBadgeOpen = ref(false)
const listKind = ref('') // 열려 있는 목록: '' | 'followers' | 'followings'

watch(
  () => props.userId,
  () => {
    listKind.value = ''
    board.value = 'feed'
    load(true)
  },
  { immediate: true },
)

// first: 처음 여는 것이면 불러오는 중 표시, 숫자·상태만 다시 맞출 때는 화면을 그대로 둠
async function load(first) {
  const id = props.userId
  if (first) loading.value = true
  try {
    const data = await fetchProfile(id)
    if (id !== props.userId) return
    profile.value = data
    errorMessage.value = ''
  } catch (error) {
    if (id !== props.userId) return
    if (first) {
      errorMessage.value = error.message
    } else {
      toast.show(error.message, { type: 'warning' })
    }
  } finally {
    if (id === props.userId) loading.value = false
  }
}

// 나눔 글 한 페이지 (ShareList가 부름)
function fetchSharePage(cursor) {
  return fetchUserPosts(props.userId, 'share', cursor)
}

// 마이페이지에서 요청을 승인하거나 공개 설정을 바꾼 뒤 숫자를 다시 맞춤
function reload() {
  load(false)
}
defineExpose({ reload })
</script>

<style scoped>
.head {
  display: flex;
  align-items: flex-start;
  gap: 20px;
}

/* 닉네임 옆의 업적 뱃지 (좁으면 아래 줄로) */
.name-row,
.badges {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 12px;
}

.name-row {
  margin-bottom: 4px;
}

.badges {
  gap: 6px;
}

.equipped {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px 3px 3px;
  border-radius: 999px;
  background: var(--color-surface-muted);
  font-size: 13px;
}

.info {
  flex: 1;
  min-width: 0;
}

/* 휴대폰 너비: 버튼을 아래 줄로 내려 닉네임 자리를 넓힘 */
@media (max-width: 767.98px) {
  .head {
    flex-wrap: wrap;
    gap: 14px;
  }

  .head > .btn {
    width: 100%;
  }
}

.count-button {
  min-height: 32px;
  padding: 0;
  border: 0;
  background: none;
  color: inherit;
}

.count-button:not(:disabled):hover {
  text-decoration: underline;
}
</style>
