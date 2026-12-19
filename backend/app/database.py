from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.config import settings
from app.logging_config import setup_logging

logger = setup_logging("documind")
 
_engine = None
 
 
def get_engine():
    global _engine
    if _engine is None:
        _engine = create_engine(
            settings.database_url,
            pool_pre_ping=True,
            pool_recycle=300,
        )
    return _engine
 
 
def check_connection() -> bool:
    """Check database connectivity and measure connection/query timings."""
    import time

    try:
        engine = get_engine()

        start = time.perf_counter()
        conn = engine.connect()
        connection_ms = (time.perf_counter() - start) * 1000

        try:
            start = time.perf_counter()
            conn.execute(text("SELECT 1"))
            query_ms = (time.perf_counter() - start) * 1000
        finally:
            conn.close()

        logger.info(
            "database health check timing",
            extra={
                "connection_ms": round(connection_ms, 2),
                "query_ms": round(query_ms, 2),
            },
        )
        return True

    except SQLAlchemyError as e:
        logger.error(
            "database health check failed",
            extra={"error": str(e)},
        )
        return False

 
 
def init_db():
    with get_engine().connect() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
 
        # --- Auth tables --------------------------------------------------
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                token_version INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))
        # For a database created before this column existed. Postgres 9.6+
        # (true of any Neon/Render Postgres in practice) supports IF NOT
        # EXISTS on ADD COLUMN, so this is safe to run every startup.
        conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS token_version INTEGER NOT NULL DEFAULT 0"))
        # Per-user counters, incremented alongside the global counters in
        # app/metrics.py. Separate from that in-memory, process-local
        # Metrics class: this is per-user, persisted, and survives a
        # restart -- the two serve different purposes and neither
        # replaces the other.
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS user_usage (
                user_id INTEGER PRIMARY KEY REFERENCES users(id),
                ingests_count INTEGER DEFAULT 0,
                queries_count INTEGER DEFAULT 0,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))
 
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS document_chunks (
                id SERIAL PRIMARY KEY,
                content TEXT NOT NULL,
                embedding vector(3072),
                document_name TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS documents (
                id SERIAL PRIMARY KEY,
                doc_id TEXT UNIQUE NOT NULL,
                filename TEXT NOT NULL,
                content_hash TEXT,
                summary TEXT,
                facts TEXT,
                chunk_count INTEGER DEFAULT 0,
                is_partial BOOLEAN DEFAULT FALSE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))
        # Migration-safe: add columns if the table pre-dates them.
        conn.execute(text("""
            ALTER TABLE documents ADD COLUMN IF NOT EXISTS chunk_count INTEGER DEFAULT 0
        """))
        conn.execute(text("""
            ALTER TABLE documents ADD COLUMN IF NOT EXISTS is_partial BOOLEAN DEFAULT FALSE
        """))
        conn.execute(text("""
            ALTER TABLE documents ADD COLUMN IF NOT EXISTS content_hash TEXT
        """))
        # Nullable and not backfilled automatically -- see MIGRATION.md.
        # Existing rows get user_id = NULL, which matches no authenticated
        # user (NULL = :id is NULL, not true, in SQL), so they become
        # unreachable via the user-scoped queries below until manually
        # backfilled or re-uploaded. Deliberate: the alternative is
        # leaving pre-auth rows readable by any account, which defeats
        # the point of adding auth in the first place.
        conn.execute(text("""
            ALTER TABLE documents ADD COLUMN IF NOT EXISTS user_id INTEGER REFERENCES users(id)
        """))
        # True when summary/facts generation hit a QuotaError and the
        # stored summary/facts are just the "unavailable, quota reached"
        # placeholder text -- NOT when the chunks/embeddings failed (see
        # is_partial for that). Without this flag, the content-hash reuse
        # path in RagService.load_pdf() had no way to tell "a real summary
        # was generated" apart from "a placeholder was saved because the
        # quota was hit at that moment" -- so every re-upload of the same
        # file just served the stale placeholder back forever, even long
        # after the quota had reset. This flag is what lets a re-upload
        # retry ONLY the summary/facts generation (cheap) instead of
        # either silently failing forever or re-embedding everything
        # (expensive, and burns embed quota for no reason).
        conn.execute(text("""
            ALTER TABLE documents ADD COLUMN IF NOT EXISTS needs_summary_retry BOOLEAN DEFAULT FALSE
        """))
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_documents_content_hash ON documents (content_hash)
        """))
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_documents_user_id ON documents (user_id)
        """))
        # Every search_chunks() call filters WHERE document_name = :doc_id before
        # sorting by vector distance. Without this, that filter is a sequential
        # scan over the whole document_chunks table on every single query.
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_document_chunks_document_name
            ON document_chunks (document_name)
        """))
        conn.commit()
 
    # The ANN index on `embedding` is handled in its own connection/transaction,
    # deliberately isolated from everything above. pgvector's plain `vector`
    # type can only be HNSW-indexed up to 2,000 dimensions — Gemini's
    # embeddings are 3,072-dim, so a direct index on `embedding` fails outright
    # (this took the app down once already, since a failed statement here
    # previously crashed startup). Casting to `halfvec`, which supports HNSW
    # up to 4,000 dimensions, is pgvector's own documented workaround for
    # exactly this case. If index creation fails for any reason (older
    # pgvector version, future limit changes, etc.), we log it and continue —
    # search still works via sequential scan, just slower as the table grows.
    # A missing ANN index should never be a reason the whole API refuses to boot.
    try:
        with get_engine().connect() as conn:
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_document_chunks_embedding
                ON document_chunks
                USING hnsw ((embedding::halfvec(3072)) halfvec_cosine_ops)
            """))
            conn.commit()
    except Exception as e:  # noqa: BLE001 -- deliberate: a missing ANN index should degrade to a full scan, never block app startup, regardless of which pgvector/driver error caused it
        logger.warning(
            "Could not create ANN index on document_chunks.embedding -- "
            "vector search will still work but will use a full scan instead of an index",
            extra={"error": str(e)},
        )
 
 
