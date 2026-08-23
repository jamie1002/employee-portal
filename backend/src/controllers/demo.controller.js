import * as demoService from '../services/demo.service.js';

export async function reset(req, res, next) {
  try {
    const counts = await demoService.resetDemoData();
    res.status(200).json({ counts });
  } catch (err) {
    next(err);
  }
}
