<!--
  칩을 눌렀을 때 뜨는 메뉴 창입니다. (INV-06)
  ×1 칩은 "다 썼어요", ×2 이상은 "가장 오래된 1건만 다 씀"·"전부 없음"을 보여 줍니다.
  무엇을 골랐는지만 알리고(use-oldest / turn-off), API 호출은 쓰는 화면이 합니다.
-->
<template>
  <BaseModal
    :open="open"
    :title="title"
    width="380px"
    :closable="!processing"
    @close="emit('close')"
  >
    <!-- 칩 하나 = 한 번에 들어온 재료 1건이면 바로 없음 처리 -->
    <div class="d-grid gap-2">
      <template v-if="chip && chip.count > 1">
        <BaseButton :disabled="processing" @click="emit('use-oldest', chip)">
          가장 오래된 1건만 다 씀
        </BaseButton>
        <BaseButton variant="outline" :disabled="processing" @click="emit('turn-off', chip)">
          전부 없음 ({{ chip.count }}건)
        </BaseButton>
      </template>
      <BaseButton v-else :disabled="processing" @click="emit('turn-off', chip)">
        다 썼어요
      </BaseButton>

      <BaseButton variant="soft" :disabled="processing" @click="emit('close')">닫기</BaseButton>
    </div>

    <p class="small text-body-secondary mt-3 mb-0">
      잘못 눌렀다면 처리 후 알림에서 되돌릴 수 있어요.
    </p>
  </BaseModal>
</template>

<script setup>
import { computed } from 'vue'

import BaseButton from '@/components/common/BaseButton.vue'
import BaseModal from '@/components/common/BaseModal.vue'

const props = defineProps({
  // 열림 여부
  open: { type: Boolean, default: false },
  // 누른 칩 (buildChips()가 만든 칩, 닫힌 뒤에도 내용이 남아 있도록 null 허용)
  chip: { type: Object, default: null },
  // 처리 중이면 버튼·닫기를 막음 (두 번 누르기 방지)
  processing: { type: Boolean, default: false },
})

const emit = defineEmits(['close', 'use-oldest', 'turn-off'])

// 창 제목: "대파 · 6일째 ×2" / 양념 "간장"
const title = computed(() => {
  if (!props.chip) return ''
  const { name, days, count, isSeasoning } = props.chip
  const countText = count > 1 ? ` ×${count}` : ''
  return isSeasoning ? `${name}${countText}` : `${name} · ${days}일째${countText}`
})
</script>