/*
 * 지역(시·군·구) 목록 API입니다.
 * 회원가입과 프로필 수정의 지역 선택에서 사용합니다.
 */

import client from './client'

// GET /regions/ -> [{ sido_name, sigungu: [{ region_code, sigungu_name }] }]
export async function getRegions() {
  const { data } = await client.get('/regions/')
  return data.results
}
