<!--
  냉장고 그림입니다. 칸별 재료 묶음을 받아 냉동 / 냉장(선반·채소칸 + 도어) / 실온 선반 모양으로 배치합니다.
  칸 하나의 모양은 FridgeZone에서, 칸의 위치와 냉장고 테두리는 이 파일에서 정합니다.
-->
<template>
  <div class="fridge-board">
    <!-- 냉장고 몸체 (테두리 안: 냉동 + 냉장) -->
    <div class="fridge-board__cabinet">
      <!-- 위: 냉동칸 -->
      <FridgeZone
        class="zone-freezer"
        label="냉동"
        :groups="groupsByZone.freezer"
        @select="$emit('select', $event)"
      />

      <!-- 아래: 냉장실 (왼쪽 선반·채소칸, 오른쪽 도어) -->
      <div class="fridge-board__fridge">
        <div class="fridge-board__main">
          <FridgeZone
            class="zone-shelf"
            label="냉장"
            :groups="groupsByZone.fridge_shelf"
            @select="$emit('select', $event)"
          />
          <FridgeZone
            class="zone-vegetable"
            label="채소칸"
            :groups="groupsByZone.vegetable"
            @select="$emit('select', $event)"
          />
        </div>
        <FridgeZone
          class="zone-door"
          label="도어"
          :groups="groupsByZone.door"
          @select="$emit('select', $event)"
        />
      </div>
    </div>

    <!-- 냉장고 밖: 실온 선반 -->
    <FridgeZone
      class="zone-room"
      label="실온 선반"
      :groups="groupsByZone.room_shelf"
      @select="$emit('select', $event)"
    />
  </div>
</template>

<script setup>
import FridgeZone from '@/components/fridge/FridgeZone.vue'

defineProps({
  // 칸별 재료 묶음 { freezer: [...], fridge_shelf: [...], vegetable: [...], door: [...], room_shelf: [...] }
  groupsByZone: {
    type: Object,
    required: true,
  },
})

// 부모에게 보내는 이벤트: select(묶음) - 칸 안의 재료를 눌렀을 때 그대로 전달
defineEmits(['select'])
</script>

<style scoped>
/* 전체: 냉장고 몸체 + 실온 선반을 위아래로 */
.fridge-board {
  display: flex;
  flex-direction: column;
  gap: 20px; /* 냉장고와 실온 선반 사이 */
  max-width: 600px; /* 냉장고 그림 최대 너비 */
}

/* 냉장고 몸체: 두꺼운 테두리 + 둥근 모서리 */
.fridge-board__cabinet {
  display: flex;
  flex-direction: column;
  gap: 10px; /* 냉동칸과 냉장실 사이 틈 */
  padding: 10px;
  border-radius: var(--radius-xl);
  background: var(--color-border-strong); /* 냉장고 테두리 색 */
}

/* 냉장실: 왼쪽(선반·채소칸)과 오른쪽(도어)을 나란히 */
.fridge-board__fridge {
  display: flex;
  border-radius: var(--radius-lg);
  background: var(--color-surface);
  min-height: 320px; /* 재료가 적어도 냉장고처럼 보이게 */
}

/* 냉장실 왼쪽: 선반 위, 채소칸 아래 */
.fridge-board__main {
  flex: 1; /* 도어를 뺀 나머지 너비 전부 */
  display: flex;
  flex-direction: column;
  justify-content: space-between; /* 채소칸을 맨 아래로 */
  padding: 12px;
}

/* 칸별 모양 (FridgeZone의 가장 바깥 태그에 붙음) */
.zone-freezer {
  border-radius: var(--radius-lg);
  background: var(--color-freezer-bg);
}

.zone-vegetable {
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-md);
  background: var(--color-surface-muted); /* 채소칸 배경 */
}

.zone-door {
  width: 140px; /* 도어 칸 너비 */
  border-left: 2px solid var(--color-border); /* 냉장실과 도어 경계선 */
}

.zone-room {
  border-bottom: 8px solid var(--color-border-strong); /* 실온 선반 판 */
}
</style>
