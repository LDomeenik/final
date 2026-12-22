/*
 * 점수 API입니다.
 * 화면에서는 axios 대신 이 함수들을 불러서 사용합니다.
 */

import client from './client'

// GET /rankings/region/ -> { week, week_start, week_end, region, participant_cnt, results, my_rank, my_status }
// params: { week: 'this' | 'last', region_code } (둘 다 선택, 지역을 안 보내면 내 활동 지역)
// results: [{ rank, user: { id, nickname, profile_image_url }, score, is_me }] (상위 50명)
// my_rank: { rank, score, next_rank, points_to_next }, 순위에 없으면 null이고 이유는 my_status
export async function fetchRegionRanking(params) {
  const { data } = await client.get('/rankings/region/', { params })
  return data
}