<!--
  화면 오른쪽에서 밀려 나오는 공통 서랍(패널)입니다.
  냉장고 재고 상세처럼 뒤 화면을 보면서 쓰는 내용에 사용합니다. (뒤 화면을 어둡게 하거나 스크롤을 막지 않음)
  open이 true면 열리고, 닫기 버튼이나 Esc를 누르면 close 이벤트를 보냅니다.

  사용 예:
    <BaseDrawer :open="isOpen" title="두부" @close="isOpen = false">
      상세 내용
      <template #footer>
        <BaseButton variant="outline">다 씀</BaseButton>
      </template>
    </BaseDrawer>
-->
<template>
  <!-- body 맨 끝에 그려서 다른 화면 요소 아래에 깔리지 않게 함 -->
  <Teleport to="body">
    <Transition name="drawer">
      <aside v-if="open" class="drawer" :style="{ width }" :aria-label="title || undefined">
        <!-- 제목 + 닫기 버튼 -->
        <header class="drawer-header">
          <h2 class="drawer-title">{{ title }}</h2>
          <button type="button" class="drawer-close" aria-label="닫기" @click="close">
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

        <!-- 본문: 서랍을 쓰는 화면에서 채움 (길면 이 안에서만 스크롤) -->
        <div class="drawer-body">
          <slot />
        </div>

        <!-- 아래 버튼 영역: #footer로 넘겼을 때만 표시 -->
        <footer v-if="$slots.footer" class="drawer-footer">
          <slot name="footer" />
        </footer>
      </aside>
    </Transition>
  </Teleport>
</template>

<script setup>
import { onBeforeUnmount, watch } from 'vue'

const props = defineProps({
  // 열림 여부
  open: { type: Boolean, default: false },
  // 제목
  title: { type: String, default: '' },
  // 서랍 너비
  width: { type: String, default: '400px' },
  // false면 Esc로 닫히지 않음 (서랍 위에 확인 창이 열려 있을 때 둘이 함께 닫히지 않게)
  closable: { type: Boolean, default: true },
})

const emit = defineEmits(['close'])

// 닫기 요청 (실제로 닫는 것은 서랍을 쓰는 화면에서 open을 false로 바꿔서 함)
function close() {
  emit('close')
}

// Esc 키로 닫기 (closable이 false면 무시)
function onKeydown(event) {
  if (event.key === 'Escape' && props.closable) close()
}

// 열려 있는 동안만 Esc 감지 (모달과 달리 뒤 화면 스크롤은 막지 않음)
watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) {
      document.addEventListener('keydown', onKeydown)
    } else {
      document.removeEventListener('keydown', onKeydown)
    }
  },
  { immediate: true },
)

// 서랍이 열린 채로 화면을 떠날 때도 정리
onBeforeUnmount(() => {
  document.removeEventListener('keydown', onKeydown)
})
</script>

<style scoped>
/* 서랍: 상단 메뉴 아래부터 화면 맨 아래까지, 오른쪽 끝에 고정 */
.drawer {
  position: fixed;
  top: var(--header-height); /* 상단 메뉴는 가리지 않음 */
  right: 0;
  bottom: 0;
  z-index: 800; /* 모달(900)·토스트(1000)보다 아래 */
  display: flex;
  flex-direction: column;
  max-width: 100vw; /* 좁은 화면에서 넘치지 않게 */
  background: var(--color-surface);
  box-shadow: -8px 0 24px rgba(27, 31, 28, 0.12); /* 왼쪽 그림자 */
}

/* 제목줄 */
.drawer-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 20px 24px;
  border-bottom: 1px solid var(--color-border);
}

.drawer-title {
  margin: 0;
  font-size: 18px;
  font-weight: 800;
}

.drawer-close {
  display: inline-flex;
  padding: 6px;
  border: 0;
  border-radius: var(--radius-sm);
  background: none;
  color: var(--color-text-muted);
  cursor: pointer;
}

.drawer-close:hover {
  background: var(--color-surface-muted);
}

/* 본문: 남은 높이를 모두 쓰고, 넘치면 이 안에서 스크롤 */
.drawer-body {
  flex: 1;
  overflow-y: auto;
  padding: 20px 24px;
}

/* 아래 버튼 영역 */
.drawer-footer {
  display: flex;
  gap: 8px;
  padding: 16px 24px;
  border-top: 1px solid var(--color-border);
}

/* 열고 닫을 때: 오른쪽 밖에서 밀려 들어오고 밀려 나감 */
.drawer-enter-active,
.drawer-leave-active {
  transition: transform 0.25s ease; /* 움직이는 시간 */
}

.drawer-enter-from,
.drawer-leave-to {
  transform: translateX(100%); /* 자기 너비만큼 오른쪽 밖 */
}
</style>
