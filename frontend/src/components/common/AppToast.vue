<!--
  화면 아래 가운데에 잠깐 떴다 사라지는 알림(토스트)입니다. (Bootstrap .toast 모양)
  App.vue에 한 번만 넣어 두고, 띄우는 것은 stores/toast.js의 show()로 합니다.
  점수 변화("+3점 · 먼저 쓸 재료 1개 소진"), 저장 완료 안내, 되돌리기 버튼에 사용합니다.
-->
<template>
  <!-- 토스트 자리: 화면 아래 가운데 (Bootstrap .toast-container는 모달보다 위에 뜸) -->
  <div class="toast-container position-fixed start-50 translate-middle-x">
    <!-- 나타나고 사라질 때 아래에서 살짝 올라오는 효과 -->
    <Transition name="app-toast">
      <div
        v-if="toast.current"
        :key="toast.current.id"
        :class="['toast show w-auto border-0 shadow', TYPE_CLASS[toast.current.type]]"
        role="status"
        aria-live="polite"
      >
        <div class="d-flex align-items-center gap-3 toast-body fw-bold">
          <span class="flex-grow-1">{{ toast.current.message }}</span>

          <!-- 동작 버튼 (예: 되돌리기) — action을 넘겼을 때만 표시 -->
          <button
            v-if="toast.current.action"
            type="button"
            class="btn btn-sm border-0 text-white fw-bolder bg-white bg-opacity-25"
            @click="toast.runAction"
          >
            {{ toast.current.action.label }}
          </button>
        </div>
      </div>
    </Transition>
  </div>
</template>

<script setup>
import { useToastStore } from '@/stores/toast'

const toast = useToastStore()

// 종류 → Bootstrap 배경 클래스 (info: 진한 회색, success: 초록, warning: 진한 빨강)
const TYPE_CLASS = {
  info: 'text-bg-dark',
  success: 'text-bg-success',
  warning: 'text-bg-danger',
}
</script>

<style scoped>
/* 하단 탭과 화면 아래 버튼을 가리지 않는 높이 */
.toast-container {
  bottom: calc(var(--tabbar-height) + 96px);
  max-width: calc(100vw - 32px);
}

/* 너무 짧은 문구도 일정 너비 유지 */
.toast {
  min-width: 280px;
}

/* 나타나고 사라지는 효과 (Transition name="app-toast") */
.app-toast-enter-active,
.app-toast-leave-active {
  transition:
    opacity 0.2s,
    transform 0.2s;
}

.app-toast-enter-from,
.app-toast-leave-to {
  opacity: 0;
  transform: translateY(12px); /* 12px 아래에서 올라옴 */
}
</style>
