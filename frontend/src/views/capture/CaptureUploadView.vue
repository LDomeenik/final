<!--
  캡처 업로드 화면입니다. (INV-01, 로그인 필요)
  결제내역 캡처를 올리면 서버가 품목·구매일을 읽고, 모두 읽으면 확인 화면으로 이동합니다.
  - 올리는 방법 세 가지: 눌러서 고르기, 끌어다 놓기, 붙여넣기(Ctrl+V). 모두 addFiles를 거침
  - 한 번에 5장까지 담고, 읽기 전에 뺄 수 있음 (담은 캡처는 "재료 읽기"를 눌러야 서버로 보냄)
  - 한 장씩 차례로 읽음 (한 장에 최대 20초) → 그동안 몇 번째인지 표시, 버튼 잠금
  - 여러 장이면 확인 화면을 한 장씩 이어서 보여 줌 (/captures/12?batch=12,13,14)
  - 같은 이미지로 이미 확정한 캡처(409 duplicate_capture): 한 장이면 확인 창, 여러 장이면 그 캡처만 건너뜀
  - 읽지 못한 캡처(status = failed)는 이 화면에서 다시 시도하거나 빼고 넘어감
-->
<template>
  <section class="capture-page mx-auto">
    <h1 class="mb-1">캡처로 재료 체크</h1>
    <p class="text-body-secondary mb-4">
      장보기 앱의 결제내역 화면을 캡처해서 올리면 산 재료와 구매일을 읽어 와요.
    </p>

    <!-- 담은 캡처 -->
    <ul
      v-if="captures.length > 0"
      :class="['capture-grid list-unstyled mb-3', { 'is-dragging': isDragging }]"
    >
      <li v-for="(capture, index) in captures" :key="capture.key">
        <div class="capture-thumb">
          <img :src="capture.url" :alt="`${index + 1}번째 캡처`" />
          <button
            v-if="!isBusy"
            type="button"
            class="capture-remove"
            :aria-label="`${index + 1}번째 캡처 빼기`"
            title="빼기"
            @click="remove(capture)"
          >
            <span aria-hidden="true">×</span>
          </button>
          <span v-if="STATUS_LABELS[capture.status]" :class="['capture-status', capture.status]">
            {{ STATUS_LABELS[capture.status] }}
          </span>
        </div>
        <p v-if="capture.message" class="small text-danger mt-1 mb-0">{{ capture.message }}</p>
      </li>
      <li v-if="canPick && captures.length < MAX_COUNT">
        <label for="capture-file" class="capture-add">
          <span class="fw-bold">{{ isDragging ? '여기에 놓기' : '+ 더 담기' }}</span>
          <span class="small text-body-secondary">{{ captures.length }}/{{ MAX_COUNT }}장</span>
        </label>
      </li>
    </ul>

    <!-- 아직 담은 캡처가 없을 때 -->
    <label v-else for="capture-file" :class="['capture-drop mb-3', { 'is-dragging': isDragging }]">
      <span v-if="isDragging" class="fw-bold text-center p-4">여기에 놓으면 캡처를 불러와요</span>
      <span v-else class="text-center p-4">
        <span class="d-block fw-bold mb-1">캡처를 끌어다 놓거나 눌러서 골라 주세요</span>
        <span class="d-block mb-2">화면을 캡처한 뒤 {{ pasteKey }}로 붙여넣어도 돼요</span>
        <span class="small text-body-secondary">
          jpg, png, webp 이미지, 한 장에 10MB 이하, {{ MAX_COUNT }}장까지
        </span>
      </span>
    </label>
    <input
      id="capture-file"
      type="file"
      accept="image/jpeg,image/png,image/webp"
      multiple
      class="visually-hidden"
      :disabled="isBusy"
      @change="onPick"
    />

    <p class="small text-body-secondary mb-3">
      캡처는 인식을 위해 외부 AI로 전송되며, 확정 후 7일 뒤 삭제돼요.
    </p>

    <!-- 고른 파일 문제 안내 -->
    <div v-if="errorMessage" class="alert alert-danger" role="alert">{{ errorMessage }}</div>

    <div class="d-grid gap-2">
      <BaseButton
        v-if="isBusy || waiting.length > 0 || done.length === 0"
        size="lg"
        :disabled="isBusy || waiting.length === 0"
        @click="readAll"
      >
        {{ readLabel }}
      </BaseButton>
      <BaseButton
        v-if="!isBusy && done.length > 0"
        :variant="waiting.length > 0 ? 'soft' : 'primary'"
        size="lg"
        @click="openReview"
      >
        읽은 캡처 {{ done.length }}장 확인하기
      </BaseButton>
      <BaseButton variant="outline" size="lg" :to="{ name: 'fridge' }" :disabled="isBusy">
        취소
      </BaseButton>
    </div>

    <!-- 같은 이미지 확인 창 (한 장만 올렸을 때) -->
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
const MAX_COUNT = 5 // 한 번에 담을 수 있는 캡처 수 (화면에서만 정한 값)

