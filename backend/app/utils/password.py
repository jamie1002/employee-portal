"""密碼雜湊（≒ Node 版 utils/password.js，bcryptjs → bcrypt）。"""
import bcrypt

SALT_ROUNDS = 10


async def hash_password(plain_password: str) -> str:
    salt = bcrypt.gensalt(rounds=SALT_ROUNDS)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


async def compare_password(plain_password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
