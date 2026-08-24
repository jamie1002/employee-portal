// 業務資料表清單，供 demo.service.js 的重置與筆數摘要共用，確保新增資料表時只需維護一處
// （見 design 決策 2）。順序需符合外鍵相依順序，與 db/seed/001_seed.sql 的 TRUNCATE 清單一致。
export const BUSINESS_TABLES = [
  'room_bookings',
  'overtime_requests',
  'leave_requests',
  'punch_requests',
  'attendances',
  'rooms',
  'users',
  'departments',
  'system_settings',
  'holidays',
];
