import { updateSettingsSchema } from '../validators/settings.schema.js';
import { AppError } from '../utils/AppError.js';
import * as settingsService from '../services/settings.service.js';

function firstIssueMessage(zodError) {
  return zodError.issues[0]?.message ?? '請求格式不正確';
}

export async function getSettings(req, res, next) {
  try {
    const settings = await settingsService.getSettings();
    res.status(200).json({ settings });
  } catch (err) {
    next(err);
  }
}

export async function updateSettings(req, res, next) {
  try {
    const parsed = updateSettingsSchema.safeParse(req.body);
    if (!parsed.success) {
      throw new AppError(400, firstIssueMessage(parsed.error), 'VALIDATION_ERROR');
    }

    const settings = await settingsService.updateSettings(parsed.data);
    res.status(200).json({ settings });
  } catch (err) {
    next(err);
  }
}
