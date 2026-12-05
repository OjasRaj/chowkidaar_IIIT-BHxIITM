"""
Badge logic.

Pure DB layer: no Discord imports. The Discord-side effects (assigning a role,
posting a celebration embed) live in main.py and consume the metadata
returned by `check_and_award_milestones`.

Public surface:

    list_user_badges(discord_user_id) -> list[dict]
    has_badge(discord_user_id, badge_key) -> bool
    award_badge(discord_user_id, badge_key) -> dict | None
        # returns the badge metadata if newly awarded, None if already had it

    count_distinct_submission_days(discord_user_id, start_utc, end_utc) -> int

    check_and_award_milestones(discord_user_id) -> list[dict]
        # convenience: looks at participation_logs against the current event
        # window from utils.event_window, awards any newly-crossed milestone
        # badges, and returns metadata for each newly awarded badge.

Each "badge metadata" dict has keys:
    key, name, description, category, discord_role_id
"""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

import psycopg2
from psycopg2.extras import RealDictCursor

from db.db import connect_to_database, total_db_operations
from utils.event_window import get_event_window


from db.badges_config import get_milestone_thresholds

# Milestone thresholds dynamically loaded from centralized badges configuration
MILESTONE_THRESHOLDS = get_milestone_thresholds()


def _fetch_badge_meta(cur, badge_key: str) -> Optional[dict]:
    cur.execute(
        """
        SELECT key, name, description, category, discord_role_id
        FROM badges
        WHERE key = %s
        """,
        (badge_key,),
    )
    row = cur.fetchone()
    return dict(row) if row else None


def list_user_badges(discord_user_id: int, conn=None) -> List[dict]:
    """Return all badges (with metadata + awarded_at) for one user."""
    should_close = False
    if not conn:
        conn = connect_to_database()
        should_close = True
    if not conn:
        return []
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT b.key, b.name, b.description, b.category,
                       b.discord_role_id, b.emoji, b.display_priority, ub.awarded_at
                FROM user_badges ub
                JOIN badges b ON b.key = ub.badge_key
                WHERE ub.discord_user_id = %s
                ORDER BY ub.awarded_at ASC
                """,
                (discord_user_id,),
            )
            return [dict(r) for r in cur.fetchall()]
    except psycopg2.Error as e:
        print(f"list_user_badges error: {e}")
        return []
    finally:
        if should_close:
            conn.close()


def has_badge(discord_user_id: int, badge_key: str, conn=None) -> bool:
    should_close = False
    if not conn:
        conn = connect_to_database()
        should_close = True
    if not conn:
        return False
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM user_badges WHERE discord_user_id = %s AND badge_key = %s",
                (discord_user_id, badge_key),
            )
            return cur.fetchone() is not None
    except psycopg2.Error as e:
        print(f"has_badge error: {e}")
        return False
    finally:
        if should_close:
            conn.close()


def award_badge(discord_user_id: int, badge_key: str, conn=None) -> Optional[dict]:
    """
    Award the badge to the user. Idempotent — if they already have it,
    returns None. Otherwise returns the badge metadata dict.
    """
    should_close = False
    if not conn:
        conn = connect_to_database()
        should_close = True
    if not conn:
        return None
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                INSERT INTO user_badges (discord_user_id, badge_key)
                VALUES (%s, %s)
                ON CONFLICT (discord_user_id, badge_key) DO NOTHING
                RETURNING discord_user_id
                """,
                (discord_user_id, badge_key),
            )
            inserted = cur.fetchone() is not None
            if should_close:
                conn.commit()
            total_db_operations.inc()
            if not inserted:
                return None
            return _fetch_badge_meta(cur, badge_key)
    except psycopg2.Error as e:
        print(f"award_badge error: {e}")
        if should_close:
            conn.rollback()
        return None
    finally:
        if should_close:
            conn.close()


def count_distinct_submission_days(
    discord_user_id: int,
    start_utc: datetime,
    end_utc: datetime,
    conn=None,
) -> int:
    """
    Count the number of distinct calendar days (UTC) on which this user has
    a valid, non-deleted submission inside [start_utc, end_utc).
    """
    should_close = False
    if not conn:
        conn = connect_to_database()
        should_close = True
    if not conn:
        return 0
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT count(DISTINCT unnested_days)
                FROM (
                    SELECT unnest(q1 || q2 || q3) AS unnested_days
                    FROM student_list_2024
                    WHERE discord_user_id = %s
                ) subquery;
                """,
                (discord_user_id,),
            )
            (count,) = cur.fetchone()
            return int(count or 0)
    except psycopg2.Error as e:
        print(f"count_distinct_submission_days error: {e}")
        return 0
    finally:
        if should_close:
            conn.close()


def count_on_time_event_days(
    discord_user_id: int,
    start_utc: datetime,
    end_utc: datetime,
    conn=None,
) -> int:
    """Count distinct event days with at least one on-time submission."""
    should_close = False
    if not conn:
        conn = connect_to_database()
        should_close = True
    if not conn:
        return 0

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(DISTINCT event_day)
                FROM participation_logs
                WHERE discord_user_id = %s
                  AND is_on_time = TRUE
                  AND event_day IS NOT NULL
                  AND deleted_at IS NULL
                  AND sent_at >= %s
                  AND sent_at < %s
                """,
                (discord_user_id, start_utc, end_utc),
            )
            (count,) = cur.fetchone()
            return int(count or 0)

    except psycopg2.Error as e:
        print(f"count_on_time_event_days error: {e}")
        return 0

    finally:
        if should_close:
            conn.close()


