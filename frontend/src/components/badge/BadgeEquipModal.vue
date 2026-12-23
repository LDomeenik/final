<!--
  프로필에 붙일 업적 뱃지를 고르는 창입니다. (SCR-03, 마이페이지의 "뱃지 고르기")
  받은 뱃지를 누르면 골라지고, 저장하면 changed로 알립니다. (3개까지, 고른 순서대로 보임)
-->
<template>
  <BaseModal
    :open="open"
    title="프로필에 붙일 뱃지"
    :closable="!isSaving"
    scrollable
    @close="emit('close')"
  >
    <p class="text-body-secondary mb-3">
      받은 업적 뱃지를 {{ MAX_EQUIPPED }}개까지 고르면 닉네임 옆에 보여요.
    </p>

    <div v-if="errorMessage" role="alert">
      <p class="mb-2">{{ errorMessage }}</p>
      <BaseButton variant="outline" size="sm" @click="load">다시 불러오기</BaseButton>
    </div>
    <p v-else-if="!badges" class="text-body-secondary mb-0" role="status">
      뱃지를 불러오는 중이에요.
    </p>
    <ul v-else class="tiles list-unstyled mb-0">
      <li v-for="badge in badges" :key="badge.code">
        <BadgeTile
          :badge="badge"
          :status="statusText(badge)"
          :selected="selected.includes(badge.code)"
          :aria-pressed="selected.includes(badge.code)"
          :disabled="isDisabled(badge)"
          @click="toggle(badge.code)"
        />
      </li>
    </ul>

    <template #footer>
      <BaseButton variant="outline" :disabled="isSaving" @click="emit('close')">취소</BaseButton>
      <BaseButton :disabled="isSaving || !badges" @click="save">
        {{ isSaving ? '저장하는 중…' : `${selected.length}개 붙이기` }}
      </BaseButton>
    </template>
  </BaseModal>
</template>

<script setup>
import { ref, watch } from 'vue'

import { equipBadges, fetchBadges } from '@/api/scores'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseModal from '@/components/common/BaseModal.vue'
import { useToastStore } from '@/stores/toast'
import { MAX_EQUIPPED } from '@/utils/badge'

import BadgeTile from './BadgeTile.vue'

const props = defineProps({
  open: { type: Boolean, default: false },
})
const emit = defineEmits(['close', 'changed'])

const toast = useToastStore()

const badges = ref(null) // 업적 뱃지 (불러오는 중이면 null)
const selected = ref([]) // 고른 뱃지 코드 (고른 순서)
const errorMessage = ref('')
const isSaving = ref(false)

// 열 때마다 지금 붙어 있는 뱃지로 다시 시작
watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) load()
  },
)

async function load() {
  badges.value = null
  errorMessage.value = ''
  try {
    const data = await fetchBadges()
    selected.value = data.equipped
    badges.value = data.results.filter((badge) => badge.category === 'achievement')
  } catch (error) {
    errorMessage.value = error.message
  }
}

// 못 받은 뱃지와, 이미 다 골랐을 때 나머지 뱃지는 누를 수 없음
function isDisabled(badge) {
  if (isSaving.value || badge.earned_count === 0) return true
  return !selected.value.includes(badge.code) && selected.value.length >= MAX_EQUIPPED
}

function statusText(badge) {
  const order = selected.value.indexOf(badge.code)
  if (order >= 0) return `${order + 1}번째`
  if (badge.earned_count > 0) return '받음'
  return `${badge.progress.current}/${badge.progress.target}`
}

function toggle(code) {
  selected.value = selected.value.includes(code)
    ? selected.value.filter((item) => item !== code)
    : [...selected.value, code]
}

async function save() {
  isSaving.value = true
  try {
    await equipBadges(selected.value)
    toast.show('프로필 뱃지를 바꿨어요.', { type: 'success' })
    emit('changed')
    emit('close')
  } catch (error) {
    toast.show(error.message, { type: 'warning' })
  } finally {
    isSaving.value = false
  }
}
</script>

<style scoped>
.tiles {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}
</style>
