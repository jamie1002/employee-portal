import { AppError } from '../utils/AppError.js';
import * as settingsRepository from '../repositories/settings.repository.js';

export async function getSettings() {
  const settings = await settingsRepository.getSettings();
  if (!settings) {
    throw new AppError(500, '系統設定不存在', 'SETTINGS_NOT_FOUND');
  }
  return settings;
}

export async function updateSettings(input) {
  const updated = await settingsRepository.updateSettings(input);
  if (!updated) {
    throw new AppError(500, '系統設定更新失敗，請稍後再試', 'SETTINGS_UPDATE_FAILED');
  }
  return updated;
}
