from __future__ import annotations

import json
import platform
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

DAYS = [
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
]

DAY_LABELS = {
    "monday": "月",
    "tuesday": "火",
    "wednesday": "水",
    "thursday": "木",
    "friday": "金",
    "saturday": "土",
    "sunday": "日",
}

CONFIG_PATH = Path(__file__).parent / "schedule.json"


def send_notification(class_name: str, start_time: str, message: str) -> None:
    title = f"出席QR確認｜{class_name}（{start_time}開始）"
    now_str = datetime.now().strftime("%H:%M:%S")
    print(f"[{now_str}] 通知送信: {title} - {message}")

    if platform.system() == "Darwin":  # macOS
        safe_title = title.replace("\\", "\\\\").replace('"', '\\"')
        safe_msg = message.replace("\\", "\\\\").replace('"', '\\"')
        script = (
            f'display notification "{safe_msg}" '
            f'with title "{safe_title}" sound name "default"'
        )
        subprocess.run(["osascript", "-e", script], check=False)


def calc_notify_slot(
    day: str, start_time: str, minutes_before: int
) -> tuple[int, str]:
    base_dt = datetime.strptime(start_time, "%H:%M")
    notify_dt = base_dt - timedelta(minutes=minutes_before)

    day_index = DAYS.index(day.lower())
    if notify_dt.date() < base_dt.date():
        day_index = (day_index - 1) % 7

    return day_index, notify_dt.strftime("%H:%M")


def load_schedule() -> tuple[dict, list[dict]]:
    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        config = json.load(f)

    minutes_before = config.get("minutes_before", 5)
    classes_by_day = config.get("schedule", {})
    jobs: list[dict] = []

    print("=== 登録された通知スケジュール ===")
    for day, classes in classes_by_day.items():
        if day.lower() not in DAYS:
            print(f"警告: 不正な曜日名 '{day}' をスキップしました。")
            continue

        for item in classes:
            start_time = item["time"]
            class_name = item.get("name", "授業")
            notify_day_idx, notify_time = calc_notify_slot(
                day, start_time, minutes_before
            )
            jobs.append(
                {
                    "id": len(jobs),
                    "day_idx": notify_day_idx,
                    "notify_time": notify_time,
                    "start_time": start_time,
                    "class_name": class_name,
                }
            )
            print(
                f"  ・{DAY_LABELS[DAYS[notify_day_idx]]}曜 {notify_time} -> "
                f"{class_name}（{start_time}開始の{minutes_before}分前）"
            )

    if not jobs:
        print("  （通知予定がありません。schedule.json を確認してください）")
    print("==================================")
    return config, jobs


def main() -> None:
    config, jobs = load_schedule()
    message = config.get("message", "QRコードを読んでください")

    if "--test" in sys.argv:
        send_notification(
            class_name="テスト授業",
            start_time="09:00",
            message=message,
        )
        return

    print("通知システムを起動しました。終了するには Ctrl + C を押してください。")
    sent_keys: set[tuple[str, int]] = set()

    try:
        while True:
            now = datetime.now()
            today_str = now.strftime("%Y-%m-%d")
            now_time = now.strftime("%H:%M")
            now_day_idx = now.weekday()

            # 日付が変わったら送信済み記録をリセット
            sent_keys = {k for k in sent_keys if k[0] == today_str}

            for job in jobs:
                key = (today_str, job["id"])
                if (
                    job["day_idx"] == now_day_idx
                    and job["notify_time"] == now_time
                    and key not in sent_keys
                ):
                    send_notification(
                        class_name=job["class_name"],
                        start_time=job["start_time"],
                        message=message,
                    )
                    sent_keys.add(key)

            time.sleep(10)
    except KeyboardInterrupt:
        print("\n通知システムを終了しました。")


if __name__ == "__main__":
    main()