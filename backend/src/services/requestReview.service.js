import { AppError } from '../utils/AppError.js';
import { withTransaction } from '../config/db.js';
import * as requestRepository from '../repositories/request.repository.js';

/**
 * 三種申請單共用的審核狀態機（design 決策 7）。狀態機與權限規則集中於此，
 * 個別申請類型僅透過 onApprove(client, request) 回呼注入核准後的副作用
 * （目前僅補打卡有），通用邏輯對申請類型保持無知，避免未來新增類型時得跟著改這裡。
 *
 * 整段流程包在單一交易內（design 決策 3），交易內所有查詢皆使用同一個 client，
 * 任一步驟失敗（含 onApprove 內部失敗）都會讓申請單狀態一併回滾，
 * 不會出現「已核准但副作用未生效」的中間狀態。
 */
export async function reviewRequest({ table, id, action, reviewNote, reviewer, onApprove }) {
  if (action !== 'approve' && action !== 'reject') {
    throw new AppError(400, '審核動作僅接受 approve 或 reject', 'VALIDATION_ERROR');
  }
  if (action === 'reject' && !reviewNote?.trim()) {
    throw new AppError(400, '駁回時必須填寫審核備註', 'VALIDATION_ERROR');
  }

  return withTransaction(async (client) => {
    const request = await requestRepository.findById(table, id, { client });
    if (!request) {
      throw new AppError(404, '找不到該申請單', 'NOT_FOUND');
    }
    if (request.status !== 'pending') {
      throw new AppError(409, '該申請單已被審核，無法重複審核', 'ALREADY_REVIEWED');
    }
    // 唯一管理者（admin）沒有代理人可以審核自己送出的申請，故豁免自審限制；
    // manager 之上還有 admin 可以處理，維持原本禁止自審。
    if (request.user_id === reviewer.id && reviewer.role !== 'admin') {
      throw new AppError(403, '不得審核自己送出的申請', 'FORBIDDEN');
    }
    if (reviewer.role === 'manager' && request.applicant_department_id !== reviewer.department_id) {
      throw new AppError(403, '僅能審核所屬部門成員的申請', 'FORBIDDEN');
    }

    const status = action === 'approve' ? 'approved' : 'rejected';
    const updated = await requestRepository.updateReview(
      table,
      id,
      { status, reviewerId: reviewer.id, reviewNote: reviewNote?.trim() || null },
      { client }
    );

    if (action === 'approve' && onApprove) {
      await onApprove(client, updated);
    }

    return updated;
  });
}
