<!--
  내 뱃지 도감입니다. (SCR-03, 랭킹 화면)
  레시피·기능·업적으로 나눠 못 받은 뱃지도 진행과 함께 보여 주고, 누르면 조건을 설명합니다.
  받은 업적 뱃지는 설명 창에서 프로필에 붙이거나 뺄 수 있습니다. (3개까지)
-->
<template>
  <section>
    <div class="d-flex align-items-baseline justify-content-between mb-2">
      <h2 class="h5 mb-0">내 뱃지</h2>
      <span v-if="badges" class="small text-body-secondary">
        {{ badges.length }}개 중 {{ badges.filter(hasEarned).length }}개 모음
      </span>
    </div>

    <div v-if="errorMessage" role="alert">
      <p class="small mb-2">{{ errorMessage }}</p>
      <BaseButton variant="outline" size="sm" @click="load">다시 불러오기</BaseButton>
    </div>
    <p v-else-if="!badges" class="small text-body-secondary mb-0" role="status">
      뱃지를 불러오는 중이에요.
    </p>

    <template v-else>
      <div v-for="group in groups" :key="group.value" class="mb-4">
        <h3 class="group-title">{{ group.label }}</h3>
        <p class="small text-body-secondary mb-2">{{ group.note }}</p>
        <ul class="tiles list-unstyled mb-0">
          <li v-for="badge in group.badges" :key="badge.code">
            <BadgeTile
              :badge="badge"
              :status="statusText(badge)"
              :selected="isEquipped(badge)"
              @click="openBadge(badge)"
            />
          </li>
        </ul>
      </div>
    </template>

    <!-- 뱃지 설명 -->
    <BaseModal
      :open="isOpen"
      :title="selected?.name"
      width="380px"
      :closable="!isSaving"
      @close="isOpen = false"
    >
      <div v-if="selected" class="text-center">
        <BadgeIcon :icon="selected.icon" size="80px" :locked="!hasEarned(selected)" />
        <p class="mt-3 mb-1">{{ selected.description }}</p>
        <p class="small text-body-secondary mb-0">{{ detailText(selected) }}</p>

        <template v-if="selected.category === 'achievement' && hasEarned(selected)">
          <BaseButton
            class="mt-4"
            block
            :variant="isEquipped(selected) ? 'outline' : 'primary'"
            :disabled="isSaving || isFull"
            @click="toggleEquip(selected)"
          >
            {{ isEquipped(selected) ? '프로필에서 빼기' : '프로필에 붙이기' }}
          </BaseButton>
          <p v-if="isFull" class="small text-body-secondary mt-2 mb-0">
            {{ MAX_EQUIPPED }}개까지 붙일 수 있어요. 붙인 뱃지를 먼저 빼 주세요.
          </p>
        </template>
      </div>
    </BaseModal>
  </section>
</template>

<script setup>
import { computed, ref } from 'vue'

import { equipBadges, fetchBadges } from '@/api/scores'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseModal from '@/components/common/BaseModal.vue'
import { useToastStore } from '@/stores/toast'
import { MAX_EQUIPPED } from '@/utils/badge'

import BadgeIcon from './BadgeIcon.vue'
import BadgeTile from './BadgeTile.vue'

// 종류 (value: API의 category)
const CATEGORIES = [
  { value: 'recipe', label: '레시피 뱃지', note: '매주 새로 받고, 요리를 자랑할 때 태그로 붙어요' },
  { value: 'feature', label: '기능 뱃지', note: '처음 써 본 기능을 모아요' },
  { value: 'achievement', label: '업적 뱃지', note: '눌러서 프로필에 3개까지 붙일 수 있어요' },
]

const toast = useToastStore()

const badges = ref(null) // 서버 응답 (불러오는 중이면 null)
const equipped = ref([]) // 프로필에 보이는 뱃지 코드
const errorMessage = ref('')

const selected = ref(null) // 설명 창에 보여 줄 뱃지 (닫을 때 지우지 않아야 닫히는 동안 내용이 남음)
const isOpen = ref(false)
const isSaving = ref(false)

const groups = computed(() =>
  CATEGORIES.map((category) => ({
    ...category,
    badges: badges.value.filter((badge) => badge.category === category.value),
  })),
)

// 더 붙일 자리가 없는지 (이미 붙인 뱃지는 뺄 수 있음)
const isFull = computed(() => !isEquipped(selected.value) && equipped.value.length >= MAX_EQUIPPED)

load()

async function load() {
  errorMessage.value = ''
  try {
    const data = await fetchBadges()
    equipped.value = data.equipped
    badges.value = data.results
  } catch (error) {
    errorMessage.value = error.message
  }
}

// 한 번이라도 받았는지 (주마다 받는 뱃지는 지난주에 받았어도 색을 남김)
function hasEarned(badge) {
  return badge.earned_count > 0
}

function isEquipped(badge) {
  return equipped.value.includes(badge.code)
}

// 그림 아래 글자
function statusText(badge) {
  const { badge_type: type, is_earned: isEarned, earned_count: count, progress } = badge
  if (isEquipped(badge)) return '프로필에 붙임'
  if (type !== 'first' && isEarned) return `이번 주 받음, ${count}회`
  if (type === 'first' && isEarned) return '받음'
  if (progress.target === 1) return '아직'
  return `${progress.current}/${progress.target}`
}

// 설명 창의 작은 글자: 받은 횟수나 진행, 점수
function detailText(badge) {
  const { badge_type: type, is_earned: isEarned, earned_count: count, progress } = badge
  const parts = []
  if (count > 0) parts.push(type === 'first' ? '받았어요' : `지금까지 ${count}회 받았어요`)
  if (!isEarned)
    parts.push(`${type === 'first' ? '지금' : '이번 주'} ${progress.current}/${progress.target}`)
  if (badge.bonus_points > 0) parts.push(`받을 때마다 +${badge.bonus_points}점`)
  return parts.join(', ')
}

function openBadge(badge) {
  selected.value = badge
  isOpen.value = true
}

async function toggleEquip(badge) {
  const isRemoving = isEquipped(badge)
  const codes = isRemoving
    ? equipped.value.filter((code) => code !== badge.code)
    : [...equipped.value, badge.code]

  isSaving.value = true
  try {
    equipped.value = await equipBadges(codes)
    isOpen.value = false
    toast.show(isRemoving ? '프로필에서 뺐어요.' : '프로필에 붙였어요.', { type: 'success' })
  } catch (error) {
    toast.show(error.message, { type: 'warning' })
  } finally {
    isSaving.value = false
  }
}
</script>

<style scoped>
.group-title {
  margin-bottom: 0;
  font-size: 16px;
  font-weight: 700;
}

.tiles {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}
</style>