// 캡처 위에 붙는 상태 글자 (ready: 아직 읽지 않음)
const STATUS_LABELS = {
  reading: '읽는 중…',
  done: '읽기 완료',
  failed: '읽지 못함',
  duplicate: '이미 등록함',
}

// 담은 캡처 [{ key, file, url, status, message, captureId }]
// url: 미리 보기용 임시 주소, captureId: 서버에 저장된 번호 (읽은 뒤)
const captures = ref([])
let nextKey = 1

const isBusy = ref(false) // 인식 요청 중
const isDragging = ref(false) // 파일을 끌고 화면 위에 있는 중
const errorMessage = ref('')
const duplicate = ref(null) // 409 duplicate_capture의 detail ({ capture_id, confirmed_at })
let isLeft = false // 읽는 동안 다른 화면으로 떠났는지

const waiting = computed(() => captures.value.filter((c) => ['ready', 'failed'].includes(c.status)))
const done = computed(() => captures.value.filter((c) => c.status === 'done'))

const readLabel = computed(() => {
  const total = captures.value.length
  if (isBusy.value) {
    if (total === 1) return '캡처를 읽는 중이에요… (최대 20초)'
    const current = captures.value.findIndex((c) => c.status === 'reading') + 1
    return `캡처를 읽는 중이에요… (${total}장 중 ${current}번째)`
  }
  if (waiting.value.length > 0 && waiting.value.every((c) => c.status === 'failed')) {
    return '다시 시도'
  }
  return waiting.value.length > 1 ? `캡처 ${waiting.value.length}장에서 재료 읽기` : '재료 읽기'
})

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
  isLeft = true
  for (const [name, handler] of Object.entries(windowEvents)) {
    window.removeEventListener(name, handler)
  }
  for (const capture of captures.value) URL.revokeObjectURL(capture.url)
})

// 눌러서 고르기
function onPick(event) {
  const files = [...event.target.files]
  event.target.value = '' // 같은 파일을 다시 골라도 change가 일어나게
  if (files.length > 0) addFiles(files)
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
  if (canPick.value) addFiles([...event.dataTransfer.files])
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
  addFiles(files)
}

// 담을 수 없는 이유 (담을 수 있으면 빈 글자, 보내기 전에 바로 알려 주기)
function getProblem(file) {
  if (!TYPES.includes(file.type)) return 'jpg, png, webp 이미지만 올릴 수 있어요.'
  if (file.size > MAX_BYTES) return '10MB 이하의 이미지만 올릴 수 있어요.'
  const isPicked = captures.value.some(
    ({ file: other }) =>
      other.name === file.name &&
      other.size === file.size &&
      other.lastModified === file.lastModified,
  )
  if (isPicked) return '이미 담은 캡처예요.'
  if (captures.value.length >= MAX_COUNT) return `캡처는 한 번에 ${MAX_COUNT}장까지 담을 수 있어요.`
  return ''
}

