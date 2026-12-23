/*
 * 안 읽은 알림 수와 읽음 처리·삭제를 관리하는 파일입니다. (NOTI-02)
 * 상단 메뉴가 주기적으로 refresh를 부릅니다.
 * 상단 알림 목록과 알림 화면은 각자 목록을 갖고 있어서, 읽음 처리와 삭제는 여기서 하고 두 곳이 lastChange를 보고 함께 맞춥니다.
 */

import { defineStore } from 'pinia'
import { ref } from 'vue'

import {
  deleteAllNotifications,
  deleteNotification,
  fetchUnreadCount,
  readAllNotifications,
  readNotification,
} from '@/api/notifications'
import { getRefresh } from '@/api/token'

export const useNotificationStore = defineStore('notification', () => {
  const unreadCount = ref(0)

  // 방금 바꾼 알림 { type: 'read' | 'deleted', id } (전체를 바꿨으면 id가 null)
  const lastChange = ref(null)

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

  // 알림 하나 읽음
  async function readOne(id) {
    await readNotification(id)
    lastChange.value = { type: 'read', id }
    refresh()
  }

  // 모두 읽음
  async function readAll() {
    await readAllNotifications()
    lastChange.value = { type: 'read', id: null }
    await refresh()
  }

  // 알림 하나 삭제
  async function removeOne(id) {
    await deleteNotification(id)
    lastChange.value = { type: 'deleted', id }
    refresh()
  }

  // 전체 삭제
  async function removeAll() {
    await deleteAllNotifications()
    lastChange.value = { type: 'deleted', id: null }
    await refresh()
  }

  // 화면이 가진 목록에 lastChange를 반영한 새 목록
  function applyLastChange(rows) {
    const { type, id } = lastChange.value
    const isTarget = (row) => id === null || row.notification_id === id
    if (type === 'deleted') return rows.filter((row) => !isTarget(row))
    return rows.map((row) => (isTarget(row) ? { ...row, is_read: true } : row))
  }

  return {
    unreadCount,
    lastChange,
    refresh,
    readOne,
    readAll,
    removeOne,
    removeAll,
    applyLastChange,
  }
})
