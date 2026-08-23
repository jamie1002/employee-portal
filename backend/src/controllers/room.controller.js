import * as roomRepository from '../repositories/room.repository.js';

export async function list(req, res, next) {
  try {
    const rooms = await roomRepository.findAll();
    res.status(200).json({ rooms });
  } catch (err) {
    next(err);
  }
}
