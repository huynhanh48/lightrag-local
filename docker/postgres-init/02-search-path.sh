#!/usr/bin/env bash
# Set ag_catalog on the default search_path so openCypher (cypher(...))
# calls work without each session having to LOAD 'age' + SET search_path.
set -euo pipefail

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    ALTER DATABASE "$POSTGRES_DB" SET search_path = ag_catalog, "\$user", public;
EOSQL
