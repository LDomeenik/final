<!--
  칩을 눌렀을 때 뜨는 메뉴 창입니다. (INV-06)
  ×1 칩은 "다 썼어요", ×2 이상은 "가장 오래된 1건만 다 씀"·"전부 없음"을 보여 줍니다.
  일부만 얼린 재료는 얼리지 않은 건부터 쓰므로 "얼리지 않은 1건만 다 씀"으로 바꿔 보여 줍니다.
  "○○이 들어가는 요리 추천"을 누르면 이 재료를 쓰는 레시피를 추천받습니다. (REC-06)
  "나눔하기"를 누르면 이 재료를 연결한 나눔 글 작성 화면으로 이동합니다. (COM-06)
  양념이 아니면 "얼려 뒀어요"·"녹였어요"도 보여 줍니다. (그 재료의 모든 건에 적용)
  무엇을 골랐는지만 알리고(use-oldest / turn-off / set-frozen / recommend), API 호출은 쓰는 화면이 합니다.
-->
<template>
  <BaseModal
    :open="open"
    :title="chip ? chip.name : ''"
    width="380px"
    :closable="!processing"
    @close="emit('close')"
  >
    <p v-if="chip && chipNote(chip)" class="text-body-secondary mb-3">
      {{ chip.isSeasoning ? '' : '넣은 지 ' }}{{ chipNote(chip) }}
    </p>

    <!-- 칩 하나 = 한 번에 들어온 재료 1건이면 바로 없음 처리 -->
    <div class="d-grid gap-2">
      <template v-if="chip && chip.count > 1">
        <BaseButton :disabled="processing" @click="emit('use-oldest', chip)">
          {{ useOneLabel }}
        </BaseButton>
        <BaseButton variant="outline" :disabled="processing" @click="emit('turn-off', chip)">
          전부 없음 ({{ chip.count }}건)
        </BaseButton>
      </template>
      <BaseButton v-else :disabled="processing" @click="emit('turn-off', chip)">
        다 썼어요
      </BaseButton>

      <BaseButton
        v-if="chip"
        variant="soft"
        :disabled="processing"
        @click="emit('recommend', chip)"
      >
        {{ withJosa(chip.name, '이', '가') }} 들어가는 요리 추천
      </BaseButton>

      <!-- 얼림 표시: 일부만 얼린 재료면 두 버튼을 모두 보여 줌 -->
      <template v-if="chip && !chip.isSeasoning">
        <BaseButton
          v-if="chip.frozenCount < chip.count"
          variant="outline"
          :disabled="processing"
          @click="emit('set-frozen', chip, true)"
        >
          얼려 뒀어요{{ allText }}
        </BaseButton>
        <BaseButton
          v-if="chip.frozenCount > 0"
          variant="outline"
          :disabled="processing"
          @click="emit('set-frozen', chip, false)"
        >
          녹였어요{{ allText }}
        </BaseButton>
      </template>

      <BaseButton
        v-if="chip"
        variant="outline"
        :to="{ name: 'share-new', query: { group_id: chip.groupId } }"
        :disabled="processing"
      >
        나눔하기
      </BaseButton>

      <BaseButton variant="outline" :disabled="processing" @click="emit('close')">닫기</BaseButton>
    </div>

    <p class="small text-body-secondary mt-3 mb-0">
      없음 처리는 아래에 뜨는 되돌리기 버튼으로 취소할 수 있고, 얼림 표시는 다시 눌러 바꿀 수
      있어요.
    </p>
  </BaseModal>
</template>

<script setup>
import { computed } from 'vue'

import BaseButton from '@/components/common/BaseButton.vue'
import BaseModal from '@/components/common/BaseModal.vue'
import { chipNote } from '@/utils/chips'
import { withJosa } from '@/utils/format'

const props = defineProps({
  // 열림 여부
  open: { type: Boolean, default: false },
  // 누른 칩 (buildChips()가 만든 칩, 닫힌 뒤에도 내용이 남아 있도록 null 허용)
  chip: { type: Object, default: null },
  // 처리 중이면 버튼·닫기를 막음 (두 번 누르기 방지)
  processing: { type: Boolean, default: false },
})

const emit = defineEmits(['close', 'use-oldest', 'turn-off', 'set-frozen', 'recommend'])

// 1건 다 씀 버튼: 얼린 건과 섞여 있으면 어느 건이 빠지는지 표시
const useOneLabel = computed(() => {
  const { count, frozenCount } = props.chip ?? {}
  return frozenCount > 0 && frozenCount < count
    ? '얼리지 않은 1건만 다 씀'
    : '가장 오래된 1건만 다 씀'
})

// 여러 건이면 모두 바뀐다는 걸 버튼에 표시 (예: "얼려 뒀어요 (2건 모두)")
const allText = computed(() => (props.chip?.count > 1 ? ` (${props.chip.count}건 모두)` : ''))
</script>
