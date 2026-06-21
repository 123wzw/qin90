"""PostgreSQL database connection for metadata management."""

import json
import logging
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any, AsyncGenerator, Dict, List, Optional

import asyncpg

logger = logging.getLogger(__name__)


class PostgresClient:
    """Async PostgreSQL client for metadata management."""

    _instance: Optional["PostgresClient"] = None

    def __init__(
        self,
        host: str = "localhost",
        port: int = 5432,
        username: str = "postgres",
        password: str = "postgres",
        database: str = "genome_viz",
    ):
        """Initialize PostgreSQL client."""
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.database = database
        self._pool: Optional[asyncpg.Pool] = None

    @classmethod
    def get_instance(cls, **kwargs) -> "PostgresClient":
        """Get singleton instance."""
        if cls._instance is None:
            cls._instance = cls(**kwargs)
        return cls._instance

    async def connect(self) -> None:
        """Create connection pool."""
        if self._pool is not None:
            return

        logger.info(f"Connecting to PostgreSQL at {self.host}:{self.port}")
        self._pool = await asyncpg.create_pool(
            host=self.host,
            port=self.port,
            user=self.username,
            password=self.password,
            database=self.database,
            min_size=2,
            max_size=10,
        )

        await self._init_schema()
        logger.info("Connected to PostgreSQL successfully")

    async def close(self) -> None:
        """Close connection pool."""
        if self._pool is not None:
            await self._pool.close()
            self._pool = None
            logger.info("PostgreSQL connection closed")

    async def _init_schema(self) -> None:
        """Initialize database schema."""
        assert self._pool is not None

        schema_sql = """
            CREATE TABLE IF NOT EXISTS users (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                email VARCHAR(255) UNIQUE NOT NULL,
                password_hash VARCHAR(255) NOT NULL,
                role VARCHAR(50) DEFAULT 'user',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS samples (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                user_id UUID REFERENCES users(id),
                name VARCHAR(255) NOT NULL,
                species VARCHAR(100) DEFAULT 'Homo sapiens',
                assembly VARCHAR(50) DEFAULT 'hg38',
                file_path VARCHAR(1024),
                variant_count INTEGER DEFAULT 0,
                status VARCHAR(50) DEFAULT 'uploading',
                metadata JSONB,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS analysis_tasks (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                sample_id UUID REFERENCES samples(id),
                type VARCHAR(100) NOT NULL,
                status VARCHAR(50) DEFAULT 'pending',
                parameters JSONB,
                result JSONB,
                error_message TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed_at TIMESTAMP
            );

            CREATE INDEX IF NOT EXISTS idx_samples_user ON samples(user_id);
            CREATE INDEX IF NOT EXISTS idx_tasks_sample ON analysis_tasks(sample_id);
            CREATE INDEX IF NOT EXISTS idx_tasks_status ON analysis_tasks(status);
        """

        async with self._pool.acquire() as conn:
            await conn.execute(schema_sql)

    async def execute(self, query: str, *args) -> str:
        """Execute a query and return status.

        Args:
            query: SQL query
            *args: Query parameters

        Returns:
            Query status string
        """
        if self._pool is None:
            await self.connect()
        assert self._pool is not None

        async with self._pool.acquire() as conn:
            return await conn.execute(query, *args)

    async def fetchrow(self, query: str, *args) -> Optional[Dict[str, Any]]:
        """Fetch a single row.

        Args:
            query: SQL query
            *args: Query parameters

        Returns:
            Row as dictionary or None
        """
        if self._pool is None:
            await self.connect()
        assert self._pool is not None

        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(query, *args)
            return dict(row) if row else None

    async def fetch(self, query: str, *args) -> List[Dict[str, Any]]:
        """Fetch multiple rows.

        Args:
            query: SQL query
            *args: Query parameters

        Returns:
            List of rows as dictionaries
        """
        if self._pool is None:
            await self.connect()
        assert self._pool is not None

        async with self._pool.acquire() as conn:
            rows = await conn.fetch(query, *args)
            return [dict(row) for row in rows]

    async def create_sample(
        self,
        user_id: Optional[uuid.UUID],
        name: str,
        species: str = "Homo sapiens",
        assembly: str = "hg38",
        file_path: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Create a new sample record.

        Args:
            user_id: Optional user UUID
            name: Sample name
            species: Species name
            assembly: Genome assembly
            file_path: Path to VCF file
            metadata: Additional metadata

        Returns:
            Created sample record
        """
        sample_id = uuid.uuid4()
        query = """
            INSERT INTO samples (id, user_id, name, species, assembly, file_path, metadata)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            RETURNING *
        """
        metadata_json = json.dumps(metadata) if metadata else None
        row = await self.fetchrow(
            query,
            sample_id,
            user_id,
            name,
            species,
            assembly,
            file_path,
            metadata_json,
        )
        return row or {"id": sample_id}

    async def update_sample_status(
        self,
        sample_id: uuid.UUID,
        status: str,
        variant_count: Optional[int] = None,
        error_message: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Update sample processing status.

        Args:
            sample_id: Sample UUID
            status: New status
            variant_count: Optional variant count
            error_message: Optional error message

        Returns:
            Updated sample record
        """
        if variant_count is not None:
            query = """
                UPDATE samples
                SET status = $1, variant_count = $2,
                    metadata = COALESCE(metadata, '{}'::jsonb) || $3::jsonb
                WHERE id = $4
                RETURNING *
            """
            metadata_update = {"error": error_message} if error_message else {}
            return await self.fetchrow(
                query, status, variant_count, json.dumps(metadata_update), sample_id
            )
        else:
            query = """
                UPDATE samples
                SET status = $1,
                    metadata = COALESCE(metadata, '{}'::jsonb) || $2::jsonb
                WHERE id = $3
                RETURNING *
            """
            metadata_update = {"error": error_message} if error_message else {}
            return await self.fetchrow(
                query, status, json.dumps(metadata_update), sample_id
            )

    async def get_sample(
        self,
        sample_id: uuid.UUID,
    ) -> Optional[Dict[str, Any]]:
        """Get sample by ID.

        Args:
            sample_id: Sample UUID

        Returns:
            Sample record or None
        """
        return await self.fetchrow("SELECT * FROM samples WHERE id = $1", sample_id)

    async def list_samples(
        self,
        user_id: Optional[uuid.UUID] = None,
        status: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """List samples with optional filters.

        Args:
            user_id: Optional user filter
            status: Optional status filter
            limit: Max results
            offset: Pagination offset

        Returns:
            List of sample records
        """
        conditions = []
        params: List[Any] = []
        param_idx = 1

        if user_id is not None:
            conditions.append(f"user_id = ${param_idx}")
            params.append(user_id)
            param_idx += 1

        if status is not None:
            conditions.append(f"status = ${param_idx}")
            params.append(status)
            param_idx += 1

        where = " AND ".join(conditions)
        if where:
            where = "WHERE " + where

        query = f"""
            SELECT * FROM samples {where}
            ORDER BY created_at DESC
            LIMIT ${param_idx} OFFSET ${param_idx + 1}
        """
        params.extend([limit, offset])

        return await self.fetch(query, *params)

    async def delete_sample(
        self,
        sample_id: uuid.UUID,
    ) -> bool:
        """Delete a sample and its associated tasks.

        Args:
            sample_id: Sample UUID

        Returns:
            True if deleted
        """
        await self.execute("DELETE FROM analysis_tasks WHERE sample_id = $1", sample_id)
        result = await self.execute("DELETE FROM samples WHERE id = $1", sample_id)
        return "DELETE 1" in result

    async def create_analysis_task(
        self,
        sample_id: uuid.UUID,
        task_type: str,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Create a new analysis task.

        Args:
            sample_id: Sample UUID
            task_type: Type of analysis
            parameters: Analysis parameters

        Returns:
            Created task record
        """
        task_id = uuid.uuid4()
        query = """
            INSERT INTO analysis_tasks (id, sample_id, type, parameters)
            VALUES ($1, $2, $3, $4)
            RETURNING *
        """
        row = await self.fetchrow(
            query,
            task_id,
            sample_id,
            task_type,
            json.dumps(parameters) if parameters else None,
        )
        return row or {"id": task_id}

    async def update_analysis_task(
        self,
        task_id: uuid.UUID,
        status: str,
        result: Optional[Dict[str, Any]] = None,
        error_message: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Update analysis task status and result.

        Args:
            task_id: Task UUID
            status: New status
            result: Optional analysis result
            error_message: Optional error message

        Returns:
            Updated task record
        """
        completed_at = datetime.utcnow() if status in ["completed", "failed"] else None
        query = """
            UPDATE analysis_tasks
            SET status = $1, result = $2, error_message = $3,
                completed_at = $4
            WHERE id = $5
            RETURNING *
        """
        return await self.fetchrow(
            query,
            status,
            json.dumps(result) if result else None,
            error_message,
            completed_at,
            task_id,
        )

    async def get_analysis_task(
        self,
        task_id: uuid.UUID,
    ) -> Optional[Dict[str, Any]]:
        """Get analysis task by ID.

        Args:
            task_id: Task UUID

        Returns:
            Task record or None
        """
        return await self.fetchrow(
            "SELECT * FROM analysis_tasks WHERE id = $1", task_id
        )

    async def list_analysis_tasks(
        self,
        sample_id: Optional[uuid.UUID] = None,
        status: Optional[str] = None,
        task_type: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """List analysis tasks with filters.

        Args:
            sample_id: Optional sample filter
            status: Optional status filter
            task_type: Optional type filter
            limit: Max results
            offset: Pagination offset

        Returns:
            List of task records
        """
        conditions = []
        params: List[Any] = []
        param_idx = 1

        if sample_id is not None:
            conditions.append(f"sample_id = ${param_idx}")
            params.append(sample_id)
            param_idx += 1

        if status is not None:
            conditions.append(f"status = ${param_idx}")
            params.append(status)
            param_idx += 1

        if task_type is not None:
            conditions.append(f"type = ${param_idx}")
            params.append(task_type)
            param_idx += 1

        where = " AND ".join(conditions)
        if where:
            where = "WHERE " + where

        query = f"""
            SELECT * FROM analysis_tasks {where}
            ORDER BY created_at DESC
            LIMIT ${param_idx} OFFSET ${param_idx + 1}
        """
        params.extend([limit, offset])

        return await self.fetch(query, *params)


@asynccontextmanager
async def get_postgres_client(
    host: str = "localhost",
    port: int = 5432,
    username: str = "postgres",
    password: str = "postgres",
    database: str = "genome_viz",
) -> AsyncGenerator[PostgresClient, None]:
    """Context manager for PostgreSQL client."""
    client = PostgresClient(host, port, username, password, database)
    await client.connect()
    try:
        yield client
    finally:
        await client.close()
