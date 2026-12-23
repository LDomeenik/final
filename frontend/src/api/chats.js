/*
 * 나눔 글 1:1 채팅 API입니다. (COM-10, API 명세 3.6)
 * 화면에서는 axios 대신 이 함수들을 불러서 사용합니다.
 */

import client from './client'

// POST /posts/{id}/chat/ -> 채팅방 정보 (이미 있으면 그 방)
// { room_id, partner, post, partner_last_read_id, is_blocked_by_me, closed_reason }
// closed_reason: 메시지를 보낼 수 없는 이유 (보낼 수 있으면 null)
export async function openChat(postId) {
  const { data } = await client.post(`/posts/${postId}/chat/`)
  return data
}

// GET /chats/ -> { results, next, has_next } (최근에 대화한 순 20개씩)
// results: [{ room_id, partner, post, last_message, unread_cnt }]
export async function fetchChats(cursor) {
  const { data } = await client.get('/chats/', { params: { cursor } })
  return data
}

// DELETE /chats/{id}/ -> 204 (내 화면에서만 사라지고, 새 메시지가 오면 그 메시지부터 다시 보임)
export async function deleteChat(roomId) {
  await client.delete(`/chats/${roomId}/`)
}

// GET /chats/{id}/messages/ -> { room, results, has_more } (오래된 순 최대 30개)
// before: 이 번호보다 앞의 메시지 (없으면 가장 최근 메시지)
export async function fetchMessages(roomId, before) {
  const { data } = await client.get(`/chats/${roomId}/messages/`, { params: { before } })
  return data
}

// POST /chats/{id}/messages/ -> 201 메시지
// body: { content, image_path } (둘 중 하나는 있어야 함, image_path는 uploadImage가 준 경로)
export async function sendMessage(roomId, body) {
  const { data } = await client.post(`/chats/${roomId}/messages/`, body)
  return data
}

// PATCH /chat-messages/{id}/ -> 메시지
export async function updateMessage(id, content) {
  const { data } = await client.patch(`/chat-messages/${id}/`, { content })
  return data
}

// DELETE /chat-messages/{id}/ -> 204
export async function deleteMessage(id) {
  await client.delete(`/chat-messages/${id}/`)
}

// POST /chats/{id}/read/ -> 204 (messageId: 화면에 보인 마지막 메시지 번호)
export async function readChat(roomId, messageId) {
  await client.post(`/chats/${roomId}/read/`, { message_id: messageId })
}

// 상대 차단 / 해제 -> 채팅방 정보
export async function blockPartner(roomId) {
  const { data } = await client.post(`/chats/${roomId}/block/`)
  return data
}
export async function unblockPartner(roomId) {
  const { data } = await client.delete(`/chats/${roomId}/block/`)
  return data
}

// POST /chats/{id}/report/ -> 204 (같은 대상을 이미 신고했으면 409)
// body: { reason, detail, message_id } (reason: abuse | fraud | sexual | spam | etc, message_id가 null이면 상대를 신고)
export async function reportChat(roomId, body) {
  await client.post(`/chats/${roomId}/report/`, body)
}
