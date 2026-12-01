<!-- 
  서비스 전체에서 쓰는 공통 버튼입니다.
  variant로 모양(초록·진한 초록·흰색·연한 초록·경고), size로 크기를 고르고,
  to를 넣으면 페이지 이동 링크(RouterLink), 없으면 일반 버튼으로 동작합니다.
-->

<template>
  <!-- 페이지 이동 링크 (disabled면 링크도 막음) -->
  <RouterLink
    v-if="to"
    :to="to"
    :class="[classes, { 'is-disabled': disabled }]"
    :aria-disabled="disabled"
    :tabindex="disabled ? -1 : undefined"
  >
    <slot />
  </RouterLink>

  <!-- 일반 버튼 -->
  <button v-else :type="type" :class="classes" :disabled="disabled">
    <slot />
  </button>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  // 모양: primary(초록) | dark(진한 초록) | outline(흰색+테두리) | soft(연한 초록) | danger(경고)
  variant: {
    type: String,
    default: 'primary',
  },
  // 크기: md(기본, 높이 46px) | sm(작게, 높이 36px)
  size: {
    type: String,
    default: 'md',
  },
  // 넣으면 버튼 대신 페이지 이동 링크로 동작
  to: {
    type: [String, Object],
    default: null,
  },
  // 버튼 종류: button | submit (폼 제출 버튼이면 submit)
  type: {
    type: String,
    default: 'button',
  },
  // 누를 수 없는 상태
  disabled: {
    type: Boolean,
    default: false,
  },
  // 가로를 꽉 채움
  block: {
    type: Boolean,
    default: false,
  },
})

// 모양·크기에 맞는 클래스 이름 목록
const classes = computed(() => [
  'btn',
  `btn--${props.variant}`,
  `btn--${props.size}`,
  { 'btn--block': props.block },
])
</script>

<style scoped>
/* 공통 모양 */
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px; /* 아이콘과 글자 사이 간격 */
  border: 1px solid transparent;
  border-radius: var(--radius-md); /* 모서리 둥글기 */
  font-weight: 700;
  white-space: nowrap;
  transition:
    background-color 0.15s,
    opacity 0.15s;
}

/* 크기 */
.btn--md {
  height: 46px;
  padding: 0 18px;
  font-size: 14px;
}

.btn--sm {
  height: 36px;
  padding: 0 12px;
  font-size: 13px;
}

.btn--block {
  width: 100%;
}

/* 모양: 초록 (일반적인 주요 버튼) */
.btn--primary {
  background: var(--color-primary);
  color: #fff;
}

.btn--primary:hover {
  background: var(--color-primary-dark);
  color: #fff;
}

/* 모양: 진한 초록 (화면에서 가장 중요한 버튼, 예: 캡처 불러오기) */
.btn--dark {
  background: var(--color-primary-deep);
  color: #fff;
  font-weight: 800;
}

.btn--dark:hover {
  background: var(--color-primary-dark);
  color: #fff;
}

/* 모양: 흰색 + 테두리 (보조 버튼, 예: 직접 추가) */
.btn--outline {
  background: var(--color-surface);
  border-color: var(--color-border-strong);
  color: var(--color-text);
}

.btn--outline:hover {
  background: var(--color-surface-muted);
  color: var(--color-text);
}

/* 모양: 연한 초록 (가벼운 강조, 예: 다른 추천 보기) */
.btn--soft {
  background: var(--color-primary-soft);
  color: var(--color-primary-dark);
}

.btn--soft:hover {
  background: #d6eadd;
  color: var(--color-primary-dark);
}

/* 모양: 경고 (되돌리기 어려운 동작, 예: 버림) */
.btn--danger {
  background: var(--color-warning);
  color: #fff;
}

.btn--danger:hover {
  background: var(--color-warning-text);
  color: #fff;
}

/* 누를 수 없는 상태 */
.btn:disabled,
.btn.is-disabled {
  opacity: 0.45;
  cursor: not-allowed;
  pointer-events: none;
}
</style>
