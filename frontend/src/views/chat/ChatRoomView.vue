<!--
  나눔 글 1:1 채팅 화면입니다. (COM-10, 로그인 필요)
  화면이 보이는 동안 3초마다 최근 메시지를 다시 불러와 새 메시지·수정·삭제·읽음을 함께 맞춥니다.
-->
<template>
  <section class="chat mx-auto">
    <BaseButton variant="outline" size="sm" class="mb-3" :to="{ name: 'chats' }">
      채팅 목록으로
    </BaseButton>

    <div v-if="errorMessage" class="alert alert-warning" role="alert">
      <p class="mb-2">{{ errorMessage }}</p>
      <BaseButton variant="outline" size="sm" @click="refresh">다시 불러오기</BaseButton>
    </div>
    <p v-else-if="!room" class="text-body-secondary text-center py-5" role="status">
      대화를 불러오는 중이에요.
    </p>

    <div v-else>
      <!-- 상대와 차단·신고 -->
      <header class="d-flex flex-wrap align-items-center gap-2 pb-3">
        <UserAvatar :user="room.partner" />
        <h1 class="h6 fw-bolder text-break mb-0 me-auto">
          <RouterLink
            v-if="!room.partner.is_withdrawn"
            :to="{ name: 'user-profile', params: { id: room.partner.id } }"
            class="text-body"
          >
            {{ room.partner.nickname }}
          </RouterLink>
          <template v-else>{{ room.partner.nickname }}</template>
        </h1>
        <BaseButton
          v-if="room.is_blocked_by_me"
          variant="outline"
          size="sm"
          :disabled="saving"
          @click="unblock"
        >
          차단 풀기
        </BaseButton>
        <BaseButton v-else variant="outline" size="sm" @click="isBlockOpen = true">차단</BaseButton>
        <BaseButton variant="outline" size="sm" @click="openReport(null)">신고</BaseButton>
      </header>

      <!-- 어떤 나눔 글의 대화인지 -->
      <p v-if="room.post.is_deleted" class="shared-post small text-body-secondary mb-0">
        삭제된 나눔 글이에요
      </p>
      <RouterLink
        v-else
        :to="{ name: 'post-detail', params: { id: room.post.post_id } }"
        class="shared-post d-flex align-items-center gap-2 text-body"
      >
        <img v-if="room.post.thumbnail_url" :src="room.post.thumbnail_url" alt="" class="thumb" />
        <span :class="['badge', tradeStatus.badge]">{{ tradeStatus.label }}</span>
        <span class="text-truncate">{{ room.post.title }}</span>
      </RouterLink>

      <!-- 메시지 -->
      <div
        ref="scroller"
        class="messages py-3"
        role="log"
        aria-label="대화 내용"
        tabindex="0"
        @scroll="onScroll"
      >
        <div v-if="hasMore" class="text-center mb-3">
          <BaseButton variant="outline" size="sm" :disabled="loadingOlder" @click="loadOlder">
            이전 메시지 보기
          </BaseButton>
        </div>
        <p v-if="messages.length === 0" class="text-body-secondary text-center py-5 mb-0">
          첫 메시지를 보내 보세요.
        </p>
        <ul v-else class="list-unstyled d-grid gap-3 mb-0">
          <li v-for="message in messages" :key="message.message_id">
            <ChatMessage
              :message="message"
              :is-read="message.message_id <= room.partner_last_read_id"
              :editable="room.closed_reason === null"
              :update="edit"
              @remove="removing = message"
              @report="openReport(message)"
            />
          </li>
        </ul>
      </div>

      <!-- 입력칸 (보낼 수 없는 방이면 이유) -->
      <p v-if="room.closed_reason" class="text-body-secondary text-center p-3 mb-0" role="status">
        {{ room.closed_reason }}
      </p>
      <form v-else class="pt-3" @submit.prevent="send">
        <textarea
          v-model="content"
          class="form-control"
          rows="2"
          maxlength="500"
          aria-label="메시지"
          placeholder="메시지를 입력하세요 (Shift+Enter로 줄바꿈)"
          @keydown.enter.exact="onEnter"
        ></textarea>
        <ImagePicker
          v-if="isPickerOpen"
          v-model="images"
          class="mt-2"
          :max="1"
          purpose="chat"
          :show-main="false"
          @busy="isUploading = $event"
        />
        <div class="d-flex justify-content-between mt-2">
          <BaseButton
            variant="outline"
            size="sm"
            :disabled="isUploading || sending"
            :aria-expanded="isPickerOpen"
            @click="togglePicker"
          >
            {{ isPickerOpen ? '사진 빼기' : '사진' }}
          </BaseButton>
          <BaseButton type="submit" size="sm" :disabled="!canSend">보내기</BaseButton>
        </div>
      </form>
    </div>

    <!-- 메시지 삭제 확인 창 -->
    <BaseModal
      :open="removing !== null"
      title="메시지를 삭제할까요?"
      :closable="!saving"
      @close="removing = null"
    >
      상대 화면에서도 내용과 사진이 사라지고, 되돌릴 수 없어요.
      <template #footer>
        <BaseButton variant="outline" :disabled="saving" @click="removing = null">취소</BaseButton>
        <BaseButton variant="danger" :disabled="saving" @click="remove">삭제</BaseButton>
      </template>
    </BaseModal>

    <!-- 차단 확인 창 -->
    <BaseModal
      :open="isBlockOpen"
      title="이 상대를 차단할까요?"
      :closable="!saving"
      @close="isBlockOpen = false"
    >
      모든 나눔 글에서 서로 메시지를 보낼 수 없어요. 상대에게는 알리지 않고, 언제든 풀 수 있어요.
      <template #footer>
        <BaseButton variant="outline" :disabled="saving" @click="isBlockOpen = false">
          취소
        </BaseButton>
        <BaseButton variant="danger" :disabled="saving" @click="block">차단</BaseButton>
      </template>
    </BaseModal>

    <ChatReportModal
      v-if="isReportOpen"
      :room-id="room.room_id"
      :nickname="room.partner.nickname"
      :message="reporting"
      @close="isReportOpen = false"
    />
  </section>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from 'vue-router'

