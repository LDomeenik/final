/*
 * 점수 API입니다.
 * 화면에서는 axios 대신 이 함수들을 불러서 사용합니다.
 */

import client from './client'

// GET /rankings/region/ -> { week, week_start, week_end, is_settling, region, participant_cnt, results, my_rank, my_status }
// params: { week: 'this' | 'last', region_code } (둘 다 선택, 지역을 안 보내면 내 활동 지역)
// is_settling: 월요일 0시~5시 점수 집계 중인지 (이때 "이번 주"는 아직 지난주)
// results: [{ rank, user: { id, nickname, profile_image_url }, score, is_me }] (상위 50명)
// my_rank: { rank, score, next_rank, points_to_next }, 순위에 없으면 null이고 이유는 my_status
export async function fetchRegionRanking(params) {
  const { data } = await client.get('/rankings/region/', { params })
  return data
}

// GET /badges/ -> 내 뱃지 전체 (못 받은 뱃지도 포함)
// [{ code, name, description, icon, badge_type, bonus_points, is_earned, earned_count, last_earned_at, progress: { current, target } }]
// is_earned: 한 번만 받는 뱃지는 받은 적이 있는지, 주마다 받는 뱃지는 이번 주에 받았는지
export async function fetchBadges() {
  const { data } = await client.get('/badges/')
  return data.results
}
