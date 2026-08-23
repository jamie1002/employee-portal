import { AppError } from '../utils/AppError.js';
import { createPunchRequestSchema, requestQuerySchema } from '../validators/request.schema.js';
import * as punchRequestService from '../services/punchRequest.service.js';
import * as requestReviewService from '../services/requestReview.service.js';

const TABLE = 'punch_requests';

function firstIssueMessage(zodError) {
  return zodError.issues[0]?.message ?? '請求格式不正確';
}

export async function create(req, res, next) {
  try {
    const parsed = createPunchRequestSchema.safeParse(req.body);
    if (!parsed.success) {
      throw new AppError(400, firstIssueMessage(parsed.error), 'VALIDATION_ERROR');
    }

    const request = await punchRequestService.create(req.user.id, parsed.data);
    res.status(201).json({ request });
  } catch (err) {
    next(err);
  }
}

// 查詢對象一律取自 token，故意不解析 req.query 中的任何 user_id。
export async function getMyRequests(req, res, next) {
  try {
    const parsed = requestQuerySchema.safeParse(req.query);
    if (!parsed.success) {
      throw new AppError(400, firstIssueMessage(parsed.error), 'VALIDATION_ERROR');
    }

    const requests = await punchRequestService.getMyRequests(req.user.id, parsed.data);
    res.status(200).json({ requests });
  } catch (err) {
    next(err);
  }
}

export async function getPending(req, res, next) {
  try {
    const requests = await punchRequestService.getPending(req.user);
    res.status(200).json({ requests });
  } catch (err) {
    next(err);
  }
}

export async function review(req, res, next) {
  try {
    const id = Number(req.params.id);
    if (!Number.isInteger(id)) {
      throw new AppError(404, '找不到該申請單', 'NOT_FOUND');
    }

    const request = await requestReviewService.reviewRequest({
      table: TABLE,
      id,
      action: req.body?.action,
      reviewNote: req.body?.review_note,
      reviewer: req.user,
      onApprove: punchRequestService.onApprove,
    });
    res.status(200).json({ request });
  } catch (err) {
    next(err);
  }
}
