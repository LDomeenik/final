<!--
  뱃지 그림입니다. (SCR-03)
  icon 값(API의 그림 키)으로 그림을 고르고, 아직 못 받은 뱃지는 회색으로 보여 줍니다.
-->
<template>
  <!-- 뱃지 이름은 옆에 글자로 따로 보여 주므로 화면 읽기 프로그램에서는 건너뜀 -->
  <span
    :class="['badge-icon', { 'is-locked': locked }]"
    :style="{ width: size, height: size }"
    aria-hidden="true"
  >
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      stroke-width="2"
      stroke-linecap="round"
      stroke-linejoin="round"
    >
      <path v-for="path in ICON_PATHS[icon] ?? ICON_PATHS.default" :key="path" :d="path" />
    </svg>
  </span>
</template>

<script setup>
defineProps({
  // 그림 키: capture | share | cook | use_first | streak
  icon: { type: String, required: true },
  size: { type: String, default: '40px' },
  // 아직 못 받은 뱃지인지
  locked: { type: Boolean, default: false },
})

// 그림 키 → 선 그림 (24×24)
const ICON_PATHS = {
  // 카메라
  capture: ['M4 8h3l2-3h6l2 3h3v11H4z', 'M12 16.5a3.2 3.2 0 1 0 0-6.4 3.2 3.2 0 0 0 0 6.4z'],
  // 선물 상자
  share: [
    'M4 11h16v9H4z',
    'M3 7h18v4H3z',
    'M12 7v13',
    'M12 7C9 7 7 3 9.5 3S12 7 12 7s0-4 2.5-4S15 7 12 7z',
  ],
  // 냄비
  cook: ['M5 10h14v7a3 3 0 0 1-3 3H8a3 3 0 0 1-3-3z', 'M2 11h3M19 11h3', 'M9 6V3M15 6V3M12 7V5'],
  // 잎
  use_first: ['M5 19C4 10 10 4 20 4c0 10-6 16-15 15z', 'M5 19l8-8'],
  // 불꽃
  streak: ['M12 3c1 4 6 6 6 11a6 6 0 0 1-12 0c0-2 1-4 2-5 0 2 1 3 2 3 1-3 0-6 2-9z'],
  // 그 외 (별)
  default: ['M12 3l2.7 5.7 6.3.8-4.6 4.3 1.2 6.2-5.6-3.1L6.4 20l1.2-6.2L3 9.5l6.3-.8z'],
}
</script>

<style scoped>
.badge-icon {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  background: var(--color-primary-soft);
  color: var(--bs-primary);
}

.badge-icon svg {
  width: 55%;
  height: 55%;
}

.is-locked {
  background: var(--color-surface-muted);
  color: var(--bs-secondary-color);
}
</style>