import {
  blockPartner,
  deleteMessage,
  fetchMessages,
  readChat,
  sendMessage,
  unblockPartner,
  updateMessage,
} from '@/api/chats'
import ChatMessage from '@/components/chat/ChatMessage.vue'
import ChatReportModal from '@/components/chat/ChatReportModal.vue'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseModal from '@/components/common/BaseModal.vue'
import ImagePicker from '@/components/community/ImagePicker.vue'
import UserAvatar from '@/components/profile/UserAvatar.vue'
import { useNotificationStore } from '@/stores/notification'
import { useToastStore } from '@/stores/toast'
import { TRADE_STATUSES, findOption } from '@/utils/share'

// 새 메시지를 확인하는 간격 (밀리초)
const POLL_INTERVAL = 3000

const route = useRoute()
const notification = useNotificationStore()
const toast = useToastStore()

const room = ref(null)
const messages = ref([]) // 오래된 순
const hasMore = ref(false) // 이전 메시지가 더 있는지
const errorMessage = ref('')
const loadingOlder = ref(false)

const content = ref('')
const images = ref([]) // ImagePicker의 값 (최대 1장)
const isPickerOpen = ref(false)
const isUploading = ref(false)
const sending = ref(false)

const removing = ref(null) // 삭제하려는 메시지 (null이면 확인 창 닫힘)
const isBlockOpen = ref(false)
const isReportOpen = ref(false)
const reporting = ref(null) // 신고하려는 메시지 (null이면 상대를 신고)
const saving = ref(false) // 삭제·차단 처리 중

const scroller = ref(null)
let isAtBottom = true // 맨 아래를 보고 있는지 (새 메시지가 오면 따라 내려감)
let lastReadId = 0 // 서버에 읽었다고 알린 마지막 메시지 번호
let requestId = 0 // 요청할 때마다 늘려서, 늦게 온 이전 응답을 버림
let timer = null
let isLeft = false // 화면을 떠났는지

const tradeStatus = computed(() => findOption(TRADE_STATUSES, room.value.post.trade_status))
const canSend = computed(
  () =>
    !sending.value &&
    !isUploading.value &&
    (content.value.trim() !== '' || images.value.length > 0),
)

// 주소의 채팅방 번호가 바뀌면 처음부터 다시 불러옴 (처음 열 때 포함)
watch(
  () => route.params.id,
  () => {
    if (route.name !== 'chat-room') return
    room.value = null
    messages.value = []
    content.value = ''
    images.value = []
    isPickerOpen.value = false
    isAtBottom = true
    lastReadId = 0
    refresh()
  },
  { immediate: true },
)

poll()
document.addEventListener('visibilitychange', onVisible)
onBeforeUnmount(() => {
  isLeft = true
  clearTimeout(timer)
  document.removeEventListener('visibilitychange', onVisible)
})

// 응답을 받은 뒤에 다음 확인을 예약 (느린 연결에서 요청이 쌓이지 않게)
function poll() {
  timer = setTimeout(async () => {
    if (!document.hidden) await refresh()
    if (!isLeft) poll()
  }, POLL_INTERVAL)
}

// 다른 탭에서 돌아오면 바로 확인
function onVisible() {
  if (!document.hidden) refresh()
}

async function refresh() {
  requestId += 1
  const id = requestId
  try {
    const data = await fetchMessages(route.params.id)
    if (id !== requestId || isLeft) return
    room.value = data.room
    errorMessage.value = ''
    mergeLatest(data)
    await nextTick()
    if (isAtBottom) {
      scrollToBottom()
      markRead()
    }
  } catch (error) {
    // 이미 대화가 보이면 다음 확인 때 다시 시도하므로 알리지 않음
    if (id === requestId && room.value === null) errorMessage.value = error.message
  }
}

