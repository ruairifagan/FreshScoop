-- Initialize database with required extensions

-- Create pg_trgm extension (required for keyword-based article linking)
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Create unaccent extension (useful for text normalization)
CREATE EXTENSION IF NOT EXISTS unaccent;

-- COMMENT about purpose and requirements
COMMENT ON DATABASE newsaggregator IS 'Main database for FreshScoop - Requires pg_trgm extension';

-- Create any other required extensions or settings here

-- Log that initialization is complete
DO $$
BEGIN
    RAISE NOTICE 'FreshScoop database initialization completed with required extensions';
END $$; 