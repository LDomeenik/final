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
  // 그림 키: 아래 ICON_PATHS의 이름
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
  // 빈 접시 (한 번에 재료 여러 개)
  empty_plate: [
    'M12 20a8 8 0 1 0 0-16 8 8 0 0 0 0 16z',
    'M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8z',
    'M19 3l.8 1.7 1.7.8-1.7.8L19 8l-.8-1.7-1.7-.8 1.7-.8z',
  ],
  // 잎 두 장 (한 번에 먼저 쓸 재료 여러 개)
  double_leaf: ['M12 20v-8', 'M12 13C12 8 8 5 3 5c0 5 3 9 9 8z', 'M12 11c0-4 3-7 9-7 0 5-3 8-9 7z'],
  // 요리사 모자
  chef: ['M7 13a4 4 0 1 1 1-7.8A4.5 4.5 0 0 1 16 5a4 4 0 1 1 1 8v6H7z', 'M7 16h10'],
  // 장바구니
  cart: ['M3 4h2l2.4 11h10.2L20 7H6', 'M9 20h.01M16 20h.01'],
  // 사진
  photo: ['M4 5h16v14H4z', 'M4 16l5-5 4 4 2-2 5 4', 'M15 9h.01'],
  // 펼친 책
  book: ['M12 6c-2-1.5-5-2-9-2v14c4 0 7 .5 9 2 2-1.5 5-2 9-2V4c-4 0-7 .5-9 2z', 'M12 6v14'],
  // 메달
  medal: ['M12 21a6 6 0 1 0 0-12 6 6 0 0 0 0 12z', 'M8.5 10L5 3h5l2 4 2-4h5l-3.5 7'],
  // 트로피
  trophy: [
    'M7 4h10v5a5 5 0 0 1-10 0z',
    'M7 6H4c0 3 1 5 3.5 5M17 6h3c0 3-1 5-3.5 5',
    'M12 14v4M8 20h8',
  ],
  // 왕관
  crown: ['M4 18h16l1-11-5 4-4-7-4 7-5-4z', 'M4 21h16'],
  // 새싹
  sprout: [
    'M12 20v-9',
    'M12 12c0-4-3-6-8-6 0 5 3 7 8 6z',
    'M12 14c0-3 3-5 7-5 0 4-3 6-7 5z',
    'M7 20h10',
  ],
  // 나무
  tree: ['M12 21v-6', 'M12 3l6 8h-3l4 5H5l4-5H6z'],
  // 하트
  heart: ['M12 20C5 15 3 12 3 8.5A4.5 4.5 0 0 1 12 7a4.5 4.5 0 0 1 9 1.5C21 12 19 15 12 20z'],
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
