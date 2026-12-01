<!--
  화면 가운데에 뜨는 공통 모달(창)입니다.
  확인 창(버림, 보관 위치 변경), 가입 안내 창 등에 사용합니다.
  open이 true면 열리고, 바깥(어두운 배경)을 누르거나 Esc를 누르면 close 이벤트를 보냅니다.

  사용 예:
    <BaseModal :open="isOpen" title="재료를 버릴까요?" @close="isOpen = false">
      우유 1L · 3,200원어치가 폐기로 기록돼요.
      <template #footer>
        <BaseButton variant="outline" @click="isOpen = false">취소</BaseButton>
        <BaseButton variant="danger" @click="discard">버림</BaseButton>
      </template>
    </BaseModal>
-->
<template>
  <!-- body 맨 끝에 그려서 다른 화면 요소 아래에 깔리지 않게 함 -->
  <Teleport to="body">
    <Transition name="modal">
      <!-- 어두운 배경: 누르면 닫기 -->
      <div v-if="open" class="backdrop" @click.self="close">
        <!-- 모달 상자 -->
        <div
          class="modal"
          :style="{ width }"
          role="dialog"
          aria-modal="true"
          :aria-label="title || undefined"
        >
          <!-- 제목 + 닫기 버튼 -->
          <header v-if="title" class="modal-header">
            <h2 class="modal-title">{{ title }}</h2>
            <button type="button" class="modal-close" aria-label="닫기" @click="close">
              <svg
                width="20"
                height="20"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                aria-hidden="true"
              >
                <path d="M6 6l12 12M18 6L6 18" />
              </svg>
            </button>
          </header>

          <!-- 본문: 모달을 쓰는 화면에서 채움 -->
          <div class="modal-body">
            <slot />
          </div>

          <!-- 아래 버튼 영역: #footer로 넘겼을 때만 표시 -->
          <footer v-if="$slots.footer" class="modal-footer">
            <slot name="footer" />
          </footer>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { onBeforeUnmount, watch } from 'vue'

const props = defineProps({
  // 열림 여부
  open: { type: Boolean, default: false },
  // 제목 (없으면 제목줄과 닫기 버튼을 그리지 않음)
  title: { type: String, default: '' },
  // 모달 너비
  width: { type: String, default: '440px' },
  // false면 바깥 클릭·Esc로 닫히지 않음 (저장 중처럼 닫으면 안 될 때)
  closable: { type: Boolean, default: true },
})

const emit = defineEmits(['close'])

// 닫기 요청 (실제로 닫는 것은 모달을 쓰는 화면에서 open을 false로 바꿔서 함)
function close() {
  if (props.closable) emit('close')
}

// Esc 키로 닫기
function onKeydown(event) {
  if (event.key === 'Escape') close()
}

// 열려 있는 동안: Esc 감지 + 뒤 화면 스크롤 막기
watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) {
      document.addEventListener('keydown', onKeydown)
      document.body.style.overflow = 'hidden'
    } else {
      document.removeEventListener('keydown', onKeydown)
      document.body.style.overflow = ''
    }
  },
  { immediate: true },
)

// 모달이 열린 채로 화면을 떠날 때도 정리
onBeforeUnmount(() => {
  document.removeEventListener('keydown', onKeydown)
  document.body.style.overflow = ''
})
</script>

<style scoped>
/* 어두운 배경 */
.backdrop {
  position: fixed;
  inset: 0;
  z-index: 900; /* 토스트(1000)보다 아래 */
  background: rgba(27, 31, 28, 0.45); /* 배경 어둡기 */
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
}

/* 모달 상자 */
.modal {
  max-width: 100%;
  max-height: calc(100vh - 48px);
  overflow-y: auto; /* 내용이 길면 상자 안에서 스크롤 */
  background: var(--color-surface);
  border-radius: var(--radius-xl);
  padding: 24px;
  display: flex;
  flex-direction: column;
  gap: 16px;
  box-shadow: 0 16px 48px rgba(27, 31, 28, 0.2);
}

/* 제목줄 */
.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.modal-title {
  margin: 0;
  font-size: 18px;
  font-weight: 800;
}

/* 닫기(X) 버튼 */
.modal-close {
  width: 36px;
  height: 36px;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--color-text-muted);
  display: flex;
  align-items: center;
  justify-content: center;
}

.modal-close:hover {
  background: var(--color-surface-muted);
}

/* 본문 */
.modal-body {
  font-size: 15px;
  line-height: 1.6;
  color: var(--color-text-sub);
}

/* 아래 버튼 영역: 오른쪽 정렬 */
.modal-footer {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

/* 열리고 닫히는 효과 (Transition name="modal") */
.modal-enter-active,
.modal-leave-active {
  transition: opacity 0.2s;
}

.modal-enter-active .modal,
.modal-leave-active .modal {
  transition: transform 0.2s;
}

.modal-enter-from,
.modal-leave-to {
  opacity: 0;
}

.modal-enter-from .modal,
.modal-leave-to .modal {
  transform: translateY(12px); /* 살짝 아래에서 올라옴 */
}
</style>
