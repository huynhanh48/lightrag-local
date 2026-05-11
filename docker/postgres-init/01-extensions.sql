-- Enable pgvector and Apache AGE on the default database created by
-- $POSTGRES_DB. Runs only on first container start (empty data dir).
-- The postgres docker-entrypoint connects psql to $POSTGRES_DB before
-- running this file, so plain CREATE EXTENSION targets the right DB.

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS age;

-- AGE expects its catalog schema on search_path for openCypher calls.
LOAD 'age';
