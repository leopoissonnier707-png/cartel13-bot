import aiosqlite
import json
import logging
from datetime import datetime

class Database:
    def __init__(self, path: str):
        self.path = path
        self.conn: aiosqlite.Connection = None

    async def init(self):
        self.conn = await aiosqlite.connect(self.path)
        self.conn.row_factory = aiosqlite.Row
        await self._create_tables()
        logging.info("✅ Base de données initialisée")

    async def _create_tables(self):
        await self.conn.executescript("""
        CREATE TABLE IF NOT EXISTS config (
            guild_id    INTEGER NOT NULL,
            key         TEXT    NOT NULL,
            value       TEXT,
            PRIMARY KEY (guild_id, key)
        );

        CREATE TABLE IF NOT EXISTS tickets (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id        INTEGER NOT NULL,
            channel_id      INTEGER UNIQUE,
            user_id         INTEGER NOT NULL,
            category        TEXT    DEFAULT 'général',
            status          TEXT    DEFAULT 'open',
            created_at      TEXT    NOT NULL,
            closed_at       TEXT,
            last_activity   TEXT    NOT NULL,
            transcript      TEXT,
            assigned_to     INTEGER
        );

        CREATE TABLE IF NOT EXISTS members (
            user_id         INTEGER NOT NULL,
            guild_id        INTEGER NOT NULL,
            grade           TEXT    DEFAULT 'Prospect',
            in_game_name    TEXT,
            joined_cartel   TEXT,
            last_seen       TEXT,
            notes           TEXT,
            warned          INTEGER DEFAULT 0,
            PRIMARY KEY (user_id, guild_id)
        );

        CREATE TABLE IF NOT EXISTS activity_warns (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL,
            guild_id    INTEGER NOT NULL,
            warned_at   TEXT NOT NULL,
            resolved    INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS applications (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id    INTEGER NOT NULL,
            user_id     INTEGER NOT NULL,
            answers     TEXT,
            status      TEXT DEFAULT 'pending',
            votes_yes   INTEGER DEFAULT 0,
            votes_no    INTEGER DEFAULT 0,
            voters      TEXT DEFAULT '[]',
            created_at  TEXT NOT NULL,
            message_id  INTEGER
        );

        CREATE TABLE IF NOT EXISTS mod_logs (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id    INTEGER NOT NULL,
            mod_id      INTEGER NOT NULL,
            target_id   INTEGER,
            action      TEXT NOT NULL,
            reason      TEXT,
            timestamp   TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS custom_messages (
            guild_id    INTEGER NOT NULL,
            key         TEXT    NOT NULL,
            content     TEXT    NOT NULL,
            PRIMARY KEY (guild_id, key)
        );
        """)
        await self.conn.commit()

    # ─── Config ───────────────────────────────────────────────────────────
    async def get_config(self, guild_id: int, key: str, default=None):
        async with self.conn.execute(
            "SELECT value FROM config WHERE guild_id=? AND key=?", (guild_id, key)
        ) as cur:
            row = await cur.fetchone()
            if row is None:
                return default
            try:
                return json.loads(row["value"])
            except (json.JSONDecodeError, TypeError):
                return row["value"]

    async def set_config(self, guild_id: int, key: str, value):
        val = json.dumps(value) if not isinstance(value, str) else value
        await self.conn.execute(
            "INSERT OR REPLACE INTO config (guild_id, key, value) VALUES (?,?,?)",
            (guild_id, key, val)
        )
        await self.conn.commit()

    # ─── Tickets ──────────────────────────────────────────────────────────
    async def create_ticket(self, guild_id, channel_id, user_id, category="général"):
        now = datetime.utcnow().isoformat()
        async with self.conn.execute(
            """INSERT INTO tickets (guild_id, channel_id, user_id, category, created_at, last_activity)
               VALUES (?,?,?,?,?,?)""",
            (guild_id, channel_id, user_id, category, now, now)
        ) as cur:
            await self.conn.commit()
            return cur.lastrowid

    async def get_ticket_by_channel(self, channel_id: int):
        async with self.conn.execute(
            "SELECT * FROM tickets WHERE channel_id=?", (channel_id,)
        ) as cur:
            return await cur.fetchone()

    async def update_ticket_activity(self, channel_id: int):
        now = datetime.utcnow().isoformat()
        await self.conn.execute(
            "UPDATE tickets SET last_activity=? WHERE channel_id=?", (now, channel_id)
        )
        await self.conn.commit()

    async def close_ticket(self, channel_id: int, transcript: str = None):
        now = datetime.utcnow().isoformat()
        await self.conn.execute(
            "UPDATE tickets SET status='closed', closed_at=?, transcript=? WHERE channel_id=?",
            (now, transcript, channel_id)
        )
        await self.conn.commit()

    async def get_open_tickets(self, guild_id: int):
        async with self.conn.execute(
            "SELECT * FROM tickets WHERE guild_id=? AND status='open'", (guild_id,)
        ) as cur:
            return await cur.fetchall()

    # ─── Members ──────────────────────────────────────────────────────────
    async def upsert_member(self, user_id: int, guild_id: int, **kwargs):
        existing = await self.get_member(user_id, guild_id)
        if existing:
            if kwargs:
                sets = ", ".join(f"{k}=?" for k in kwargs)
                vals = list(kwargs.values()) + [user_id, guild_id]
                await self.conn.execute(
                    f"UPDATE members SET {sets} WHERE user_id=? AND guild_id=?", vals
                )
        else:
            kwargs.setdefault("joined_cartel", datetime.utcnow().isoformat())
            kwargs.setdefault("last_seen", datetime.utcnow().isoformat())
            cols = "user_id, guild_id, " + ", ".join(kwargs.keys())
            placeholders = "?, ?, " + ", ".join(["?"] * len(kwargs))
            await self.conn.execute(
                f"INSERT INTO members ({cols}) VALUES ({placeholders})",
                [user_id, guild_id] + list(kwargs.values())
            )
        await self.conn.commit()

    async def get_member(self, user_id: int, guild_id: int):
        async with self.conn.execute(
            "SELECT * FROM members WHERE user_id=? AND guild_id=?", (user_id, guild_id)
        ) as cur:
            return await cur.fetchone()

    async def get_all_members(self, guild_id: int):
        async with self.conn.execute(
            "SELECT * FROM members WHERE guild_id=?", (guild_id,)
        ) as cur:
            return await cur.fetchall()

    async def get_inactive_members(self, guild_id: int, threshold_hours: int):
        cutoff = datetime.utcnow().timestamp() - (threshold_hours * 3600)
        async with self.conn.execute(
            """SELECT * FROM members WHERE guild_id=? AND (
                last_seen IS NULL OR
                CAST(strftime('%s', last_seen) AS INTEGER) < ?
            )""", (guild_id, int(cutoff))
        ) as cur:
            return await cur.fetchall()

    # ─── Applications ─────────────────────────────────────────────────────
    async def create_application(self, guild_id, user_id, answers: dict):
        now = datetime.utcnow().isoformat()
        async with self.conn.execute(
            """INSERT INTO applications (guild_id, user_id, answers, created_at)
               VALUES (?,?,?,?)""",
            (guild_id, user_id, json.dumps(answers), now)
        ) as cur:
            await self.conn.commit()
            return cur.lastrowid

    async def get_application(self, app_id: int):
        async with self.conn.execute(
            "SELECT * FROM applications WHERE id=?", (app_id,)
        ) as cur:
            return await cur.fetchone()

    async def vote_application(self, app_id: int, voter_id: int, vote: str):
        app = await self.get_application(app_id)
        if not app:
            return False
        voters = json.loads(app["voters"])
        if voter_id in voters:
            return False
        voters.append(voter_id)
        col = "votes_yes" if vote == "yes" else "votes_no"
        await self.conn.execute(
            f"UPDATE applications SET {col}={col}+1, voters=? WHERE id=?",
            (json.dumps(voters), app_id)
        )
        await self.conn.commit()
        return True

    # ─── Mod logs ─────────────────────────────────────────────────────────
    async def add_mod_log(self, guild_id, mod_id, target_id, action, reason=None):
        now = datetime.utcnow().isoformat()
        await self.conn.execute(
            "INSERT INTO mod_logs (guild_id, mod_id, target_id, action, reason, timestamp) VALUES (?,?,?,?,?,?)",
            (guild_id, mod_id, target_id, action, reason, now)
        )
        await self.conn.commit()

    async def get_mod_logs(self, guild_id: int, limit: int = 20):
        async with self.conn.execute(
            "SELECT * FROM mod_logs WHERE guild_id=? ORDER BY timestamp DESC LIMIT ?",
            (guild_id, limit)
        ) as cur:
            return await cur.fetchall()

    # ─── Custom messages ──────────────────────────────────────────────────
    async def get_message(self, guild_id: int, key: str, default: str = None):
        async with self.conn.execute(
            "SELECT content FROM custom_messages WHERE guild_id=? AND key=?",
            (guild_id, key)
        ) as cur:
            row = await cur.fetchone()
            return row["content"] if row else default

    async def set_message(self, guild_id: int, key: str, content: str):
        await self.conn.execute(
            "INSERT OR REPLACE INTO custom_messages (guild_id, key, content) VALUES (?,?,?)",
            (guild_id, key, content)
        )
        await self.conn.commit()
