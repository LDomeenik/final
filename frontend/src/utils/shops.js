/*
 * 쇼핑몰 검색 링크입니다. (REC-08)
 * 특정 상품이 아니라 "이름으로 검색한 결과" 화면을 엽니다. 쇼핑몰을 더하거나 주소가 바뀌면 여기만 고칩니다.
 */

const SHOPS = [
  { name: '쿠팡', searchUrl: 'https://www.coupang.com/np/search?q=' },
  { name: '컬리', searchUrl: 'https://www.kurly.com/search?sword=' },
  { name: '네이버쇼핑', searchUrl: 'https://search.shopping.naver.com/search/all?query=' },
]

// 'B&B 치즈' -> [{ name: '쿠팡', url: 'https://...?q=B%26B%20%EC%B9%98%EC%A6%88' }, ...]
export function getShopSearchLinks(keyword) {
  return SHOPS.map((shop) => ({
    name: shop.name,
    url: shop.searchUrl + encodeURIComponent(keyword),
  }))
}
