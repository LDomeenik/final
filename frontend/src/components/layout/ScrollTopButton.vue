<!--
  화면 맨 위로 올라가는 버튼입니다. (FE-00, DefaultLayout에 한 번만 넣음)
  화면 하나 높이만큼 내려갔을 때만 오른쪽 아래에 나타납니다.
-->
<template>
  <Transition name="scroll-top">
    <button v-if="isShown" type="button" class="scroll-top" aria-label="맨 위로" @click="goTop">
      <img :src="arrowIcon" alt="" width="22" height="22" />
    </button>
  </Transition>
</template>

<script setup>
import arrowIcon from 'bootstrap-icons/icons/arrow-up.svg'
import { onMounted, onUnmounted, ref } from 'vue'

const isShown = ref(false)

function update() {
  isShown.value = window.scrollY > window.innerHeight
}

function goTop() {
  // 움직임을 줄이도록 설정한 기기에서는 바로 이동
  const isReduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  window.scrollTo({ top: 0, behavior: isReduced ? 'auto' : 'smooth' })
}

onMounted(() => window.addEventListener('scroll', update, { passive: true }))
onUnmounted(() => window.removeEventListener('scroll', update))
</script>

<style scoped>
/* 화면 아래에 붙는 바(내 재료의 추천 버튼 등)와 하단 탭을 가리지 않는 높이 */
.scroll-top {
  position: fixed;
  right: max(20px, env(safe-area-inset-right));
  bottom: calc(var(--tabbar-height) + 100px);
  z-index: 99;
  display: grid;
  width: 48px;
  height: 48px;
  place-items: center;
  border: 1px solid var(--color-border);
  border-radius: 50%;
  background: var(--color-surface);
  box-shadow: 0 4px 14px rgb(0 0 0 / 14%);
}

.scroll-top:hover {
  background: var(--color-surface-muted);
}

.scroll-top-enter-active,
.scroll-top-leave-active {
  transition: opacity 0.2s;
}

.scroll-top-enter-from,
.scroll-top-leave-to {
  opacity: 0;
}
</style>