# --- Users ------------------------------------------------------------
 
def create_user(email: str, password_hash: str) -> dict:
    with get_engine().connect() as conn:
        result = conn.execute(
            text("""
                INSERT INTO users (email, password_hash)
                VALUES (:email, :password_hash)
                RETURNING id, email, created_at
            """),
            {"email": email, "password_hash": password_hash},
        ).fetchone()
        conn.execute(
            text("""
                INSERT INTO user_usage (user_id) VALUES (:user_id)
                ON CONFLICT (user_id) DO NOTHING
            """),
            {"user_id": result[0]},
        )
        conn.commit()
        return {"id": result[0], "email": result[1], "created_at": result[2], "token_version": 0}
 
 
def get_user_by_email(email: str) -> dict:
    with get_engine().connect() as conn:
        result = conn.execute(
            text("SELECT id, email, password_hash, created_at, token_version FROM users WHERE email = :email"),
            {"email": email},
        ).fetchone()
        if result:
            return {
                "id": result[0], "email": result[1], "password_hash": result[2],
                "created_at": result[3], "token_version": result[4],
            }
        return None
 
 
def get_user_by_id(user_id: int) -> dict:
    with get_engine().connect() as conn:
        result = conn.execute(
            text("SELECT id, email, created_at, token_version FROM users WHERE id = :id"),
            {"id": user_id},
        ).fetchone()
        if result:
            return {"id": result[0], "email": result[1], "created_at": result[2], "token_version": result[3]}
        return None
 
 
def increment_token_version(user_id: int) -> None:
    """Bumps the user's token_version, which immediately invalidates every
    access token issued before this call (see get_current_user in
    auth.py, which rejects any token whose embedded "tv" claim doesn't
    match the current value in the database). Called on logout.
 
    This is an all-or-nothing revocation, not a per-token one: it kills
    every outstanding session for the user at once, not just the one
    logging out. There's no refresh-token or per-device session tracking
    in this app, so there's no way to target a single token without
    storing every issued token somewhere and checking a denylist on every
    request -- more moving parts for a benefit (revoke this device only,
    keep others logged in) this single-session app doesn't need yet.
    """
    with get_engine().begin() as conn:
        conn.execute(
            text("UPDATE users SET token_version = token_version + 1 WHERE id = :id"),
            {"id": user_id},
        )
 
 
