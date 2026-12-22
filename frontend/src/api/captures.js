/*
 * 캡처 API 함수 모음입니다. (INV-01·02)
 * 결제내역 캡처를 올리면 서버가 비전 LLM으로 품목·구매일을 읽어 돌려줍니다.
 */

import client from './client'

// POST /captures/ (multipart) -> 캡처·인식 결과 (인식에 실패해도 201, status = failed)
// allowDuplicate: 같은 이미지 경고(409 duplicate_capture)를 넘기고 진행
export async function uploadCapture(file, allowDuplicate = false) {
  const form = new FormData()
  form.append('image', file)
  if (allowDuplicate) form.append('allow_duplicate', 'true')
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

// POST /captures/{id}/confirm/ -> { capture_id, status, created_items: [{ item_id, event_id, ... }], warnings }
// purchaseDate: 'YYYY-MM-DD', items: 캡처의 모든 품목 (제외한 품목도 포함)
//   [{ capture_item_id, is_excluded, ingredient_id 또는 group_id }]
export async function confirmCapture(id, purchaseDate, items) {
  const { data } = await client.post(`/captures/${id}/confirm/`, {
    purchase_date: purchaseDate,
    items,
  })
  return data
}