def get_top_badge_emoji(discord_user_id: int, conn=None) -> Optional[str]:
    """
    Return the emoji of the highest-priority badge this user has earned,
    or None if they have no badges (or none of their badges have an emoji set).
    """
    should_close = False
    if not conn:
        conn = connect_to_database()
        should_close = True
    if not conn:
        return None
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT b.emoji
                FROM user_badges ub
                JOIN badges b ON b.key = ub.badge_key
                WHERE ub.discord_user_id = %s
                  AND b.emoji IS NOT NULL
                ORDER BY b.display_priority DESC
                LIMIT 1
                """,
                (discord_user_id,),
            )
            row = cur.fetchone()
            return row[0] if row else None
    except psycopg2.Error as e:
        print(f"get_top_badge_emoji error: {e}")
        return None
    finally:
        if should_close:
            conn.close()
def format_name_with_badge(discord_user_id: int, name: str) -> str:
    return name


def get_all_badge_emojis(conn=None) -> List[str]:
    """Return every distinct emoji currently configured in the badges table.

    Used by the nickname helper to know what prefixes to strip.
    """
    should_close = False
    if not conn:
        conn = connect_to_database()
        should_close = True
    if not conn:
        return []
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT DISTINCT emoji FROM badges WHERE emoji IS NOT NULL;")
            return [r[0] for r in cur.fetchall()]
    except psycopg2.Error as e:
        print(f"get_all_badge_emojis error: {e}")
        return []
    finally:
        if should_close:
            conn.close()


def current_streak(discord_user_id: int, conn=None) -> int:
    """
    Count the current consecutive on-time event-day streak.

    If the current event day has no on-time submission yet, the
    previous day's streak remains active until the current day ends.
    Late submissions never contribute.
    """
    from utils.event_window import get_event_day_number

    current_day = get_event_day_number()

    if current_day is None:
        return 0

    should_close = False
    if not conn:
        conn = connect_to_database()
        should_close = True
    if not conn:
        return 0

    try:
        with conn.cursor() as cur:
            start_utc, end_utc = get_event_window()

            cur.execute(
                """
                SELECT DISTINCT event_day
                FROM participation_logs
                WHERE discord_user_id = %s
                AND is_on_time = TRUE
                AND event_day IS NOT NULL
                AND sent_at >= %s
                AND sent_at < %s
                AND deleted_at IS NULL
                ORDER BY event_day DESC
                """,
                (discord_user_id, start_utc, end_utc),
            )

            days = {row[0] for row in cur.fetchall()}

    except psycopg2.Error as e:
        print(f"current_streak error: {e}")
        return 0

    finally:
        if should_close:
            conn.close()

    # If today has no submission yet, allow yesterday's streak to continue.
    cursor = current_day if current_day in days else current_day - 1

    streak = 0

    while cursor >= 1 and cursor in days:
        streak += 1
        cursor -= 1

    return streak


def max_streak(discord_user_id: int, conn=None) -> int:
    """
    Return the longest consecutive run of on-time event days.

    Late submissions do not contribute to streaks.
    Once earned, milestone badges based on this maximum remain earned.
    """
    should_close = False
    if not conn:
        conn = connect_to_database()
        should_close = True
    if not conn:
        return 0

    try:
        with conn.cursor() as cur:
            start_utc, end_utc = get_event_window()

            cur.execute(
                """
                SELECT DISTINCT event_day
                FROM participation_logs
                WHERE discord_user_id = %s
                  AND deleted_at IS NULL
                  AND is_on_time = TRUE
                  AND event_day IS NOT NULL
                  AND sent_at >= %s
                  AND sent_at < %s
                ORDER BY event_day ASC
                """,
                (discord_user_id, start_utc, end_utc),
            )

            days = [row[0] for row in cur.fetchall()]

    except psycopg2.Error as e:
        print(f"max_streak error: {e}")
        return 0

    finally:
        if should_close:
            conn.close()

    if not days:
        return 0

    best = 1
    run = 1

    for i in range(1, len(days)):
        if days[i] == days[i - 1] + 1:
            run += 1
            best = max(best, run)
        else:
            run = 1

    return best


def check_and_award_milestones(discord_user_id: int, conn=None) -> List[dict]:
    """
    Award any milestone badges the user has just earned. Returns metadata for
    each newly awarded badge (so the caller can announce them in Discord).
    Already-held badges are silently skipped.

    Awarding is milestone-based:
    - Day 5: 5 consecutive submission days
    - Day 10: 10 consecutive submission days
    - Day 20: 20 consecutive submission days
    - Day 30: submissions on all 30 distinct event days

    Uses max_streak so streak-based badges remain earned even if the
    user later breaks their streak.
    """
    should_close = False
    if not conn:
        conn = connect_to_database()
        should_close = True
    if not conn:
        return []

    try:
        streak_days = max_streak(discord_user_id, conn=conn)
        
        start_utc, end_utc = get_event_window()
        on_time_days = count_on_time_event_days(
            discord_user_id, start_utc, end_utc, conn=conn
        )

        newly_awarded: List[dict] = []
        for threshold, badge_key in MILESTONE_THRESHOLDS:
            # Day 30 requires on-time submissions on all 30 event days.
            # Other milestones are based on the maximum on-time streak.
            days = on_time_days if badge_key == "day30_done" else streak_days
            if days < threshold:
                continue
            meta = award_badge(discord_user_id, badge_key, conn=conn)
            if meta is not None:
                newly_awarded.append(meta)
        if should_close:
            conn.commit()
        return newly_awarded
    except Exception as e:
        if should_close:
            conn.rollback()
        raise e
    finally:
        if should_close:
            conn.close()
