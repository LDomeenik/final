/*
 * 캡처 API 함수 모음입니다. (INV-01·02)
 * 결제내역 캡처를 올리면 서버가 비전 LLM으로 품목·구매일을 읽어 돌려줍니다.
 */

import client from './client'

// POST /captures/ (multipart) -> 캡처·인식 결과 (인식에 실패해도 201, status = failed)
// 같은 이미지로 이미 저장한 캡처가 있으면 409 duplicate_capture (detail: { capture_id, confirmed_at })
export async function uploadCapture(file) {
  const form = new FormData()
  form.append('image', file)
  const { data } = await client.post('/captures/', form)
  return data
}

// GET /captures/{id}/ -> 업로드 응답과 같은 형식 (새로고침해도 다시 그릴 수 있게)
export async function fetchCapture(id) {
  const { data } = await client.get(`/captures/${id}/`)
  return data
}

// POST /captures/{id}/retry/ -> 실패한 캡처를 저장된 원본으로 다시 인식
export async function retryCapture(id) {
  const { data } = await client.post(`/captures/${id}/retry/`)
  return data
}

// POST /captures/{id}/confirm/ -> { capture_id, status, created_items: [{ item_id, event_id, ... }], warnings, badges_earned }
// purchaseDate: 'YYYY-MM-DD', items: 캡처의 모든 품목 (제외한 품목도 포함)
//   [{ capture_item_id, is_excluded, ingredient_id 또는 group_id }]
export async function confirmCapture(id, purchaseDate, items) {
  const { data } = await client.post(`/captures/${id}/confirm/`, {
    purchase_date: purchaseDate,
    items,
  })
  return data
}

// POST /captures/{id}/add-items/ -> { capture_id, created_items, badges_earned }
// 저장한 캡처에서 빠뜨린 품목만 추가: items [{ capture_item_id, ingredient_id 또는 group_id }]
export async function addCaptureItems(id, items) {
  const { data } = await client.post(`/captures/${id}/add-items/`, { items })
  return data
}
