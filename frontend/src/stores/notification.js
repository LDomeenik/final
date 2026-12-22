/*
 * 상단 종 아이콘에 보여 줄 안 읽은 알림 수를 관리하는 파일입니다. (NOTI-02)
 * 상단 메뉴가 주기적으로 refresh를 부르고, 알림 화면에서 읽음 처리한 뒤에도 부릅니다.
 */

import { defineStore } from 'pinia'
import { ref } from 'vue'

import { fetchUnreadCount } from '@/api/notifications'
import { getRefresh } from '@/api/token'

export const useNotificationStore = defineStore('notification', () => {
  const unreadCount = ref(0)

  // 서버 값으로 다시 맞춤 (비회원이면 0)
  async function refresh() {
    if (!getRefresh()) {
      unreadCount.value = 0
      return
    }
    try {
      unreadCount.value = await fetchUnreadCount()
    } catch {
      // 다음 확인 때 다시 시도하므로 실패해도 알리지 않음
    }
  }

  return { unreadCount, refresh }
})