def get_ingest_count(user_id: int) -> int:
    """Total ingests this user has ever run. Used to enforce
    settings.max_ingests_per_user -- a cap independent of any IP-based
    rate limiting, so it still holds even if X-Forwarded-For is spoofed
    (see app/auth.py's note on Render's header behavior being disputed)."""
    with get_engine().connect() as conn:
        result = conn.execute(
            text("SELECT ingests_count FROM user_usage WHERE user_id = :user_id"),
            {"user_id": user_id},
        ).fetchone()
        return result[0] if result else 0
 
 
def increment_user_usage(user_id: int, kind: str) -> None:
    """kind is 'ingests' or 'queries'. Upserts so this is safe even if a
    user row predates the user_usage table (shouldn't happen post-init_db,
    but cheap insurance)."""
    column = "ingests_count" if kind == "ingests" else "queries_count"
    with get_engine().connect() as conn:
        conn.execute(
            text(f"""
                INSERT INTO user_usage (user_id, {column}, updated_at)
                VALUES (:user_id, 1, CURRENT_TIMESTAMP)
                ON CONFLICT (user_id) DO UPDATE
                SET {column} = user_usage.{column} + 1, updated_at = CURRENT_TIMESTAMP
            """),
            {"user_id": user_id},
        )
        conn.commit()
 
 
# --- Chunks -------------------------------------------------------------
 
def insert_chunk(content: str, embedding: list, doc_id: str):
    vector_str = "[" + ",".join(map(str, embedding)) + "]"
    with get_engine().connect() as conn:
        conn.execute(
            text("""
                INSERT INTO document_chunks (content, embedding, document_name)
                VALUES (:content, :embedding, :document_name)
            """),
            {"content": content, "embedding": vector_str, "document_name": doc_id}
        )
        conn.commit()
 
 
def insert_chunks(chunks: list, embeddings: list, doc_id: str) -> None:
    """Insert many chunks in ONE transaction: every row commits together
    or none do. Replaces calling insert_chunk() in a loop, which opened a
    connection and committed once per chunk (~12 ms each locally, plus a
    network round trip per chunk against a hosted database) and could
    leave half a batch behind if it failed midway."""
    if len(chunks) != len(embeddings):
        raise ValueError("chunks and embeddings must be the same length")
    if not chunks:
        return
    rows = [
        {
            "content": chunk,
            "embedding": "[" + ",".join(map(str, embedding)) + "]",
            "document_name": doc_id,
        }
        for chunk, embedding in zip(chunks, embeddings)
    ]
    with get_engine().begin() as conn:
        conn.execute(
            text("""
                INSERT INTO document_chunks (content, embedding, document_name)
                VALUES (:content, :embedding, :document_name)
            """),
            rows,
        )
 
 
def delete_chunks(doc_id: str) -> int:
    """Remove every chunk stored under doc_id and return how many were
    deleted. Used to roll back a failed ingest: the doc_id was generated
    moments ago for this request, so there is no documents row to keep."""
    with get_engine().begin() as conn:
        result = conn.execute(
            text("DELETE FROM document_chunks WHERE document_name = :document_name"),
            {"document_name": doc_id},
        )
        return result.rowcount
 
 
def delete_document(doc_id: str, user_id: int) -> bool:
    """Delete a document and its chunks, but only if user_id owns it.
    Returns False -- and deletes nothing -- when the document does not
    exist or belongs to someone else, so callers can answer 404 for both
    cases without revealing which one it was. The ownership check and both
    deletes run in a single transaction."""
    with get_engine().begin() as conn:
        owned = conn.execute(
            text("DELETE FROM documents WHERE doc_id = :doc_id AND user_id = :user_id RETURNING doc_id"),
            {"doc_id": doc_id, "user_id": user_id},
        ).fetchone()
        if not owned:
            return False
        conn.execute(
            text("DELETE FROM document_chunks WHERE document_name = :document_name"),
            {"document_name": doc_id},
        )
        return True
 
 