// 최근 묶음으로 바꾸고, 그보다 앞에 불러 둔 메시지는 그대로 이어 붙임
function mergeLatest({ results, has_more: more }) {
  // 다른 창에서 채팅방을 삭제했으면 보여 줄 메시지가 없음
  if (results.length === 0) {
    messages.value = []
    hasMore.value = false
    return
  }
  const older = []
  let isConnected = false
  for (const message of messages.value) {
    if (message.message_id < results[0].message_id) older.push(message)
    else isConnected = true
  }
  if (isConnected) {
    messages.value = [...older, ...results]
    return
  }
  // 처음 불러왔거나, 자리를 비운 사이 30개 넘게 쌓여 중간이 빈 경우는 최근 묶음부터 다시
  messages.value = results
  hasMore.value = more
}

async function loadOlder() {
  loadingOlder.value = true
  const roomId = route.params.id
  try {
    const data = await fetchMessages(roomId, messages.value[0].message_id)
    if (roomId !== route.params.id || isLeft) return
    // 위에 붙인 만큼 내려서 보던 자리를 유지
    const before = scroller.value.scrollHeight
    messages.value = [...data.results, ...messages.value]
    hasMore.value = data.has_more
    await nextTick()
    scroller.value.scrollTop += scroller.value.scrollHeight - before
  } catch (error) {
    toast.show(error.message, { type: 'warning' })
  } finally {
    loadingOlder.value = false
  }
}

function scrollToBottom() {
  scroller.value.scrollTop = scroller.value.scrollHeight
}

function onScroll() {
  const { scrollTop, scrollHeight, clientHeight } = scroller.value
  isAtBottom = scrollHeight - scrollTop - clientHeight < 40
  if (isAtBottom) markRead()
}

// 화면에 보인 상대 메시지까지 읽음 처리 (위로 올려 보고 있을 때는 하지 않음)
async function markRead() {
  let lastId = 0
  for (const message of messages.value) {
    if (!message.is_mine) lastId = message.message_id
  }
  if (document.hidden || lastId <= lastReadId) return

  const previous = lastReadId
  lastReadId = lastId
  try {
    await readChat(route.params.id, lastId)
    notification.refresh()
  } catch {
    lastReadId = previous // 다음 확인 때 다시 시도
  }
}

// 한글을 조합하는 중의 Enter는 글자를 확정하는 것이라 보내지 않음
function onEnter(event) {
  if (event.isComposing) return
  event.preventDefault()
  send()
}

function togglePicker() {
  isPickerOpen.value = !isPickerOpen.value
  images.value = []
}

async function send() {
  if (!canSend.value) return

  sending.value = true
  try {
    await sendMessage(room.value.room_id, {
      content: content.value,
      image_path: images.value.length > 0 ? images.value[0].image_path : '',
    })
    content.value = ''
    images.value = []
    isPickerOpen.value = false
    isAtBottom = true
  } catch (error) {
    // 쓰던 내용은 지우지 않음
    const reasons = error.fields?.content ?? error.fields?.image_path
    toast.show(reasons ? reasons[0] : error.message, { type: 'warning' })
  } finally {
    sending.value = false
  }
  await refresh()
}

async function edit(message, text) {
  await updateMessage(message.message_id, text)
  replaceMessage(message.message_id, { content: text.trim(), is_edited: true })
  await refresh()
}

async function remove() {
  saving.value = true
  const id = removing.value.message_id
  try {
    await deleteMessage(id)
    replaceMessage(id, { content: '삭제된 메시지입니다', image_url: null, is_deleted: true })
  } catch (error) {
    toast.show(error.message, { type: 'warning' })
  } finally {
    saving.value = false
    removing.value = null
  }
  await refresh()
}

// 최근 30개보다 앞의 메시지는 다시 불러오지 않으므로 화면에서도 바로 바꿈
function replaceMessage(id, changes) {
  for (const message of messages.value) {
    if (message.message_id === id) Object.assign(message, changes)
  }
}

async function block() {
  saving.value = true
  try {
    room.value = await blockPartner(room.value.room_id)
    toast.show('차단했어요')
  } catch (error) {
    toast.show(error.message, { type: 'warning' })
  } finally {
    saving.value = false
    isBlockOpen.value = false
  }
}

async function unblock() {
  saving.value = true
  try {
    room.value = await unblockPartner(room.value.room_id)
    toast.show('차단을 풀었어요')
  } catch (error) {
    toast.show(error.message, { type: 'warning' })
  } finally {
    saving.value = false
  }
}

function openReport(message) {
  reporting.value = message
  isReportOpen.value = true
}
</script>

<style scoped>
.chat {
  max-width: 640px;
}

/* 어떤 나눔 글인지: 대화 위의 옅은 띠 */
.shared-post {
  padding: 10px 14px;
  border-radius: var(--radius-md);
  background: var(--bs-tertiary-bg);
}

.messages {
  height: min(55vh, 560px);
  overflow-y: auto;
}

.thumb {
  flex: none;
  width: 40px;
  height: 40px;
  border-radius: 8px;
  object-fit: cover;
}

/* 휴대폰 너비: 입력칸까지 한 화면에 보이게 (위쪽 머리와 아래 입력칸·탭을 뺀 높이) */
@media (max-width: 767.98px) {
  .messages {
    height: max(220px, calc(100dvh - 470px));
  }
}
</style>
