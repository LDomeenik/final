<!--
  요리 완료 취소 확인 창입니다. (INV-07)
  열면 서버에서 "취소하면 바뀌는 것"을 받아 보여 주고, 확인하면 취소합니다.
  자랑 글이 삭제되는 경우에는 확인란을 체크해야 취소할 수 있습니다.
  사용: <CompletionCancelModal v-if="isOpen" :completion-id="1" @close="..." @cancelled="..." />
-->
<template>
  <BaseModal open title="요리 완료를 취소할까요?" scrollable @close="close">
    <p v-if="isLoading" class="text-body-secondary mb-0" role="status">
      취소하면 바뀌는 것을 확인하는 중이에요.
    </p>
    <p v-else-if="errorMessage" class="alert alert-warning mb-0" role="alert">{{ errorMessage }}</p>

    <template v-else>
      <p class="mb-3">
        <strong>{{ preview.recipe_name }}</strong> 완료 기록이 없어지고, 아래 내용이 함께 바뀌어요.
      </p>

      <ul class="list-group mb-3">
        <li v-if="preview.restored_items.length" class="list-group-item">
          <p class="fw-bold mb-1">재료가 내 재료로 돌아와요</p>
          <p class="small text-body-secondary mb-0">{{ itemNames }} (원래 넣은 날짜 그대로)</p>
        </li>
        <li v-if="preview.score.delta" class="list-group-item">
          <div class="d-flex justify-content-between gap-3">
            <span class="fw-bold">이번 주 점수가 내려가요</span>
            <span class="fw-bold text-danger text-nowrap">{{ preview.score.delta }}점</span>
          </div>
          <p v-if="hasBonusRevoked" class="small text-body-secondary mb-0">
            뱃지 보너스 점수도 포함돼요.
          </p>
        </li>
        <li
          v-for="badge in preview.badges_revoked"
          :key="badge.code"
          class="list-group-item d-flex align-items-center gap-3"
        >
          <BadgeIcon :icon="badge.icon" />
          <div>
            <p class="fw-bold mb-0">받은 뱃지가 없어져요</p>
            <p class="small text-body-secondary mb-0">
              {{ badge.name }}, 조건을 다시 채우면 또 받을 수 있어요
            </p>
          </div>
        </li>
        <li v-if="isNothingElse" class="list-group-item small text-body-secondary">
          돌려놓을 재료나 점수는 없어요.
        </li>
      </ul>

      <!-- 자랑 글 삭제는 되돌릴 수 없어서 따로 강조하고 한 번 더 확인 -->
      <div v-if="preview.deleted_posts.length" class="alert alert-danger mb-3">
        <p class="fw-bold mb-2">이 요리로 쓴 자랑 글도 삭제돼요. 삭제한 글은 되돌릴 수 없어요.</p>
        <ul class="small ps-3 mb-3">
          <li v-for="post in preview.deleted_posts" :key="post.post_id" class="text-break">
            "{{ post.content_preview }}" 좋아요 {{ post.like_cnt }}개, 댓글 {{ post.comment_cnt }}개
          </li>
        </ul>
        <div class="form-check mb-0">
          <input
            id="confirm-delete-posts"
            v-model="isPostConfirmed"
            class="form-check-input"
            type="checkbox"
            :disabled="isSaving"
          />
          <label for="confirm-delete-posts" class="form-check-label fw-bold">
            자랑 글이 삭제되는 것을 확인했어요
          </label>
        </div>
      </div>

      <p class="small text-body-secondary mb-0">장보기에 담은 재료는 그대로 남아요.</p>
    </template>

    <template #footer>
      <BaseButton variant="outline" :disabled="isSaving" @click="close">그대로 두기</BaseButton>
      <BaseButton v-if="preview" variant="danger" :disabled="!canCancel" @click="submit">
        {{ isSaving ? '취소하는 중…' : '요리 완료 취소' }}
      </BaseButton>
    </template>
  </BaseModal>
</template>

<script setup>
import { computed, ref } from 'vue'

import { cancelCompletion, previewCompletionCancel } from '@/api/recipes'
import BadgeIcon from '@/components/badge/BadgeIcon.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseModal from '@/components/common/BaseModal.vue'
import { useNotificationStore } from '@/stores/notification'
import { useToastStore } from '@/stores/toast'

const props = defineProps({
  completionId: { type: Number, required: true },
})
const emit = defineEmits(['close', 'cancelled'])

const toast = useToastStore()
const notification = useNotificationStore()

const preview = ref(null) // 취소하면 바뀌는 것 (서버 응답)
const isLoading = ref(true)
const errorMessage = ref('')
const isPostConfirmed = ref(false)
const isSaving = ref(false)

const itemNames = computed(() =>
  preview.value.restored_items.map((item) => item.ingredient_name).join(', '),
)

// 점수가 있는 뱃지가 회수되는지 (점수가 없는 뱃지도 있음)
const hasBonusRevoked = computed(() =>
  preview.value.badges_revoked.some((badge) => badge.bonus_points > 0),
)

const isNothingElse = computed(
  () => preview.value.restored_items.length === 0 && preview.value.score.delta === 0,
)

const canCancel = computed(
  () => !isSaving.value && (preview.value.deleted_posts.length === 0 || isPostConfirmed.value),
)

load()

async function load() {
  isLoading.value = true
  errorMessage.value = ''
  preview.value = null
  isPostConfirmed.value = false
  try {
    preview.value = await previewCompletionCancel(props.completionId)
  } catch (error) {
    // 시간이 지났거나 이미 취소한 경우 등은 서버가 보낸 이유를 보여 줌
    errorMessage.value = error.message
  } finally {
    isLoading.value = false
  }
}

async function submit() {
  if (!canCancel.value) return
  isSaving.value = true
  try {
    await cancelCompletion(props.completionId, isPostConfirmed.value)
    toast.show('요리 완료를 취소했어요', { type: 'success' })
    notification.refresh() // 회수한 뱃지의 알림이 없어짐
    emit('cancelled')
    emit('close')
  } catch (error) {
    toast.show(error.message, { type: 'warning' })
    // 창을 보는 사이에 자랑 글을 썼거나 재료가 바뀐 경우: 바뀌는 것을 다시 보여 줌
    if (error.status === 409) await load()
  } finally {
    isSaving.value = false
  }
}

function close() {
  if (!isSaving.value) emit('close')
}
</script>
