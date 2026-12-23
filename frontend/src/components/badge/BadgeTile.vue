<!--
  뱃지 하나를 그림·이름·상태로 보여 주는 버튼입니다. (SCR-03)
  내 뱃지 도감과 프로필에 붙일 뱃지를 고르는 창에서 같이 사용합니다.
-->
<template>
  <button type="button" :class="['tile', { 'is-selected': selected }]">
    <BadgeIcon :icon="badge.icon" size="48px" :locked="badge.earned_count === 0" />
    <span class="tile-name">{{ badge.name }}</span>
    <span class="tile-status">{{ status }}</span>
  </button>
</template>

<script setup>
import BadgeIcon from './BadgeIcon.vue'

defineProps({
  badge: { type: Object, required: true }, // GET /badges/의 results 한 건
  status: { type: String, required: true }, // 이름 아래 글자 (예: "7/10")
  selected: { type: Boolean, default: false }, // 테두리로 강조할지
})
</script>

<style scoped>
.tile {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  width: 100%;
  height: 100%;
  padding: 12px 4px;
  border: 2px solid transparent;
  border-radius: var(--radius-lg);
  background: none;
  color: inherit;
  text-align: center;
}

.tile:not(:disabled):hover {
  background: var(--color-surface-muted);
}

.tile.is-selected {
  border-color: var(--color-primary);
}

.tile-name {
  margin-top: 4px;
  font-size: 13px;
  font-weight: 700;
  line-height: 1.35;
}

.tile-status {
  color: var(--color-text-muted);
  font-size: 12px;
}
</style>
