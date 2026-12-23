<!--
  서비스 전체에서 쓰는 공통 버튼입니다. (Bootstrap .btn 기반)
  variant로 모양(빨강·진한 색·바탕 없음·살구색·삭제), size로 크기를 고르고,
  to를 넣으면 페이지 이동 링크(RouterLink), 없으면 일반 버튼으로 동작합니다.
-->

<template>
  <!-- 페이지 이동 링크 (disabled면 링크도 막음) -->
  <RouterLink
    v-if="to"
    :to="to"
    :class="[classes, { disabled }]"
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
  // 모양: primary(빨강) | dark(진한 색) | outline(바탕 없는 보조 버튼) | soft(살구색) | danger(삭제)
  variant: {
    type: String,
    default: 'primary',
  },
  // 크기: md(기본, 48px) | sm(작게, 40px) | lg(화면에서 가장 중요한 버튼, 56px)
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

// variant 이름 → Bootstrap 버튼 클래스 (btn-deep·btn-white·btn-soft는 bootstrap.scss에서 만든 서비스 전용 모양)
const VARIANT_CLASS = {
  primary: 'btn-primary',
  dark: 'btn-deep',
  outline: 'btn-white',
  soft: 'btn-soft',
  danger: 'btn-danger',
}

// 모양·크기에 맞는 Bootstrap 클래스 목록
const classes = computed(() => [
  'btn',
  'd-inline-flex align-items-center justify-content-center gap-1 text-nowrap',
  VARIANT_CLASS[props.variant] ?? VARIANT_CLASS.primary,
  {
    'btn-sm': props.size === 'sm',
    'btn-lg': props.size === 'lg',
    'w-100': props.block,
  },
])
</script>
