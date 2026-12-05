
import os
import sys
import uuid
from datetime import timedelta

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.db import connect_to_database, save_cp_log
from db.badges import (
    count_distinct_submission_days,
    count_on_time_event_days,
    max_streak,
    check_and_award_milestones,
)
from utils.event_window import get_event_window


def run_test():
    print("--- Late Submission Progress & Reward Test ---")

    test_day = 15
    test_suffix = uuid.uuid4().hex[:8]
    test_student_id = f"LATE_TEST_{test_suffix}"
    test_discord_id = int(test_suffix, 16)
    test_message_id = int(uuid.uuid4().int % 10**17) + 10**17

    question_ids = [
        "valid-parentheses",
        "implement-queue-using-stacks",
    ]

    start_utc, end_utc = get_event_window()
    late_submission_time = start_utc + timedelta(days=14, hours=12)

    conn = connect_to_database()
    if not conn:
        raise RuntimeError("Could not connect to test database")

    try:
        # Phase 1: Create an isolated test student
        print("\n[Phase 1] Preparing test student...")

        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO student_list_2024
                    (stu_id, name, discord_user_id,
                     q1, q2, q3, all_solved, total_solved)
                VALUES (%s, %s, %s, '{}', '{}', '{}', '{}', 0)
            """, (
                test_student_id,
                "Late Reward Test",
                test_discord_id,
            ))

        conn.commit()

        # Phase 2: Save questions solved on Day 15
        print("\n[Phase 2] Saving Day 15 question progress...")

        save_cp_log(
            test_student_id,
            "Late Reward Test",
            question_ids,
            test_day,
        )

        with conn.cursor() as cur:
            cur.execute("""
                SELECT q1, q2, q3, all_solved, total_solved
                FROM student_list_2024
                WHERE stu_id = %s
            """, (test_student_id,))
            progress = cur.fetchone()

        print("Question progress:", progress)

        assert progress[0] == ["15"]
        assert progress[1] == ["15"]
        assert progress[4] == 2

        # Phase 3: Insert a late participation record
        print("\n[Phase 3] Recording a late submission...")

        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO participation_logs
                    (message, discord_user_id, discord_message_id,
                     sent_at, in_text_valid, event_day, is_on_time)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (
                "Late reward integration test",
                test_discord_id,
                test_message_id,
                late_submission_time,
                1,
                15,
                False,
            ))

        conn.commit()

        # Phase 4: Verify streak and reward calculations
        print("\n[Phase 4] Checking on-time eligibility...")

        question_days = count_distinct_submission_days(
            test_discord_id, start_utc, end_utc
        )
        on_time_days = count_on_time_event_days(
            test_discord_id, start_utc, end_utc
        )
        streak = max_streak(test_discord_id)
        awarded = check_and_award_milestones(test_discord_id)

        print("Question days:", question_days)
        print("On-time days:", on_time_days)
        print("Maximum streak:", streak)
        print("Newly awarded badges:", awarded)

        assert question_days == 1
        assert on_time_days == 0
        assert streak == 0
        assert awarded == []

        print("\nAll late-submission reward checks passed!")

    finally:
        # Remove only this test's records
        with conn.cursor() as cur:
            cur.execute("""
                DELETE FROM participation_logs
                WHERE discord_message_id = %s
            """, (test_message_id,))

            cur.execute("""
                DELETE FROM student_list_2024
                WHERE stu_id = %s
            """, (test_student_id,))

        conn.commit()
        conn.close()
        print("Test records cleaned up.")


if __name__ == "__main__":
    run_test()
