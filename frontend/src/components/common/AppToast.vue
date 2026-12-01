<!--
  화면 아래 가운데에 잠깐 떴다 사라지는 알림(토스트)입니다.
  App.vue에 한 번만 넣어 두고, 띄우는 것은 stores/toast.js의 show()로 합니다.
  점수 변화("+3점 · 재료 다 씀"), 저장 완료 안내, 취소 버튼에 사용합니다.
-->
<template>
  <!-- 나타나고 사라질 때 아래에서 살짝 올라오는 효과 -->
  <Transition name="toast">
    <div
      v-if="toast.current"
      :key="toast.current.id"
      :class="['toast', `toast--${toast.current.type}`]"
      role="status"
      aria-live="polite"
    >
      <span class="toast-message">{{ toast.current.message }}</span>

      <!-- 동작 버튼 (예: 취소) — action을 넘겼을 때만 표시 -->
      <button
        v-if="toast.current.action"
        type="button"
        class="toast-action"
        @click="toast.runAction"
      >
        {{ toast.current.action.label }}
      </button>
    </div>
  </Transition>
</template>

<script setup>
import { useToastStore } from '@/stores/toast'

const toast = useToastStore()
</script>

<style scoped>
/* 토스트 상자 */
.toast {
  position: fixed;
  left: 50%;
  bottom: 40px; /* 화면 아래에서 떨어진 거리 */
  transform: translateX(-50%);
  z-index: 1000; /* 모달보다 위 */
  min-width: 280px;
  max-width: 480px;
  padding: 14px 18px;
  border-radius: var(--radius-lg);
  display: flex;
  align-items: center;
  gap: 16px;
  color: #fff;
  font-size: 14px;
  font-weight: 700;
  box-shadow: 0 8px 24px rgba(27, 31, 28, 0.18);
}

/* 종류별 배경색 */
.toast--info {
  background: var(--color-text); /* 일반 안내: 진한 회색 */
}

.toast--success {
  background: var(--color-primary-dark); /* 점수 +, 저장 완료: 초록 */
}

.toast--warning {
  background: var(--color-warning); /* 점수 -, 폐기: 오렌지 */
}

.toast-message {
  flex: 1;
}

/* 동작 버튼 (예: 취소) */
.toast-action {
  padding: 6px 10px;
  border: none;
  border-radius: var(--radius-sm);
  background: rgba(255, 255, 255, 0.18);
  color: #fff;
  font-size: 13px;
  font-weight: 800;
}

.toast-action:hover {
  background: rgba(255, 255, 255, 0.3);
}

/* 나타나고 사라지는 효과 (Transition name="toast") */
.toast-enter-active,
.toast-leave-active {
  transition:
    opacity 0.2s,
    transform 0.2s;
}

.toast-enter-from,
.toast-leave-to {
  opacity: 0;
  transform: translate(-50%, 12px); /* 12px 아래에서 올라옴 */
}
</style>
