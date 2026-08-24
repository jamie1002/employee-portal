import { getBusinessDate } from '../utils/datetime.js';
import { env } from '../config/env.js';
import * as userRepository from '../repositories/user.repository.js';
import * as leaveQuotaService from '../services/leaveQuota.service.js';

export async function getMine(req, res, next) {
  try {
    const user = await userRepository.findPublicById(req.user.id);
    const today = getBusinessDate(new Date(), env.APP_TIMEZONE);
    const quota = await leaveQuotaService.getMyLeaveQuota(user, today);
    res.status(200).json({ quota });
  } catch (err) {
    next(err);
  }
}
