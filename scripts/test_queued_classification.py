
import sys
import os
from datetime import datetime, timezone

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.submission_queue import (
    enqueue_submission,
    get_pending_jobs,
    mark_processed,
)
from db.db import connect_to_database, save_log
from utils.event_window import classify_submission


def run_test():
    print("--- Queued Submission Classification Test ---")

    test_user_id = "QUEUE_CLASSIFICATION_TEST"
    test_discord_id = 777777777777777777

    original_time = datetime(2026, 12, 7, 5, 30, tzinfo=timezone.utc)
    simulated_processing_time = datetime(
        2026, 12, 8, 5, 30, tzinfo=timezone.utc
    )

    job_id = None

    try:
        # Phase 1: Enqueue the original submission
        print("\n[Phase 1] Enqueueing Day 1 submission...")

        inserted = enqueue_submission(
            user_id=test_user_id,
            discord_user_id=test_discord_id,
            day=1,
            description="Queue classification integration test",
            submitted_at=original_time,
            failed_platform="leetcode",
        )

        assert inserted, "Queue insertion failed"

        # Make the test job immediately eligible for processing
        conn = connect_to_database()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE submission_queue
                    SET next_retry_at = NOW()
                    WHERE user_id = %s AND day = %s
                """, (test_user_id, 1))
            conn.commit()
        finally:
            conn.close()

        # Phase 2: Retrieve the queued job
        print("\n[Phase 2] Retrieving pending job...")

        jobs = get_pending_jobs()
        job = next(
            (
                item for item in jobs
                if item["user_id"] == test_user_id
            ),
            None,
        )

        assert job is not None, "Queued job was not retrieved"

        job_id = job["id"]

        assert job["submitted_at"] == original_time, (
            f"Original timestamp changed: {job['submitted_at']}"
        )

        print("Original timestamp preserved:", job["submitted_at"])

        # Phase 3: Simulate processing on Day 2
        print("\n[Phase 3] Processing job on simulated Day 2...")

        print("Simulated processing time:", simulated_processing_time)

        event_day, is_on_time = classify_submission(
            job["day"],
            job["submitted_at"],
        )

        print("Classification:", event_day, is_on_time)

        assert (event_day, is_on_time) == (1, True), (
            "Queued submission was incorrectly classified"
        )

        # Prove that using processing time would be wrong
        wrong_result = classify_submission(
            job["day"],
            simulated_processing_time,
        )

        print("If processing time were used:", wrong_result)

        assert wrong_result == (2, False)

        # Phase 4: Persist participation log
        print("\n[Phase 4] Saving participation log...")

        save_log(
            job["description"],
            job["discord_user_id"],
            0,
            job["submitted_at"],
            1,
            event_day=event_day,
            is_on_time=is_on_time,
        )

        verify_conn = connect_to_database()
        assert verify_conn is not None

        try:
            with verify_conn.cursor() as cur:
                cur.execute("""
                    SELECT event_day, is_on_time, sent_at
                    FROM participation_logs
                    WHERE discord_user_id = %s
                      AND message = %s
                """, (
                    test_discord_id,
                    job["description"],
                ))

                saved = cur.fetchone()

            assert saved is not None, "Participation log not saved"
            assert saved[0] == 1 and saved[1] is True
            assert saved[2].replace(tzinfo=timezone.utc) == original_time

            print("Saved database record:", saved)
        finally:
            verify_conn.close()

        # Phase 5: Mark queue job processed
        mark_processed(job_id)

        print("\nAll queued classification checks passed!")

    finally:
        # Clean up only this test's records
        cleanup_conn = connect_to_database()

        if cleanup_conn:
            try:
                with cleanup_conn.cursor() as cur:
                    cur.execute("""
                        DELETE FROM participation_logs
                        WHERE discord_user_id = %s
                          AND message = %s
                    """, (
                        test_discord_id,
                        "Queue classification integration test",
                    ))

                    cur.execute("""
                        DELETE FROM submission_queue
                        WHERE user_id = %s
                    """, (test_user_id,))

                cleanup_conn.commit()
                print("Test records cleaned up.")
            finally:
                cleanup_conn.close()


if __name__ == "__main__":
    run_test()
