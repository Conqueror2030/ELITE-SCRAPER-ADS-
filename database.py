import aiosqlite
import logging

logger = logging.getLogger(__name__)

DB_PATH = "pipeline_vault.db"

async def init_db():
    """Initializes the database and creates required tables if they don't exist."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS ingestion_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                target_name TEXT,
                resource_url TEXT,
                domain_path TEXT,
                parsing_status INTEGER DEFAULT 0
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS resolved_entities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                target_name TEXT,
                domain_path TEXT,
                validation_tag TEXT,
                location_markers TEXT,
                secondary_identity_name TEXT,
                contact_communication_string TEXT,
                web_profile_url TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.commit()
        logger.info(f"Database {DB_PATH} initialized successfully.")

async def insert_ingestion_targets(targets):
    """
    Bulk inserts discovered targets into the ingestion_queue.
    targets is a list of tuples: (target_name, resource_url, domain_path)
    """
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executemany("""
            INSERT INTO ingestion_queue (target_name, resource_url, domain_path)
            VALUES (?, ?, ?)
        """, targets)
        await db.commit()

async def get_next_unprocessed_target():
    """Fetches the next target with parsing_status 0."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT id, target_name, resource_url, domain_path
            FROM ingestion_queue
            WHERE parsing_status = 0
            LIMIT 1
        """) as cursor:
            row = await cursor.fetchone()
            if row:
                return dict(row)
            return None

async def update_parsing_status(target_id, status):
    """Updates the parsing_status of a target."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            UPDATE ingestion_queue
            SET parsing_status = ?
            WHERE id = ?
        """, (status, target_id))
        await db.commit()

async def insert_resolved_entity(entity):
    """
    Inserts a resolved entity record into the resolved_entities table.
    entity is a dict matching the schema.
    """
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO resolved_entities (
                target_name, domain_path, validation_tag, location_markers,
                secondary_identity_name, contact_communication_string, web_profile_url
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            entity.get('target_name'),
            entity.get('domain_path'),
            entity.get('validation_tag'),
            entity.get('location_markers'),
            entity.get('secondary_identity_name'),
            entity.get('contact_communication_string'),
            entity.get('web_profile_url')
        ))
        await db.commit()
