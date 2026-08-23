# attendance-override

## Purpose

定義補打卡申請核准後如何以 UPSERT 覆蓋當日出勤紀錄，包含既有欄位的保留規則（COALESCE）、狀態與工時的重新判定，以及核准流程的交易邊界，確保與正常打卡共用同一套判定邏輯且不因唯一約束產生錯誤。

## Requirements

### Requirement: 補打卡核准後覆蓋出勤紀錄

補打卡申請經核准後，系統 SHALL 以 UPSERT 直接更新或建立該日的出勤紀錄，任何情況下皆不得因唯一約束產生 500 錯誤。

#### Scenario: 目標日期已有出勤紀錄

- **WHEN** 對「該使用者該日期已存在出勤紀錄」的補打卡申請執行核准
- **THEN** 回應 **200**（**不得為 500**），既有出勤紀錄被更新為申請中指定的時間

#### Scenario: 目標日期無出勤紀錄

- **WHEN** 對「該使用者該日期尚無出勤紀錄」的補打卡申請執行核准
- **THEN** 回應 **200**，新增一筆出勤紀錄

#### Scenario: 出勤紀錄仍維持每日單筆

- **WHEN** 核准補打卡後查詢該使用者該日期的出勤紀錄
- **THEN** 結果恰為一筆，`UNIQUE(user_id, punch_date)` 未被違反

#### Scenario: 駁回不影響出勤紀錄

- **WHEN** 對補打卡申請執行駁回
- **THEN** 出勤紀錄完全未被變更

### Requirement: 部分欄位補單不得清除既有資料

補打卡的 UPSERT SHALL 使用 `COALESCE` 保留既有值，使僅補單一時間的申請不會清除該日另一個已存在的打卡時間。

#### Scenario: 僅補上班卡保留既有下班時間

- **WHEN** 該日出勤紀錄已有 `punch_out_time`，核准一筆 `type = 'in'` 的補打卡申請
- **THEN** `punch_in_time` 更新為申請指定的時間，而**既有的 `punch_out_time` 仍然保留**，未被設為 `NULL`

#### Scenario: 僅補下班卡保留既有上班時間

- **WHEN** 該日出勤紀錄已有 `punch_in_time`，核准一筆 `type = 'out'` 的補打卡申請
- **THEN** `punch_out_time` 更新為申請指定的時間，而既有的 `punch_in_time` 仍然保留

#### Scenario: 同時補上下班卡覆蓋兩者

- **WHEN** 核准一筆 `type = 'both'` 的補打卡申請
- **THEN** `punch_in_time` 與 `punch_out_time` 皆更新為申請指定的時間

### Requirement: 覆蓋後重新判定狀態與工時

補打卡核准後，系統 SHALL 以與正常打卡相同的規則重新判定出勤狀態並重算工時。

#### Scenario: 補入寬限期內的時間改判正常

- **WHEN** 原紀錄狀態為 `late`，補打卡將 `punch_in_time` 改為寬限期內的時間並核准
- **THEN** 出勤紀錄的 `status` 更新為 `normal`

#### Scenario: 補入超過寬限期的時間改判遲到

- **WHEN** 原紀錄狀態為 `normal`，補打卡將 `punch_in_time` 改為超過寬限期的時間並核准
- **THEN** `status` 更新為 `late`

#### Scenario: 狀態判定規則與正常打卡一致

- **WHEN** 補打卡指定的時間與某次正常打卡的時間相同
- **THEN** 兩者判定出的 `status` 完全相同（共用同一套判定函式）

#### Scenario: 工時隨覆蓋重算

- **WHEN** 核准後該日同時具備上下班時間
- **THEN** `work_hours` 依新的時間重新計算

#### Scenario: 僅有單邊時間時工時為空

- **WHEN** 核准後該日僅有 `punch_in_time` 而無 `punch_out_time`
- **THEN** `work_hours` 為 `NULL`

### Requirement: 核准流程的交易邊界

補打卡核准 SHALL 於單一資料庫交易內完成申請單狀態更新與出勤紀錄覆蓋，任一步驟失敗則全部回滾。

#### Scenario: 出勤覆蓋失敗時申請單不變

- **WHEN** 核准過程中出勤紀錄的寫入失敗
- **THEN** 申請單的 `status` 仍為 `pending`，不會出現「申請已核准但出勤未更新」的中間狀態

#### Scenario: 成功時兩者皆生效

- **WHEN** 核准成功
- **THEN** 申請單狀態為 `approved` 且出勤紀錄已更新，兩者一致

#### Scenario: 時間欄位以台北時區解讀

- **WHEN** 補打卡申請的 `target_date` 為某日期
- **THEN** 覆蓋的出勤紀錄其 `punch_date` 等於該 `target_date`，不因伺服器時區而位移
