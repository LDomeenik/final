/*
 * 알림 API입니다. (NOTI-02, API 명세 3.7)
 * 화면에서는 axios 대신 이 함수들을 불러서 사용합니다.
 */

import client from './client'

// GET /notifications/unread-count/ -> 안 읽은 알림 수
export async function fetchUnreadCount() {
  const { data } = await client.get('/notifications/unread-count/')
  return data.unread_count
}

// GET /notifications/ -> { results, next, has_next } (최근 30일, 최신순 20개씩)
// results: [{ notification_id, notif_type, message, actor, target: { type, id, exists }, is_read, created_at }]
export async function fetchNotifications(cursor) {
  const { data } = await client.get('/notifications/', { params: { cursor } })
  return data
}

// POST /notifications/{id}/read/ -> 204
export async function readNotification(id) {
  await client.post(`/notifications/${id}/read/`)
}

// DELETE /notifications/{id}/ -> 204
export async function deleteNotification(id) {
  await client.delete(`/notifications/${id}/`)
}

// DELETE /notifications/ -> 204 (전체 삭제)
export async function deleteAllNotifications() {
  await client.delete('/notifications/')
}

// POST /notifications/read-all/ -> 204
export async function readAllNotifications() {
  await client.post('/notifications/read-all/')
}