def search_chunks(query_embedding: list, doc_id: str, top_k: int = 3) -> list:
    """No user_id filter here by design: doc_id is an unguessable UUID,
    and every caller (RagService.ask, via the /query route) is required
    to confirm the caller owns doc_id via get_document(doc_id, user_id)
    BEFORE calling this. Ownership is enforced once, at that lookup, not
    duplicated into every downstream chunk query."""
    vector_str = "[" + ",".join(map(str, query_embedding)) + "]"
    with get_engine().connect() as conn:
        result = conn.execute(
            text("""
                SELECT content FROM document_chunks
                WHERE document_name = :document_name
                ORDER BY embedding::halfvec(3072) <=> CAST(:embedding AS halfvec(3072))
                LIMIT :k
            """),
            {"embedding": vector_str, "k": top_k, "document_name": doc_id}
        )
        return [row[0] for row in result.fetchall()]
 
 
# --- Documents (user_id-scoped) -----------------------------------------
 
def save_document(doc_id: str, filename: str, content_hash: str, summary: str, facts: str,
                   chunk_count: int = 0, is_partial: bool = False, user_id: int | None = None,
                   needs_summary_retry: bool = False):
    with get_engine().connect() as conn:
        conn.execute(
            text("""
                INSERT INTO documents (doc_id, filename, content_hash, summary, facts, chunk_count, is_partial, user_id, needs_summary_retry)
                VALUES (:doc_id, :filename, :content_hash, :summary, :facts, :chunk_count, :is_partial, :user_id, :needs_summary_retry)
                ON CONFLICT (doc_id) DO UPDATE
                SET summary = EXCLUDED.summary,
                    facts = EXCLUDED.facts,
                    chunk_count = EXCLUDED.chunk_count,
                    is_partial = EXCLUDED.is_partial,
                    needs_summary_retry = EXCLUDED.needs_summary_retry
            """),
            {"doc_id": doc_id, "filename": filename, "content_hash": content_hash,
             "summary": summary, "facts": facts, "chunk_count": chunk_count,
             "is_partial": is_partial, "user_id": user_id, "needs_summary_retry": needs_summary_retry}
        )
        conn.commit()
 
 
def get_document(doc_id: str, user_id: int) -> dict:
    """user_id is required, not optional: every caller must know who is
    asking. Passing None here won't magically return unowned/pre-auth
    rows -- SQL's `user_id = NULL` is NULL, not true, so it matches
    nothing, same as for any other mismatched id. See MIGRATION.md."""
    with get_engine().connect() as conn:
        result = conn.execute(
            text("""
                SELECT doc_id, filename, summary, facts, chunk_count, is_partial, content_hash, needs_summary_retry
                FROM documents WHERE doc_id = :doc_id AND user_id = :user_id
            """),
            {"doc_id": doc_id, "user_id": user_id}
        ).fetchone()
        if result:
            return {"doc_id": result[0], "filename": result[1], "summary": result[2],
                    "facts": result[3], "chunk_count": result[4], "is_partial": result[5],
                    "content_hash": result[6], "needs_summary_retry": result[7]}
        return None
 
 
def get_document_by_hash(content_hash: str, user_id: int) -> dict:
    """
    Look up the most recent document with this exact content hash,
    scoped to one user -- reuse/dedup is per-account, not global, so
    uploading the same PDF as two different users creates two rows (each
    user gets their own doc_id to own/delete/query independently) even
    though the underlying chunks and embeddings are identical content.
    """
    with get_engine().connect() as conn:
        result = conn.execute(
            text("""
                SELECT doc_id, filename, summary, facts, chunk_count, is_partial, needs_summary_retry
                FROM documents
                WHERE content_hash = :content_hash AND user_id = :user_id
                ORDER BY created_at DESC
                LIMIT 1
            """),
            {"content_hash": content_hash, "user_id": user_id}
        ).fetchone()
        if result:
            return {"doc_id": result[0], "filename": result[1], "summary": result[2],
                    "facts": result[3], "chunk_count": result[4], "partial": result[5],
                    "needs_summary_retry": result[6]}
        return None
 
 
def clear_document(doc_id: str):
    with get_engine().connect() as conn:
        conn.execute(
            text("DELETE FROM document_chunks WHERE document_name = :document_name"),
            {"document_name": doc_id}
        )
        conn.execute(
            text("DELETE FROM documents WHERE doc_id = :doc_id"),
            {"doc_id": doc_id}
        )
        conn.commit()
