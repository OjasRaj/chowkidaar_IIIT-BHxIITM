import sys
import os
import datetime
import uuid

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.db import connect_to_database, save_log
from utils.event_window import classify_submission


def run_test():
    print("--- Submission Classification & Persistence Test ---")

    test_user_id = 888888888888888888
    test_message_ids = [
        int(uuid.uuid4().int % 10**17) + 10**17
        for _ in range(4)
    ]

    tests = [
        (
            "Day 1 on time",
            1,
            datetime.datetime(2026, 12, 7, 5, 0,
                              tzinfo=datetime.timezone.utc),
            (1, True),
        ),
        (
            "Day 1 submitted during Day 2",
            1,
            datetime.datetime(2026, 12, 8, 5, 0,
                              tzinfo=datetime.timezone.utc),
            (2, False),
        ),
        (
            "Day 2 on time",
            2,
            datetime.datetime(2026, 12, 8, 5, 0,
                              tzinfo=datetime.timezone.utc),
            (2, True),
        ),
        (
            "Outside event",
            1,
            datetime.datetime(2027, 1, 6, 5, 0,
                              tzinfo=datetime.timezone.utc),
            (None, False),
        ),
    ]

    try:
        for i, (name, selected_day, timestamp, expected) in enumerate(tests):
            print(f"\nTesting: {name}")

            event_day, is_on_time = classify_submission(
                selected_day, timestamp
            )

            print(
                f"Classification: event_day={event_day}, "
                f"is_on_time={is_on_time}"
            )

            assert (event_day, is_on_time) == expected, (
                f"Classification mismatch for {name}"
            )

            save_log(
                message=f"Test submission: {name}",
                discord_user_id=test_user_id,
                discord_message_id=test_message_ids[i],
                sent_at=timestamp,
                in_text_valid=1,
                event_day=event_day,
                is_on_time=is_on_time,
            )

            verify_conn = connect_to_database()
            if not verify_conn:
                raise RuntimeError("Cannot reconnect to verify saved log")

            try:
                with verify_conn.cursor() as cur:
                    cur.execute("""
                        SELECT event_day, is_on_time
                        FROM participation_logs
                        WHERE discord_message_id = %s
                    """, (test_message_ids[i],))

                    saved = cur.fetchone()

                assert saved is not None, "Log was not saved"
                assert saved == expected, (
                    f"Database mismatch: expected {expected}, got {saved}"
                )

                print(f"Database saved: {saved}")
            finally:
                verify_conn.close()

        print("\nAll classification and persistence tests passed!")

    finally:
        cleanup_conn = connect_to_database()
        if cleanup_conn:
            try:
                with cleanup_conn.cursor() as cur:
                    cur.execute("""
                        DELETE FROM participation_logs
                        WHERE discord_message_id = ANY(%s)
                    """, (test_message_ids,))
                cleanup_conn.commit()
                print("Test records cleaned up.")
            finally:
                cleanup_conn.close()


if __name__ == "__main__":
    run_test()
