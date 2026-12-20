FROM pgvector/pgvector:pg16
COPY bootstrap.sql /docker-entrypoint-initdb.d/001-bootstrap.sql
