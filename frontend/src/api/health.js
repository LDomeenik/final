/*
 * 서버 상태 확인 API입니다.
 * 백엔드가 켜져 있는지 확인할 때 사용합니다.
 */

// 서버 상태 확인 API
import client from './client'

// GET /health/ → { status: 'ok' }
export async function getHealth() {
  const { data } = await client.get('/health/')
  return data
}
