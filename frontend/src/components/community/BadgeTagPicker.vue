<!--
  글쓰기 화면에서 받은 뱃지를 태그로 고르는 칸입니다. (SCR-03, 자랑 글·레시피 공유 글)
  suggested(고른 요리로 받은 뱃지)는 미리 골라 두고, 다른 요리로 바꾸면 그 뱃지로 바꿉니다.
  받은 뱃지가 없거나 불러오지 못하면 보이지 않습니다. (없어도 글은 올릴 수 있음)
-->
<template>
  <fieldset v-if="badges.length > 0">
    <legend class="form-label mb-1">뱃지 태그 (선택)</legend>
    <p class="small text-body-secondary mb-2">
      받은 뱃지를 {{ MAX_TAGS }}개까지 글에 붙일 수 있어요.
    </p>
    <div class="d-flex flex-wrap gap-2">
      <button
        v-for="badge in badges"
        :key="badge.code"
        type="button"
        class="btn btn-sm btn-choice"
        :aria-pressed="isSelected(badge)"
        :disabled="!isSelected(badge) && codes.length >= MAX_TAGS"
        @click="toggle(badge.code)"
      >
        {{ badgeTag(badge.name) }}
      </button>
    </div>
    <p v-if="error" class="small text-danger mt-1 mb-0" role="alert">{{ error }}</p>
  </fieldset>
</template>

<script setup>
import { ref, watch } from 'vue'

import { fetchBadges } from '@/api/scores'
import { badgeTag, MAX_TAGS } from '@/utils/badge'

// 고른 뱃지 코드
const codes = defineModel({ type: Array, required: true })

const props = defineProps({
  // 미리 골라 둘 뱃지 코드 (고른 요리로 받은 뱃지)
  suggested: { type: Array, default: () => [] },
  error: { type: String, default: '' },
})

const badges = ref([]) // 받은 뱃지

load()

async function load() {
  try {
    const { results } = await fetchBadges()
    badges.value = results.filter((badge) => badge.earned_count > 0)
  } catch {
    // 태그 없이도 글을 올릴 수 있어서 넘어감
  }
}

// 요리를 바꾸면 이전 요리의 뱃지는 빼고 새 요리의 뱃지를 앞에 (직접 고른 뱃지는 그대로)
watch(
  () => props.suggested,
  (next, previous = []) => {
    const others = codes.value.filter((code) => !previous.includes(code) && !next.includes(code))
    codes.value = [...next, ...others].slice(0, MAX_TAGS)
  },
)

function isSelected(badge) {
  return codes.value.includes(badge.code)
}

function toggle(code) {
  codes.value = codes.value.includes(code)
    ? codes.value.filter((item) => item !== code)
    : [...codes.value, code]
}
</script>
