"""≒ Node 版 db/scripts/reset.js。TRUNCATE ... RESTART IDENTITY CASCADE 內含於種子 SQL 開頭，
重置只需依序重跑 migrate（冪等）與 seed 即可，不另寫第二份清空邏輯。
"""
import subprocess
import sys


def main() -> None:
    args = ["--test"] if "--test" in sys.argv else []

    print("開始重置資料庫...")
    subprocess.run([sys.executable, "-m", "app.db_scripts.migrate", *args], check=True)
    subprocess.run([sys.executable, "-m", "app.db_scripts.seed", *args], check=True)
    print("資料庫重置完成。")


if __name__ == "__main__":
    main()
