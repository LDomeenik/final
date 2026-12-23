<!--
  캡처 업로드 화면입니다. (INV-01, 로그인 필요)
  결제내역 캡처를 올리면 서버가 품목·구매일을 읽고, 성공하면 인식 결과 화면으로 이동합니다.
  - 올리는 방법 세 가지: 눌러서 고르기, 끌어다 놓기, 붙여넣기(Ctrl+V). 모두 pickFile을 거침
  - 인식은 한 요청 안에서 끝남 (최대 20초) → 그동안 "읽는 중" 표시, 버튼 잠금
  - 같은 이미지로 이미 확정한 캡처가 있으면(409 duplicate_capture) 확인 창 → 그 캡처의 확인 화면에서 빠뜨린 재료만 추가
  - 인식 실패(status = failed)는 이 화면에서 다시 시도 (저장된 원본으로)
-->
<template>
  <section class="capture-page mx-auto">
    <h1 class="mb-1">캡처로 재료 체크</h1>
    <p class="text-body-secondary mb-4">
      장보기 앱의 결제내역 화면을 캡처해서 올리면 산 재료와 구매일을 읽어 와요.
    </p>

    <!-- 파일 고르기 + 미리 보기 -->
    <label
      for="capture-file"
      :class="['capture-drop mb-3', { 'is-disabled': isBusy, 'is-dragging': isDragging }]"
    >
      <span v-if="isDragging" class="fw-bold text-center p-4">여기에 놓으면 캡처를 불러와요</span>
      <img v-else-if="previewUrl" :src="previewUrl" alt="고른 캡처" class="capture-preview" />
      <span v-else class="text-center p-4">
        <span class="d-block fw-bold mb-1">캡처를 끌어다 놓거나 눌러서 골라 주세요</span>
        <span class="d-block mb-2">화면을 캡처한 뒤 {{ pasteKey }}로 붙여넣어도 돼요</span>
        <span class="small text-body-secondary">jpg, png, webp 이미지, 10MB 이하, 한 장씩</span>
      </span>
    </label>
    <input
      id="capture-file"
      ref="fileInput"
      type="file"
      accept="image/jpeg,image/png,image/webp"
      class="visually-hidden"
      :disabled="isBusy"
      @change="onPick"
    />

    <p v-if="previewUrl" class="small text-body-secondary mb-1">
      다른 캡처로 바꾸려면 이미지를 누르거나, 끌어다 놓거나, 붙여넣어 주세요.
    </p>
    <p class="small text-body-secondary mb-3">
      캡처는 인식을 위해 외부 AI로 전송되며, 확정 후 7일 뒤 삭제돼요.
    </p>

    <!-- 실패 안내 -->
    <div v-if="errorMessage" class="alert alert-danger" role="alert">{{ errorMessage }}</div>

    <div class="d-grid gap-2">
      <BaseButton v-if="failedCaptureId" size="lg" :disabled="isBusy" @click="retry">
        {{ isBusy ? '다시 읽는 중…' : '다시 시도' }}
      </BaseButton>
      <BaseButton v-else size="lg" :disabled="!file || isBusy" @click="upload()">
        {{ isBusy ? '캡처를 읽는 중이에요… (최대 20초)' : '재료 읽기' }}
      </BaseButton>
      <BaseButton variant="outline" size="lg" :to="{ name: 'fridge' }" :disabled="isBusy">
        취소
      </BaseButton>
    </div>

    <!-- 같은 이미지 확인 창 -->
    <BaseModal :open="duplicate !== null" title="이미 등록한 캡처예요" @close="duplicate = null">
      <p class="mb-0">
        {{ duplicateDate }}에 저장한 캡처와 같은 이미지예요. 빠뜨린 재료가 있으면 골라서 추가할 수
        있어요.
      </p>
      <template #footer>
        <BaseButton variant="outline" @click="duplicate = null">그만두기</BaseButton>
        <BaseButton @click="openDuplicate">빠뜨린 재료 추가</BaseButton>
      </template>
    </BaseModal>
  </section>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { retryCapture, uploadCapture } from '@/api/captures'
import BaseButton from '@/components/common/BaseButton.vue'
import BaseModal from '@/components/common/BaseModal.vue'
import { formatDate } from '@/utils/format'

const router = useRouter()

// 서버와 같은 기준 (서버도 한 번 더 확인)
const MAX_BYTES = 10 * 1024 * 1024
const TYPES = ['image/jpeg', 'image/png', 'image/webp']

const file = ref(null) // 고른 파일
const previewUrl = ref('') // 미리 보기 주소 (브라우저 안의 임시 주소)
const isBusy = ref(false) // 인식 요청 중
const isDragging = ref(false) // 파일을 끌고 화면 위에 있는 중
const errorMessage = ref('')
const failedCaptureId = ref(null) // 인식에 실패한 캡처 (다시 시도용)
const duplicate = ref(null) // 409 duplicate_capture의 detail ({ capture_id, confirmed_at })

const duplicateDate = computed(() =>
  duplicate.value ? formatDate(duplicate.value.confirmed_at) : '',
)

// 안내에 보여 줄 붙여넣기 단축키
const pasteKey = /Mac|iPhone|iPad/.test(navigator.userAgent) ? '⌘V' : 'Ctrl+V'

// 인식 중이거나 확인 창이 열려 있으면 캡처를 바꾸지 않음
const canPick = computed(() => !isBusy.value && duplicate.value === null)

