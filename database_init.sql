-- Database initialization script
-- This script sets up initial data and configurations

-- Create database user with proper permissions
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'solana_app_user') THEN
        CREATE ROLE solana_app_user WITH LOGIN PASSWORD 'app_password_2024';
    END IF;
END
$$;

-- Grant permissions to the application user
GRANT CONNECT ON DATABASE solana_dashboard TO solana_app_user;
GRANT USAGE ON SCHEMA public TO solana_app_user;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO solana_app_user;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO solana_app_user;

-- Set default privileges for future tables
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO solana_app_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO solana_app_user;

-- Create initial system configuration
INSERT INTO system_health (component, status, message, metrics, timestamp)
VALUES 
    ('database', 'healthy', 'Database initialized successfully', '{"version": "15", "extensions": ["uuid-ossp"]}', NOW()),
    ('collector', 'pending', 'Data collector not yet started', '{}', NOW()),
    ('dashboard', 'pending', 'Dashboard not yet started', '{}', NOW()),
    ('websocket', 'pending', 'WebSocket server not yet started', '{}', NOW());

-- Insert initial network stats (placeholder)
INSERT INTO network_stats (current_slot, epoch, block_time_avg, tps, memory_pool_size, network_type)
VALUES (0, 0, 0.4, 0.0, 0, 'testnet');

-- Insert initial validator stats (placeholder)
INSERT INTO validator_stats (active_validators, delinquent_validators, total_validators, network_participation)
VALUES (0, 0, 0, 0.0);

-- Insert initial supply stats (placeholder)
INSERT INTO supply_stats (total_supply, circulating_supply, non_circulating_supply, inflation_rate)
VALUES (NULL, NULL, NULL, NULL);

-- Insert initial network health (placeholder)
INSERT INTO network_health (uptime, latency, error_rate, connection_status)
VALUES (99.9, 0.0, 0.0, 'initializing');

-- Create indexes for better performance on time-based queries
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_network_stats_created_at ON network_stats(created_at DESC);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_validator_stats_created_at ON validator_stats(created_at DESC);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_supply_stats_created_at ON supply_stats(created_at DESC);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_network_health_created_at ON network_health(created_at DESC);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_blocks_created_at ON blocks(created_at DESC);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_transactions_created_at ON transactions(created_at DESC);

-- Create a function to get dashboard summary data
CREATE OR REPLACE FUNCTION get_dashboard_summary()
RETURNS JSONB AS $$
DECLARE
    result JSONB;
    latest_network JSONB;
    latest_validator JSONB;
    latest_supply JSONB;
    latest_health JSONB;
    recent_blocks_count INTEGER;
    recent_transactions_count INTEGER;
    memory_pool_count INTEGER;
BEGIN
    -- Get latest network stats
    SELECT to_jsonb(ns.*) INTO latest_network
    FROM network_stats ns
    ORDER BY ns.timestamp DESC
    LIMIT 1;
    
    -- Get latest validator stats
    SELECT to_jsonb(vs.*) INTO latest_validator
    FROM validator_stats vs
    ORDER BY vs.timestamp DESC
    LIMIT 1;
    
    -- Get latest supply stats
    SELECT to_jsonb(ss.*) INTO latest_supply
    FROM supply_stats ss
    ORDER BY ss.timestamp DESC
    LIMIT 1;
    
    -- Get latest network health
    SELECT to_jsonb(nh.*) INTO latest_health
    FROM network_health nh
    ORDER BY nh.timestamp DESC
    LIMIT 1;
    
    -- Get counts
    SELECT COUNT(*) INTO recent_blocks_count
    FROM blocks
    WHERE created_at > NOW() - INTERVAL '1 hour';
    
    SELECT COUNT(*) INTO recent_transactions_count
    FROM transactions
    WHERE created_at > NOW() - INTERVAL '1 hour';
    
    SELECT COUNT(*) INTO memory_pool_count
    FROM memory_pool
    WHERE status = 'pending';
    
    -- Build result
    result := jsonb_build_object(
        'network_stats', COALESCE(latest_network, '{}'::jsonb),
        'validator_stats', COALESCE(latest_validator, '{}'::jsonb),
        'supply_stats', COALESCE(latest_supply, '{}'::jsonb),
        'network_health', COALESCE(latest_health, '{}'::jsonb),
        'counts', jsonb_build_object(
            'recent_blocks', recent_blocks_count,
            'recent_transactions', recent_transactions_count,
            'memory_pool_pending', memory_pool_count
        ),
        'generated_at', NOW()
    );
    
    RETURN result;
END;
$$ LANGUAGE plpgsql;

