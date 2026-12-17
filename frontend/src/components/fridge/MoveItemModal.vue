<!--
재고 한 건의 보관 위치를 바꾸는 확인 창입니다 (INV-05, P0는 통째로만).
보관할 수 있는 위치 중 지금 위치를 뺀 것만 고를 수 있고, 기한·해동 안내를 함께 보여 줍니다.
고른 위치는 confirm 이벤트로 보내고, API 호출은 FridgeView에서 처리합니다.
-->

<template>
  <BaseModal
    :open="open"
    :title="`${withJosa(ingredientName, '을', '를')} 어디로 옮길까요?`"
    :closable="!busy"
    @close="emit('close')"
  >
    <!-- 옮길 위치 (지금 위치 제외) -->
    <div class="move__options" role="radiogroup" aria-label="옮길 보관 위치">
      <label
        v-for="storage in targets"
        :key="storage"
        :class="['move__option', { 'is-selected': selected === storage }]"
      >
        <input
          v-model="selected"
          type="radio"
          name="move-storage"
          :value="storage"
          :disabled="isBlocked(storage)"
        />
        {{ getStorageLabel(storage) }}
        <span v-if="isBlocked(storage)" class="move__blocked">기한이 지나 냉동할 수 없어요</span>
      </label>
    </div>

    <!-- 안내: 기한 재계산, 임박 경고, 해동 -->
    <ul class="move__notes">
      <li>
        {{
          detail.expiry.source === 'manual'
            ? '직접 정한 소비기한은 그대로 유지돼요.'
            : '예상 소비기한은 옮긴 위치에 맞춰 다시 계산돼요.'
        }}
      </li>
      <li v-if="isUrgent" class="move__warning">
        기한이 임박한 재료예요. 옮기기 전에 상하지 않았는지 확인해 주세요.
      </li>
      <li v-if="detail.storage === 'freezer'" class="move__warning">
        냉동에서 꺼내면 해동한 재료로 기록돼요. 해동한 재료는 빨리 드세요.
      </li>
    </ul>

    <template #footer>
      <BaseButton variant="outline" :disabled="busy" @click="emit('close')">취소</BaseButton>
      <BaseButton :disabled="busy || !selected" @click="emit('confirm', selected)">
        {{ selected ? `${getStorageLabel(selected)}으로 옮기기` : '옮기기' }}
      </BaseButton>
    </template>
  </BaseModal>
</template>

<script setup>
import { computed, ref, watch } from 'vue'

import BaseButton from '@/components/common/BaseButton.vue'
import BaseModal from '@/components/common/BaseModal.vue'
import { withJosa } from '@/utils/format'
import { getStorageLabel } from '@/utils/fridge'

const props = defineProps({
  // 창 열림 여부
  open: { type: Boolean, default: false },
  // 옮길 재고의 상세 (GET /inventory-items/{item_id}/ 응답)
  detail: { type: Object, required: true },
  // 옮기기 요청 중 (버튼 잠금)
  busy: { type: Boolean, default: false },
})

// close: 창 닫기 / confirm: 고른 보관 위치 ('fridge' | 'freezer' | 'room')
const emit = defineEmits(['close', 'confirm'])

const ingredientName = computed(() => props.detail.ingredient.ingredient_name)

// 옮길 수 있는 위치: 보관할 수 있는 위치 중 지금 위치를 뺀 것
const targets = computed(() =>
  props.detail.available_storages.filter((storage) => storage !== props.detail.storage),
)

// 기한이 지난 재료는 냉동 불가 (서버도 400으로 막음)
function isBlocked(storage) {
  return storage === 'freezer' && props.detail.expiry.status === 'expired'
}

// 임박 경고: 남은 일수 0~3일 (기한이 지난 재료 포함)
const isUrgent = computed(() => ['expiring', 'expired'].includes(props.detail.expiry.status))

// 고른 위치 (창을 열 때마다 처음 고를 수 있는 위치로)
const selected = ref(null)
watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) selected.value = targets.value.find((storage) => !isBlocked(storage)) ?? null
  },
)
</script>

<style scoped>
/* 위치 선택: 칸마다 한 줄 */
.move__options {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.move__option {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 14px;
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-md);
  font-weight: 600;
  cursor: pointer;
}

.move__option.is-selected {
  border-color: var(--color-primary);
  background: var(--color-primary-soft);
}

.move__blocked {
  margin-left: auto;
  font-size: 12px;
  font-weight: 400;
  color: var(--color-text-muted);
}

/* 안내 문구 */
.move__notes {
  margin: 16px 0 0;
  padding-left: 18px;
  font-size: 13px;
  color: var(--color-text-muted);
}

.move__notes li + li {
  margin-top: 4px;
}

.move__warning {
  color: var(--color-warning-text);
}
</style>
