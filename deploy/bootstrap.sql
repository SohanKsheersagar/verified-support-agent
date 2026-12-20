CREATE EXTENSION IF NOT EXISTS vector;
\getenv app_password TRAILHEAD_PASSWORD
CREATE ROLE trailhead LOGIN PASSWORD :'app_password';
GRANT USAGE, CREATE ON SCHEMA public TO trailhead;