// 끌어다 놓기와 붙여넣기는 화면 어디서든 받음
// (상자를 빗나가게 놓으면 브라우저가 그 이미지를 열면서 화면을 떠나 버리기 때문)
const windowEvents = { dragover: onDragOver, dragleave: onDragLeave, drop: onDrop, paste: onPaste }
onMounted(() => {
  for (const [name, handler] of Object.entries(windowEvents)) {
    window.addEventListener(name, handler)
  }
})
onBeforeUnmount(() => {
  for (const [name, handler] of Object.entries(windowEvents)) {
    window.removeEventListener(name, handler)
  }
})

// 눌러서 고르기
function onPick(event) {
  const files = [...event.target.files]
  event.target.value = '' // 같은 파일을 다시 골라도 change가 일어나게
  if (files.length > 0) pickFile(files)
}

// 파일을 끌고 있는 중 (글자나 링크를 끄는 것은 그대로 둠)
function onDragOver(event) {
  if (!event.dataTransfer.types.includes('Files')) return
  event.preventDefault() // 막아야 drop이 일어남
  event.dataTransfer.dropEffect = canPick.value ? 'copy' : 'none'
  isDragging.value = canPick.value
}

// 요소 사이를 지날 때도 일어나므로, 창 밖으로 나갔을 때만 (relatedTarget이 없음) 끝난 것으로 봄
function onDragLeave(event) {
  if (event.relatedTarget === null) isDragging.value = false
}

function onDrop(event) {
  if (!event.dataTransfer.types.includes('Files')) return
  event.preventDefault() // 브라우저가 파일을 여는 것을 막음
  isDragging.value = false
  if (canPick.value) pickFile([...event.dataTransfer.files])
}

// 붙여넣기: 화면 캡처는 클립보드에 이미지 파일로 들어 있음
function onPaste(event) {
  if (!canPick.value) return
  const files = [...event.clipboardData.files]
  if (files.length === 0) {
    errorMessage.value = '붙여넣은 내용에 이미지가 없어요. 화면을 캡처한 뒤 다시 붙여넣어 주세요.'
    return
  }
  event.preventDefault()
  pickFile(files)
}

// 캡처 정하기: 개수·형식·용량을 먼저 확인 (보내기 전에 바로 알려 주기)
function pickFile(files) {
  if (files.length > 1) {
    errorMessage.value = '캡처는 한 번에 한 장만 올릴 수 있어요.'
    return
  }
  const [picked] = files

  errorMessage.value = ''
  failedCaptureId.value = null
  if (!TYPES.includes(picked.type)) {
    errorMessage.value = 'jpg, png, webp 이미지만 올릴 수 있어요.'
    return
  }
  if (picked.size > MAX_BYTES) {
    errorMessage.value = '10MB 이하의 이미지만 올릴 수 있어요.'
    return
  }

  file.value = picked
  setPreview(URL.createObjectURL(picked))
}

// 업로드·인식
async function upload() {
  if (!file.value || isBusy.value) return
  isBusy.value = true
  errorMessage.value = ''
  try {
    showResult(await uploadCapture(file.value))
  } catch (error) {
    if (error.code === 'duplicate_capture') {
      duplicate.value = error.detail
    } else {
      errorMessage.value = error.message || '캡처를 올리지 못했어요.'
    }
  } finally {
    isBusy.value = false
  }
}

// 전에 저장한 캡처의 확인 화면으로 (다시 인식하지 않음)
function openDuplicate() {
  router.replace({ name: 'capture-review', params: { id: duplicate.value.capture_id } })
}

// 다시 시도: 파일을 다시 보내지 않고 서버에 저장된 원본으로
async function retry() {
  isBusy.value = true
  errorMessage.value = ''
  try {
    showResult(await retryCapture(failedCaptureId.value))
  } catch (error) {
    errorMessage.value = error.message || '다시 시도하지 못했어요.'
  } finally {
    isBusy.value = false
  }
}

// 인식 결과: 성공이면 결과 화면으로, 실패면 이 화면에서 다시 시도
function showResult(capture) {
  if (capture.status === 'failed') {
    failedCaptureId.value = capture.capture_id
    errorMessage.value = capture.error_message
    return
  }
  router.replace({ name: 'capture-review', params: { id: capture.capture_id } })
}

// 미리 보기 주소는 다 쓰면 풀어 줌 (브라우저 메모리)
function setPreview(url) {
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value)
  previewUrl.value = url
}
onBeforeUnmount(() => setPreview(''))
</script>

<style scoped>
.capture-page {
  max-width: 560px;
}

.capture-drop {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 260px;
  overflow: hidden;
  border: 2px dashed var(--color-border-strong);
  border-radius: var(--radius-xl);
  background: var(--color-surface);
  cursor: pointer;
  transition: background-color 0.16s;
}

.capture-drop:not(.is-disabled):hover {
  background: var(--color-primary-soft);
}

/* 파일 입력칸은 숨겨져 있으므로, 키보드로 고르면 이 칸에 테두리를 보여 줌 */
.capture-drop:has(+ input:focus-visible) {
  outline: 3px solid var(--color-focus);
  outline-offset: 2px;
}

.capture-drop.is-dragging {
  border-color: var(--bs-primary);
  background: var(--color-primary-soft);
}

.capture-drop.is-disabled {
  cursor: default;
  opacity: 0.6;
}

.capture-preview {
  max-width: 100%;
  max-height: 420px;
  object-fit: contain;
}
</style>