// 캡처 담기: 문제가 있는 파일만 빼고 나머지는 담음
function addFiles(files) {
  const problems = new Set()
  for (const file of files) {
    const problem = getProblem(file)
    if (problem) {
      problems.add(problem)
      continue
    }
    captures.value.push({
      key: nextKey++,
      file,
      url: URL.createObjectURL(file),
      status: 'ready',
      message: '',
      captureId: null,
    })
  }
  errorMessage.value = [...problems].join(' ')
}

// 담은 캡처 빼기 (미리 보기 주소도 풀어 줌)
function remove(capture) {
  URL.revokeObjectURL(capture.url)
  captures.value = captures.value.filter((c) => c.key !== capture.key)
  errorMessage.value = ''
}

// 한 장 읽기 (실패한 캡처는 파일을 다시 보내지 않고 서버에 저장된 원본으로)
async function read(capture) {
  capture.status = 'reading'
  capture.message = ''
  try {
    const result = capture.captureId
      ? await retryCapture(capture.captureId)
      : await uploadCapture(capture.file)
    capture.captureId = result.capture_id
    capture.status = result.status === 'failed' ? 'failed' : 'done'
    capture.message = result.error_message ?? ''
  } catch (error) {
    if (error.code === 'duplicate_capture') {
      capture.status = 'duplicate'
      if (captures.value.length === 1) duplicate.value = error.detail
    } else {
      capture.status = 'failed'
      capture.message = error.message || '캡처를 올리지 못했어요.'
    }
  }
}

// 아직 읽지 않았거나 실패한 캡처를 차례로 읽고, 모두 읽었으면 확인 화면으로
async function readAll() {
  if (isBusy.value || waiting.value.length === 0) return
  isBusy.value = true
  errorMessage.value = ''
  for (const capture of waiting.value) {
    await read(capture)
    if (isLeft) return
  }
  isBusy.value = false
  if (done.value.length === captures.value.length) openReview()
}

// 확인 화면으로 (담은 순서대로 한 장씩)
function openReview() {
  const ids = done.value.map((capture) => capture.captureId)
  router.replace({
    name: 'capture-review',
    params: { id: ids[0] },
    query: ids.length > 1 ? { batch: ids.join(',') } : {},
  })
}

// 전에 저장한 캡처의 확인 화면으로 (다시 인식하지 않음)
function openDuplicate() {
  router.replace({ name: 'capture-review', params: { id: duplicate.value.capture_id } })
}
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

.capture-drop:hover,
.capture-add:hover {
  background: var(--color-primary-soft);
}

/* 파일 입력칸은 숨겨져 있으므로, 키보드로 고르면 이 칸에 테두리를 보여 줌 */
.capture-drop:has(+ input:focus-visible),
.capture-grid:has(+ input:focus-visible) .capture-add {
  outline: 3px solid var(--color-focus);
  outline-offset: 2px;
}

.capture-drop.is-dragging,
.capture-grid.is-dragging .capture-add {
  border-color: var(--bs-primary);
  background: var(--color-primary-soft);
}

/* 담은 캡처 목록 */
.capture-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(120px, 1fr));
  gap: 12px;
}

.capture-thumb,
.capture-add {
  position: relative;
  width: 100%;
  aspect-ratio: 3 / 4;
  overflow: hidden;
  border-radius: var(--radius-lg);
}

.capture-thumb {
  border: 1px solid var(--color-border);
  background: var(--color-surface-muted);
}

.capture-thumb img {
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.capture-add {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  border: 2px dashed var(--color-border-strong);
  background: var(--color-surface);
  cursor: pointer;
}

.capture-remove {
  position: absolute;
  top: 6px;
  right: 6px;
  width: 36px;
  height: 36px;
  border: 0;
  border-radius: 50%;
  background: rgb(37 34 30 / 75%);
  color: #fff;
  font-size: 22px;
  line-height: 1;
}

.capture-status {
  position: absolute;
  bottom: 6px;
  left: 6px;
  padding: 3px 10px;
  border-radius: var(--radius-sm);
  background: var(--color-text);
  color: #fff;
  font-size: 13px;
  font-weight: 600;
}

.capture-status.failed {
  background: var(--bs-danger);
}
</style>
