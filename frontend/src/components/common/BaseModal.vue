<!--
  화면 가운데에 뜨는 공통 모달(창)입니다. 휴대폰 너비에서는 화면 아래에서 올라옵니다. (Bootstrap .modal 모양, 열고 닫기는 Vue가 관리)
  확인 창, 재료 넣기 창, 안내 창 등에 사용합니다.
  open이 true면 열리고, 바깥(어두운 배경)을 누르거나 Esc를 누르면 close 이벤트를 보냅니다.

  사용 예:
    <BaseModal :open="isOpen" title="전부 없음 처리할까요?" @close="isOpen = false">
      두부 2건이 내 재료에서 빠져요.
      <template #footer>
        <BaseButton variant="outline" @click="isOpen = false">취소</BaseButton>
        <BaseButton @click="turnOff">없음 처리</BaseButton>
      </template>
    </BaseModal>
-->
<template>
  <!-- body 맨 끝에 그려서 다른 화면 요소 아래에 깔리지 않게 함 -->
  <Teleport to="body">
    <Transition name="base-modal">
      <div v-if="open">
        <!-- 어두운 배경 (Bootstrap .modal-backdrop) -->
        <div class="modal-backdrop show" />

        <!-- 모달 영역: 상자 바깥을 누르면 닫기 -->
        <div
          class="modal d-block"
          tabindex="-1"
          role="dialog"
          aria-modal="true"
          :aria-label="title || undefined"
          :style="{ '--bs-modal-width': width }"
          @click.self="close"
        >
          <div
            :class="[
              'modal-dialog modal-dialog-centered',
              { 'modal-dialog-scrollable': scrollable },
            ]"
          >
            <div class="modal-content shadow-lg">
              <!-- 제목 + 닫기 버튼 (제목이 없으면 그리지 않음) -->
              <div v-if="title" class="modal-header">
                <h2 class="modal-title fs-5 fw-bolder">{{ title }}</h2>
                <button type="button" class="btn-close" aria-label="닫기" @click="close" />
              </div>

              <!-- 본문: 모달을 쓰는 화면에서 채움 -->
              <div class="modal-body">
                <slot />
              </div>

              <!-- 아래 버튼 영역: #footer로 넘겼을 때만 표시 (오른쪽 정렬) -->
              <div v-if="$slots.footer" class="modal-footer gap-2">
                <slot name="footer" />
              </div>
            </div>
          </div>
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
  // 모달 너비 (Bootstrap 변수 --bs-modal-width로 전달)
  width: { type: String, default: '440px' },
  // false면 바깥 클릭·Esc로 닫히지 않음 (저장 중처럼 닫으면 안 될 때)
  closable: { type: Boolean, default: true },
  // true면 본문만 스크롤 (제목·버튼 고정). 자동완성 목록처럼 본문 밖으로 펼쳐지는 내용이 있으면 false로 둠
  scrollable: { type: Boolean, default: false },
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
/* 열리고 닫히는 효과 (Transition name="base-modal") */
.base-modal-enter-active,
.base-modal-leave-active {
  transition: opacity 0.2s;
}

.base-modal-enter-active .modal-dialog,
.base-modal-leave-active .modal-dialog {
  transition: transform 0.2s;
}

.base-modal-enter-from,
.base-modal-leave-to {
  opacity: 0;
}

.base-modal-enter-from .modal-dialog,
.base-modal-leave-to .modal-dialog {
  transform: translateY(12px); /* 살짝 아래에서 올라옴 */
}

/* 창 안에서 끝까지 스크롤해도 뒤 화면이 움직이지 않게 */
.modal,
.modal-body {
  overscroll-behavior: contain;
}

/* 닫기 버튼: 누르기 쉬운 44px */
.btn-close {
  width: 44px;
  height: 44px;
  margin: -10px -10px -10px auto;
  padding: 0;
}

/* 휴대폰 너비: 화면 아래에 붙는 창, 버튼은 가로로 꽉 차게 */
@media (max-width: 767.98px) {
  .modal-dialog {
    align-items: flex-end;
    max-width: none;
    min-height: 100%;
    margin: 0;
  }

  .modal-dialog-scrollable {
    height: 100%;
  }

  .modal-dialog-scrollable .modal-content {
    max-height: 92%;
  }

  .modal-content {
    border-radius: 24px 24px 0 0;
    padding-bottom: env(safe-area-inset-bottom);
  }

  .modal-header {
    padding: 20px 20px 0;
  }

  .modal-body {
    padding: 20px;
  }

  .modal-footer {
    flex-wrap: nowrap;
    padding: 0 20px 20px;
  }

  .modal-footer > :deep(*) {
    flex: 1;
    margin: 0;
  }

  .base-modal-enter-from .modal-dialog,
  .base-modal-leave-to .modal-dialog {
    transform: translateY(48px);
  }
}
</style>
