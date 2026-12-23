/*
 * 이미지 업로드 API입니다. (API 명세 0.6)
 * 사진을 먼저 올리고, 글 작성·수정에는 받은 image_path만 보냅니다.
 */

import client from './client'

// POST /uploads/images/ (multipart) -> { image_path, url }
// purpose: post(10MB) | profile(5MB) | recipe_step(10MB) | chat(10MB)
export async function uploadImage(file, purpose) {
  const form = new FormData()
  form.append('image', file)
  form.append('purpose', purpose)
  const { data } = await client.post('/uploads/images/', form)
  return data
}
