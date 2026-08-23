# room-directory

## Purpose

定義可預約場地清單的查詢規則，供場地預約時間軸與預約表單選用場地。

## Requirements

### Requirement: 場地清單查詢

系統 SHALL 提供 `GET /api/rooms`，回傳可預約的場地清單。

#### Scenario: 取得場地清單

- **WHEN** 已登入使用者呼叫 `GET /api/rooms`
- **THEN** 回應 **200**，回傳四個場地：大會議室（容納 20 人）、小會議室 1（6 人）、小會議室 2（6 人）、交誼廳

#### Scenario: 場地資訊完整

- **WHEN** 取得場地清單
- **THEN** 每個場地包含 `id`、`name`、`capacity`、`location_info`

#### Scenario: 未登入查詢

- **WHEN** 未帶 token 呼叫 `GET /api/rooms`
- **THEN** 回應 **401**

#### Scenario: 場地排序穩定

- **WHEN** 多次呼叫場地清單
- **THEN** 回傳順序一致（依 `id` 排序），使前端時間軸的欄位順序不會跳動
