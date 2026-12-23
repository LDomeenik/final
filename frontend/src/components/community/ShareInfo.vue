<!--
  나눔 글 상세의 제목·지역·거래 상태와 연결된 재료입니다. (COM-04·06)
  작성자에게는 거래 상태를 바꾸는 버튼을 보여 주고, 바꾸면 changed 이벤트를 보냅니다.
  다른 사람에게는 작성자와 1:1로 대화하는 채팅 버튼을 보여 줍니다. (COM-10)
-->
<template>
  <div>
    <div class="d-flex align-items-center gap-2 mb-2">
      <span :class="['badge', status.badge]">{{ status.label }}</span>
      <span class="small">{{ findOption(SHARE_TYPES, share.share_type).label }}</span>
      <span class="small text-body-secondary">
        {{ share.region.sido_name }} {{ share.region.sigungu_name }}
      </span>
    </div>
    <h1 class="h5 fw-bolder text-break mb-0">{{ share.title }}</h1>

    <p v-if="share.item" class="small text-body-secondary mt-2 mb-0">
      연결된 재료: {{ share.item.ingredient_name }}
      <template v-if="!share.item.is_active && !isDone"> · 연결된 재고가 이미 처리됐어요 </template>
    </p>

    <!-- 거래 상태 변경 (작성자만, 완료한 뒤에는 바꿀 수 없음) -->
    <div v-if="isMine && !isDone" class="d-flex gap-2 mt-3">
      <BaseButton
        v-if="share.trade_status === 'open'"
        variant="outline"
        size="sm"
        :disabled="saving"
        @click="change('reserved')"
      >
        예약중으로 바꾸기
      </BaseButton>
      <BaseButton v-else variant="outline" size="sm" :disabled="saving" @click="change('open')">
        나눔중으로 되돌리기
      </BaseButton>
      <BaseButton size="sm" :disabled="saving" @click="isConfirmOpen = true">거래 완료</BaseButton>
    </div>

    <!-- 1:1 채팅 (끝난 글에서는 새로 시작할 수 없음, 하던 대화는 채팅 목록에서) -->
    <BaseButton
      v-if="!isMine && !isDone"
      size="sm"
      class="mt-3"
      :disabled="opening"
      @click="startChat"
    >
      작성자와 1:1 채팅
    </BaseButton>
    <BaseButton v-if="isMine" variant="outline" size="sm" class="mt-3" :to="{ name: 'chats' }">
      받은 채팅 보기
    </BaseButton>

    <!-- 완료 확인 창 -->
    <BaseModal
      :open="isConfirmOpen"
      title="거래를 완료할까요?"
      :closable="!saving"
      @close="isConfirmOpen = false"
    >
      완료한 뒤에는 상태를 바꿀 수 없어요.
      <template v-if="share.item?.is_active">
        {{ withJosa(share.item.ingredient_name, '은', '는') }} 내 재료에서 빠지고 점수를 받아요.
      </template>
      <template #footer>
        <BaseButton variant="outline" :disabled="saving" @click="isConfirmOpen = false">
          취소
        </BaseButton>
        <BaseButton :disabled="saving" @click="change('done')">거래 완료</BaseButton>
      </template>
    </BaseModal>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'

import { openChat } from '@/api/chats'
import { changeTradeStatus } from '@/api/community'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseModal from '@/components/common/BaseModal.vue'
import { useToastStore } from '@/stores/toast'
import { earnedBadgeText } from '@/utils/badge'
import { withJosa } from '@/utils/format'
import { SHARE_TYPES, TRADE_STATUSES, findOption } from '@/utils/share'

const props = defineProps({
  postId: { type: Number, required: true },
  // { title, share_type, region, trade_status, item }
  share: { type: Object, required: true },
  isMine: { type: Boolean, required: true },
})

const emit = defineEmits(['changed'])

const router = useRouter()
const toast = useToastStore()
const saving = ref(false)
const isConfirmOpen = ref(false)
const opening = ref(false) // 채팅방 여는 중

const status = computed(() => findOption(TRADE_STATUSES, props.share.trade_status))
const isDone = computed(() => props.share.trade_status === 'done')

async function startChat() {
  opening.value = true
  try {
    const room = await openChat(props.postId)
    router.push({ name: 'chat-room', params: { id: room.room_id } })
  } catch (error) {
    toast.show(error.message, { type: 'warning' })
  } finally {
    opening.value = false
  }
}

async function change(tradeStatus) {
  saving.value = true
  try {
    const { score, badges_earned: badges } = await changeTradeStatus(props.postId, tradeStatus)
    let message = `${findOption(TRADE_STATUSES, tradeStatus).label}으로 바꿨어요`
    if (tradeStatus === 'done') message = '거래를 완료했어요'
    if (score)
      message += score.delta > 0 ? ` +${score.delta}점 · ${score.reason}` : ` · ${score.reason}`
    message += earnedBadgeText(badges)
    toast.show(message, { type: 'success' })
  } catch (error) {
    toast.show(error.message, { type: 'warning' })
  } finally {
    saving.value = false
    isConfirmOpen.value = false
    // 실패했을 때도(다른 탭에서 이미 완료한 경우 등) 최신 상태로 맞춤
    emit('changed')
  }
}
</script>
