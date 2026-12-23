<!--
  냉동실·냉장실 두 칸짜리 작은 냉장고 그림입니다. 누르는 기능은 없고 보여 주기만 합니다.
  캡처 확인(넣을 재료)과 요리 완료(요리하고 난 뒤 남는 재료) 화면에서 씁니다.
-->
<template>
  <div class="mini-fridge">
    <section v-for="room in rooms" :key="room.title" class="room">
      <h3 class="title">{{ room.title }}</h3>
      <ul v-if="room.items.length" class="items">
        <li
          v-for="item in room.items"
          :key="item.key"
          :class="['item', { 'is-out': item.state === 'out', 'is-less': item.state === 'less' }]"
        >
          <IngredientIcon :name="item.name" class="picture" />
          <span class="name">{{ item.name }}</span>
          <span v-if="item.note" class="note">{{ item.note }}</span>
        </li>
      </ul>
      <p v-else class="empty">{{ emptyText }}</p>
    </section>
  </div>
</template>

<script setup>
import { computed } from 'vue'

import IngredientIcon from '@/components/common/IngredientIcon.vue'

const props = defineProps({
  // 재료 목록: [{ key, name, note, state }]
  // state: 'out'(다 씀, 흐리게) | 'less'(일부만 씀, 강조) | 없음
  freezer: { type: Array, required: true },
  cold: { type: Array, required: true },
  // 칸이 비었을 때 문구
  emptyText: { type: String, default: '비어 있어요' },
})

const rooms = computed(() => [
  { title: '냉동실', items: props.freezer },
  { title: '냉장실', items: props.cold },
])
</script>

<style scoped>
.mini-fridge {
  display: grid;
  gap: 11px;
  padding: 13px;
  border-radius: 34px;
  background: var(--color-fridge);
  box-shadow:
    inset 0 3px 1px var(--color-fridge-light),
    inset 0 -5px 2px var(--color-fridge-dark),
    0 18px 30px -18px rgb(122 42 28 / 35%);
}

.room {
  overflow: hidden;
  padding: 14px 16px 16px;
  border-radius: 8px 8px 22px 22px;
  background: #faf7f2;
  box-shadow: inset 0 5px 9px -4px rgb(37 34 30 / 20%);
}

.room:first-child {
  border-radius: 22px 22px 8px 8px;
  background: var(--color-ice);
}

.title {
  margin-bottom: 4px;
  color: var(--color-text-muted);
  font-size: 14px;
  font-weight: 600;
}

.items {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  row-gap: 14px;
  margin: 0;
  padding: 0;
  list-style: none;
}

/* 재료 하나: 그림 아래에 유리 선반, 새로 들어오면 위에서 내려놓는 움직임 */
.item {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}

.picture {
  position: relative;
  top: 5px;
  z-index: 1;
  animation: put-in 0.32s cubic-bezier(0.2, 0.8, 0.3, 1);
}

@keyframes put-in {
  from {
    opacity: 0;
    transform: translateY(-22px);
  }
}

.name {
  width: 100%;
  padding: 10px 2px 0;
  border-top: 6px solid var(--color-glass);
  font-weight: 700;
  line-height: 1.3;
}

.note {
  color: var(--color-text-muted);
  font-size: 13px;
  font-variant-numeric: tabular-nums;
}

.is-out .picture {
  opacity: 0.32;
  filter: grayscale(1);
}

.is-out .name {
  color: var(--color-text-muted);
  font-weight: 500;
}

.is-less .note {
  color: var(--color-primary-dark);
  font-weight: 600;
}

.empty {
  margin: 0;
  padding: 20px 0;
  color: var(--color-text-muted);
  font-size: 14px;
  text-align: center;
}
</style>
