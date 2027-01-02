import sqlite3
import logging
from contextlib import contextmanager
from datetime import datetime
from typing import Optional, List, Dict, Any, Tuple
from config import DATABASE_PATH

logger = logging.getLogger(__name__)


class Database:
    def __init__(self, db_path: str = DATABASE_PATH):
        self.db_path = db_path
        self._init_db()

    @contextmanager
    def get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def _init_db(self):
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Users table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    first_name TEXT,
                    last_name TEXT,
                    language_code TEXT DEFAULT 'ru',
                    is_admin BOOLEAN DEFAULT 0,
                    is_banned BOOLEAN DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Giveaways table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS giveaways (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    creator_id INTEGER NOT NULL,
                    channel_id INTEGER,
                    channel_username TEXT,
                    message_id INTEGER,
                    prize TEXT NOT NULL,
                    description TEXT,
                    winners_count INTEGER DEFAULT 1,
                    duration_minutes INTEGER NOT NULL,
                    start_time TIMESTAMP NOT NULL,
                    end_time TIMESTAMP NOT NULL,
                    status TEXT DEFAULT 'active',
                    winner_selection_method TEXT DEFAULT 'random',
                    required_subscription BOOLEAN DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    finished_at TIMESTAMP,
                    FOREIGN KEY (creator_id) REFERENCES users(user_id)
                )
            """)

            # Participants table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS participants (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    giveaway_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    is_winner BOOLEAN DEFAULT 0,
                    FOREIGN KEY (giveaway_id) REFERENCES giveaways(id) ON DELETE CASCADE,
                    FOREIGN KEY (user_id) REFERENCES users(user_id),
                    UNIQUE(giveaway_id, user_id)
                )
            """)

            # Winners table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS winners (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    giveaway_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    place INTEGER DEFAULT 1,
                    announced_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (giveaway_id) REFERENCES giveaways(id) ON DELETE CASCADE,
                    FOREIGN KEY (user_id) REFERENCES users(user_id)
                )
            """)

            # Channels table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS channels (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    channel_id INTEGER UNIQUE NOT NULL,
                    channel_username TEXT,
                    channel_title TEXT,
                    added_by INTEGER NOT NULL,
                    is_active BOOLEAN DEFAULT 1,
                    bot_is_admin BOOLEAN DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (added_by) REFERENCES users(user_id)
                )
            """)

            # Admin logs table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS admin_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    admin_id INTEGER NOT NULL,
                    action TEXT NOT NULL,
                    target_user_id INTEGER,
                    target_giveaway_id INTEGER,
                    details TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (admin_id) REFERENCES users(user_id)
                )
            """)

            # Settings table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            conn.commit()
            logger.info("Database initialized successfully")

    # User methods
    def add_user(self, user_id: int, username: str = None, first_name: str = None,
                 last_name: str = None, language_code: str = "ru") -> bool:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR IGNORE INTO users (user_id, username, first_name, last_name, language_code)
                VALUES (?, ?, ?, ?, ?)
            """, (user_id, username, first_name, last_name, language_code))
            conn.commit()
            return cursor.rowcount > 0

    def update_user(self, user_id: int, **kwargs) -> bool:
        if not kwargs:
            return False
        fields = ", ".join([f"{k} = ?" for k in kwargs.keys()])
        values = list(kwargs.values()) + [user_id]
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(f"UPDATE users SET {fields}, updated_at = CURRENT_TIMESTAMP WHERE user_id = ?", values)
            conn.commit()
            return cursor.rowcount > 0

    def get_user(self, user_id: int) -> Optional[Dict]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def is_admin(self, user_id: int) -> bool:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT is_admin FROM users WHERE user_id = ?", (user_id,))
            row = cursor.fetchone()
            return bool(row and row["is_admin"])

    def set_admin(self, user_id: int, is_admin: bool) -> bool:
        return self.update_user(user_id, is_admin=1 if is_admin else 0)

    def get_all_admins(self) -> List[Dict]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM users WHERE is_admin = 1")
            return [dict(row) for row in cursor.fetchall()]

    def get_all_users(self, page: int = 1, per_page: int = 20) -> Tuple[List[Dict], int]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM users WHERE is_banned = 0")
            total = cursor.fetchone()[0]
            offset = (page - 1) * per_page
            cursor.execute("""
                SELECT * FROM users WHERE is_banned = 0
                ORDER BY created_at DESC LIMIT ? OFFSET ?
            """, (per_page, offset))
            return [dict(row) for row in cursor.fetchall()], total

    def ban_user(self, user_id: int, banned: bool = True) -> bool:
        return self.update_user(user_id, is_banned=1 if banned else 0)

    # Giveaway methods
    def create_giveaway(self, creator_id: int, prize: str, description: str,
                        winners_count: int, duration_minutes: int,
                        channel_id: int = None, channel_username: str = None,
                        message_id: int = None, required_subscription: bool = False) -> int:
        start_time = datetime.now()
        from datetime import timedelta
        end_time = start_time + timedelta(minutes=duration_minutes)

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO giveaways (creator_id, channel_id, channel_username, message_id,
                                       prize, description, winners_count, duration_minutes,
                                       start_time, end_time, required_subscription)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (creator_id, channel_id, channel_username, message_id,
                  prize, description, winners_count, duration_minutes,
                  start_time, end_time, required_subscription))
            conn.commit()
            return cursor.lastrowid

    def get_giveaway(self, giveaway_id: int) -> Optional[Dict]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM giveaways WHERE id = ?", (giveaway_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_active_giveaways(self) -> List[Dict]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM giveaways
                WHERE status = 'active' AND end_time > datetime('now')
                ORDER BY end_time ASC
            """)
            return [dict(row) for row in cursor.fetchall()]

    def get_user_giveaways(self, user_id: int, status: str = None) -> List[Dict]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            query = "SELECT * FROM giveaways WHERE creator_id = ?"
            params = [user_id]
            if status:
                query += " AND status = ?"
                params.append(status)
            query += " ORDER BY created_at DESC"
            cursor.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]

    def update_giveaway(self, giveaway_id: int, **kwargs) -> bool:
        if not kwargs:
            return False
        fields = ", ".join([f"{k} = ?" for k in kwargs.keys()])
        values = list(kwargs.values()) + [giveaway_id]
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(f"UPDATE giveaways SET {fields} WHERE id = ?", values)
            conn.commit()
            return cursor.rowcount > 0

    def finish_giveaway(self, giveaway_id: int, winners: List[int]) -> bool:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE giveaways SET status = 'finished', finished_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (giveaway_id,))
            for place, user_id in enumerate(winners, 1):
                cursor.execute("""
                    INSERT INTO winners (giveaway_id, user_id, place)
                    VALUES (?, ?, ?)
                """, (giveaway_id, user_id, place))
                cursor.execute("""
                    UPDATE participants SET is_winner = 1
                    WHERE giveaway_id = ? AND user_id = ?
                """, (giveaway_id, user_id))
            conn.commit()
            return True

    def cancel_giveaway(self, giveaway_id: int) -> bool:
        return self.update_giveaway(giveaway_id, status='cancelled')

    # Participant methods
    def add_participant(self, giveaway_id: int, user_id: int) -> bool:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute("""
                    INSERT INTO participants (giveaway_id, user_id)
                    VALUES (?, ?)
                """, (giveaway_id, user_id))
                conn.commit()
                return True
            except sqlite3.IntegrityError:
                return False

    def remove_participant(self, giveaway_id: int, user_id: int) -> bool:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                DELETE FROM participants WHERE giveaway_id = ? AND user_id = ?
            """, (giveaway_id, user_id))
            conn.commit()
            return cursor.rowcount > 0

    def get_participants(self, giveaway_id: int) -> List[Dict]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT p.*, u.username, u.first_name, u.last_name
                FROM participants p
                JOIN users u ON p.user_id = u.user_id
                WHERE p.giveaway_id = ?
                ORDER BY p.joined_at ASC
            """, (giveaway_id,))
            return [dict(row) for row in cursor.fetchall()]

    def get_participant_count(self, giveaway_id: int) -> int:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM participants WHERE giveaway_id = ?", (giveaway_id,))
            return cursor.fetchone()[0]

    def is_participant(self, giveaway_id: int, user_id: int) -> bool:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT 1 FROM participants WHERE giveaway_id = ? AND user_id = ?
            """, (giveaway_id, user_id))
            return cursor.fetchone() is not None

    def get_random_winners(self, giveaway_id: int, count: int) -> List[int]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT user_id FROM participants
                WHERE giveaway_id = ?
                ORDER BY RANDOM()
                LIMIT ?
            """, (giveaway_id, count))
            return [row[0] for row in cursor.fetchall()]

    def get_winners(self, giveaway_id: int) -> List[Dict]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT w.*, u.username, u.first_name, u.last_name
                FROM winners w
                JOIN users u ON w.user_id = u.user_id
                WHERE w.giveaway_id = ?
                ORDER BY w.place ASC
            """, (giveaway_id,))
            return [dict(row) for row in cursor.fetchall()]

    # Channel methods
    def add_channel(self, channel_id: int, channel_username: str, channel_title: str,
                    added_by: int, bot_is_admin: bool = False) -> bool:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute("""
                    INSERT OR REPLACE INTO channels (channel_id, channel_username, channel_title, added_by, bot_is_admin)
                    VALUES (?, ?, ?, ?, ?)
                """, (channel_id, channel_username, channel_title, added_by, bot_is_admin))
                conn.commit()
                return True
            except Exception as e:
                logger.error(f"Error adding channel: {e}")
                return False

    def get_channels(self, active_only: bool = True, user_id: int = None) -> List[Dict]:
        """Get channels, optionally filtered by user who added them"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            query = "SELECT * FROM channels"
            params = []
            conditions = []
            if active_only:
                conditions.append("is_active = 1")
            if user_id is not None:
                conditions.append("added_by = ?")
                params.append(user_id)
            if conditions:
                query += " WHERE " + " AND ".join(conditions)
            query += " ORDER BY created_at DESC"
            cursor.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]

    def remove_channel(self, channel_id: int) -> bool:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE channels SET is_active = 0 WHERE channel_id = ?", (channel_id,))
            conn.commit()
            return cursor.rowcount > 0

    def update_channel_admin_status(self, channel_id: int, is_admin: bool) -> bool:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE channels SET bot_is_admin = ? WHERE channel_id = ?", (is_admin, channel_id))
            conn.commit()
            return cursor.rowcount > 0

    # Admin logs
    def log_admin_action(self, admin_id: int, action: str, target_user_id: int = None,
                         target_giveaway_id: int = None, details: str = None) -> bool:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO admin_logs (admin_id, action, target_user_id, target_giveaway_id, details)
                VALUES (?, ?, ?, ?, ?)
            """, (admin_id, action, target_user_id, target_giveaway_id, details))
            conn.commit()
            return True

    def get_admin_logs(self, page: int = 1, per_page: int = 20) -> Tuple[List[Dict], int]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM admin_logs")
            total = cursor.fetchone()[0]
            offset = (page - 1) * per_page
            cursor.execute("""
                SELECT al.*, u.username as admin_username, u.first_name as admin_first_name
                FROM admin_logs al
                JOIN users u ON al.admin_id = u.user_id
                ORDER BY al.created_at DESC LIMIT ? OFFSET ?
            """, (per_page, offset))
            return [dict(row) for row in cursor.fetchall()], total

    # Statistics
    def get_stats(self) -> Dict:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            stats = {}
            cursor.execute("SELECT COUNT(*) FROM users WHERE is_banned = 0")
            stats["total_users"] = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM giveaways")
            stats["total_giveaways"] = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM giveaways WHERE status = 'active'")
            stats["active_giveaways"] = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM giveaways WHERE status = 'finished'")
            stats["finished_giveaways"] = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM participants")
            stats["total_participants"] = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM channels WHERE is_active = 1")
            stats["active_channels"] = cursor.fetchone()[0]
            return stats


# Global database instance
db = Database()