-- Create a function to get historical data for charts
CREATE OR REPLACE FUNCTION get_historical_data(period_hours INTEGER DEFAULT 24)
RETURNS TABLE(
    timestamp TIMESTAMP WITH TIME ZONE,
    tps DECIMAL(10,2),
    block_time DECIMAL(10,6),
    active_validators INTEGER,
    network_participation DECIMAL(5,2)
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        ns.timestamp,
        ns.tps,
        ns.block_time_avg as block_time,
        vs.active_validators,
        vs.network_participation
    FROM network_stats ns
    LEFT JOIN validator_stats vs ON DATE_TRUNC('minute', ns.timestamp) = DATE_TRUNC('minute', vs.timestamp)
    WHERE ns.timestamp > NOW() - (period_hours || ' hours')::INTERVAL
    ORDER BY ns.timestamp ASC;
END;
$$ LANGUAGE plpgsql;

-- Create a function to get recent blocks with transaction counts
CREATE OR REPLACE FUNCTION get_recent_blocks(limit_count INTEGER DEFAULT 20)
RETURNS TABLE(
    slot BIGINT,
    timestamp TIMESTAMP WITH TIME ZONE,
    block_time DECIMAL(10,6),
    transaction_count INTEGER,
    block_height BIGINT,
    leader VARCHAR(44),
    rewards BIGINT
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        b.slot,
        b.timestamp,
        b.block_time,
        b.transaction_count,
        b.block_height,
        b.leader,
        b.rewards
    FROM blocks b
    ORDER BY b.slot DESC
    LIMIT limit_count;
END;
$$ LANGUAGE plpgsql;

-- Create a function to get memory pool summary
CREATE OR REPLACE FUNCTION get_memory_pool_summary()
RETURNS JSONB AS $$
DECLARE
    result JSONB;
    total_count INTEGER;
    pending_count INTEGER;
    processing_count INTEGER;
    avg_fee DECIMAL;
    avg_compute_units INTEGER;
BEGIN
    SELECT 
        COUNT(*),
        COUNT(*) FILTER (WHERE status = 'pending'),
        COUNT(*) FILTER (WHERE status = 'processing'),
        AVG(priority_fee),
        AVG(compute_units)
    INTO total_count, pending_count, processing_count, avg_fee, avg_compute_units
    FROM memory_pool;
    
    result := jsonb_build_object(
        'summary', jsonb_build_object(
            'total', total_count,
            'pending', pending_count,
            'processing', processing_count,
            'avg_fee', COALESCE(avg_fee, 0),
            'avg_compute_units', COALESCE(avg_compute_units, 0)
        ),
        'generated_at', NOW()
    );
    
    RETURN result;
END;
$$ LANGUAGE plpgsql;

-- Grant execute permissions on functions
GRANT EXECUTE ON FUNCTION get_dashboard_summary() TO solana_app_user;
GRANT EXECUTE ON FUNCTION get_historical_data(INTEGER) TO solana_app_user;
GRANT EXECUTE ON FUNCTION get_recent_blocks(INTEGER) TO solana_app_user;
GRANT EXECUTE ON FUNCTION get_memory_pool_summary() TO solana_app_user;

-- Create a view for real-time dashboard data
CREATE OR REPLACE VIEW dashboard_realtime AS
SELECT 
    ns.current_slot,
    ns.epoch,
    ns.block_time_avg,
    ns.tps,
    ns.memory_pool_size,
    ns.network_type,
    vs.active_validators,
    vs.delinquent_validators,
    vs.total_validators,
    vs.network_participation,
    ss.total_supply,
    ss.circulating_supply,
    ss.non_circulating_supply,
    nh.uptime,
    nh.latency,
    nh.error_rate,
    nh.connection_status,
    ns.timestamp as last_updated
FROM network_stats ns
LEFT JOIN validator_stats vs ON DATE_TRUNC('minute', ns.timestamp) = DATE_TRUNC('minute', vs.timestamp)
LEFT JOIN supply_stats ss ON DATE_TRUNC('minute', ns.timestamp) = DATE_TRUNC('minute', ss.timestamp)
LEFT JOIN network_health nh ON DATE_TRUNC('minute', ns.timestamp) = DATE_TRUNC('minute', nh.timestamp)
ORDER BY ns.timestamp DESC
LIMIT 1;

-- Grant select on the view
GRANT SELECT ON dashboard_realtime TO solana_app_user;

-- Log successful initialization
INSERT INTO data_validation_log (table_name, validation_type, validation_status, message, timestamp)
VALUES ('system', 'initialization', 'passed', 'Database initialization completed successfully', NOW());

-- Create a simple monitoring query
CREATE OR REPLACE FUNCTION monitor_database_health()
RETURNS TABLE(
    metric_name TEXT,
    metric_value TEXT,
    status TEXT
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        'database_size'::TEXT,
        pg_size_pretty(pg_database_size(current_database()))::TEXT,
        'info'::TEXT
    UNION ALL
    SELECT 
        'total_tables'::TEXT,
        COUNT(*)::TEXT,
        'info'::TEXT
    FROM information_schema.tables 
    WHERE table_schema = 'public'
    UNION ALL
    SELECT 
        'network_stats_count'::TEXT,
        COUNT(*)::TEXT,
        CASE WHEN COUNT(*) > 0 THEN 'healthy' ELSE 'warning' END::TEXT
    FROM network_stats
    WHERE timestamp > NOW() - INTERVAL '1 hour'
    UNION ALL
    SELECT 
        'last_data_update'::TEXT,
        COALESCE(MAX(timestamp)::TEXT, 'No data')::TEXT,
        CASE 
            WHEN MAX(timestamp) > NOW() - INTERVAL '2 minutes' THEN 'healthy'
            WHEN MAX(timestamp) > NOW() - INTERVAL '5 minutes' THEN 'warning'
            ELSE 'error'
        END::TEXT
    FROM network_stats;
END;
$$ LANGUAGE plpgsql;

GRANT EXECUTE ON FUNCTION monitor_database_health() TO solana_app_user;

-- Final log entry
INSERT INTO system_health (component, status, message, timestamp)
VALUES ('database', 'healthy', 'Database initialization and setup completed', NOW());
