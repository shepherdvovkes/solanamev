-- Solana MEV Dashboard Database Schema
-- PostgreSQL Database Schema for storing real-time Solana blockchain data

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Network Statistics Table
CREATE TABLE network_stats (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    current_slot BIGINT NOT NULL,
    epoch BIGINT NOT NULL,
    block_time_avg DECIMAL(10,6) NOT NULL,
    tps DECIMAL(10,2) NOT NULL,
    memory_pool_size INTEGER NOT NULL DEFAULT 0,
    network_type VARCHAR(20) NOT NULL DEFAULT 'testnet',
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- Validator Statistics Table
CREATE TABLE validator_stats (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    active_validators INTEGER NOT NULL DEFAULT 0,
    delinquent_validators INTEGER NOT NULL DEFAULT 0,
    total_validators INTEGER NOT NULL DEFAULT 0,
    network_participation DECIMAL(5,2) NOT NULL DEFAULT 0.0,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- Supply Statistics Table
CREATE TABLE supply_stats (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    total_supply DECIMAL(20,9),
    circulating_supply DECIMAL(20,9),
    non_circulating_supply DECIMAL(20,9),
    inflation_rate DECIMAL(10,6),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- Network Health Table
CREATE TABLE network_health (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    uptime DECIMAL(5,2) NOT NULL DEFAULT 99.9,
    latency DECIMAL(10,2) NOT NULL DEFAULT 0.0,
    error_rate DECIMAL(5,2) NOT NULL DEFAULT 0.0,
    connection_status VARCHAR(20) NOT NULL DEFAULT 'healthy',
    last_updated TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- Blocks Table
CREATE TABLE blocks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    slot BIGINT NOT NULL UNIQUE,
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
    block_time DECIMAL(10,6),
    transaction_count INTEGER NOT NULL DEFAULT 0,
    block_height BIGINT,
    parent_slot BIGINT,
    blockhash VARCHAR(88),
    epoch BIGINT NOT NULL,
    leader VARCHAR(44),
    rewards BIGINT DEFAULT 0,
    vote_transactions INTEGER DEFAULT 0,
    failed_transactions INTEGER DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- Transactions Table
CREATE TABLE transactions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    signature VARCHAR(88) NOT NULL,
    block_slot BIGINT REFERENCES blocks(slot) ON DELETE CASCADE,
    fee BIGINT NOT NULL DEFAULT 5000,
    success BOOLEAN NOT NULL DEFAULT TRUE,
    instruction_count INTEGER DEFAULT 1,
    compute_units INTEGER DEFAULT 1000,
    priority_fee BIGINT DEFAULT 0,
    transaction_type VARCHAR(50) DEFAULT 'unknown',
    status VARCHAR(20) DEFAULT 'pending',
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- Memory Pool Table
CREATE TABLE memory_pool (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    transaction_id UUID REFERENCES transactions(id) ON DELETE CASCADE,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    priority_fee BIGINT DEFAULT 0,
    compute_units INTEGER DEFAULT 1000,
    added_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    processed_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- Accounts Table
CREATE TABLE accounts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    address VARCHAR(44) NOT NULL UNIQUE,
    lamports BIGINT NOT NULL DEFAULT 0,
    sol_balance DECIMAL(20,9) NOT NULL DEFAULT 0.0,
    owner VARCHAR(44) NOT NULL,
    executable BOOLEAN NOT NULL DEFAULT FALSE,
    rent_epoch BIGINT,
    data_size INTEGER DEFAULT 0,
    last_updated TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- Historical Data Table for Charts
CREATE TABLE historical_data (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
    tps DECIMAL(10,2) NOT NULL,
    block_time DECIMAL(10,6) NOT NULL,
    period VARCHAR(10) NOT NULL, -- '1h', '1d', '1w', '1m', '1y'
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- Data Validation Log Table
CREATE TABLE data_validation_log (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    table_name VARCHAR(50) NOT NULL,
    record_id UUID,
    validation_type VARCHAR(50) NOT NULL, -- 'insert', 'update', 'delete', 'correction'
    validation_status VARCHAR(20) NOT NULL, -- 'passed', 'failed', 'corrected'
    error_message TEXT,
    corrected_data JSONB,
    original_data JSONB,
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- System Health Monitoring Table
CREATE TABLE system_health (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    component VARCHAR(50) NOT NULL, -- 'database', 'collector', 'dashboard', 'websocket'
    status VARCHAR(20) NOT NULL, -- 'healthy', 'warning', 'error'
    message TEXT,
    metrics JSONB,
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- Create Indexes for Performance
CREATE INDEX idx_network_stats_timestamp ON network_stats(timestamp DESC);
CREATE INDEX idx_network_stats_slot ON network_stats(current_slot DESC);
CREATE INDEX idx_validator_stats_timestamp ON validator_stats(timestamp DESC);
CREATE INDEX idx_supply_stats_timestamp ON supply_stats(timestamp DESC);
CREATE INDEX idx_network_health_timestamp ON network_health(timestamp DESC);
CREATE INDEX idx_blocks_slot ON blocks(slot DESC);
CREATE INDEX idx_blocks_timestamp ON blocks(timestamp DESC);
CREATE INDEX idx_transactions_signature ON transactions(signature);
CREATE INDEX idx_transactions_block_slot ON transactions(block_slot);
CREATE INDEX idx_transactions_timestamp ON transactions(timestamp DESC);
CREATE INDEX idx_memory_pool_status ON memory_pool(status);
CREATE INDEX idx_memory_pool_added_at ON memory_pool(added_at DESC);
CREATE INDEX idx_accounts_address ON accounts(address);
CREATE INDEX idx_historical_data_timestamp ON historical_data(timestamp DESC);
CREATE INDEX idx_historical_data_period ON historical_data(period);
CREATE INDEX idx_data_validation_timestamp ON data_validation_log(timestamp DESC);
CREATE INDEX idx_system_health_component ON system_health(component);
CREATE INDEX idx_system_health_timestamp ON system_health(timestamp DESC);

-- Create Views for Common Queries
CREATE VIEW latest_network_stats AS
SELECT * FROM network_stats 
ORDER BY timestamp DESC 
LIMIT 1;

CREATE VIEW latest_validator_stats AS
SELECT * FROM validator_stats 
ORDER BY timestamp DESC 
LIMIT 1;

CREATE VIEW latest_supply_stats AS
SELECT * FROM supply_stats 
ORDER BY timestamp DESC 
LIMIT 1;

CREATE VIEW latest_network_health AS
SELECT * FROM network_health 
ORDER BY timestamp DESC 
LIMIT 1;

CREATE VIEW recent_blocks AS
SELECT * FROM blocks 
ORDER BY slot DESC 
LIMIT 20;

CREATE VIEW recent_transactions AS
SELECT * FROM transactions 
ORDER BY timestamp DESC 
LIMIT 100;

CREATE VIEW memory_pool_summary AS
SELECT 
    status,
    COUNT(*) as count,
    AVG(priority_fee) as avg_priority_fee,
    AVG(compute_units) as avg_compute_units
FROM memory_pool 
GROUP BY status;

-- Create Functions for Data Validation
CREATE OR REPLACE FUNCTION validate_network_stats()
RETURNS TRIGGER AS $$
BEGIN
    -- Validate TPS is not negative
    IF NEW.tps < 0 THEN
        INSERT INTO data_validation_log (table_name, record_id, validation_type, validation_status, error_message, original_data)
        VALUES ('network_stats', NEW.id, 'insert', 'failed', 'TPS cannot be negative', to_jsonb(NEW));
        RAISE EXCEPTION 'TPS cannot be negative: %', NEW.tps;
    END IF;
    
    -- Validate block time is reasonable (between 0.1 and 10 seconds)
    IF NEW.block_time_avg < 0.1 OR NEW.block_time_avg > 10.0 THEN
        INSERT INTO data_validation_log (table_name, record_id, validation_type, validation_status, error_message, original_data)
        VALUES ('network_stats', NEW.id, 'insert', 'failed', 'Block time out of reasonable range', to_jsonb(NEW));
        RAISE EXCEPTION 'Block time out of reasonable range: %', NEW.block_time_avg;
    END IF;
    
    -- Validate slot is not negative
    IF NEW.current_slot < 0 THEN
        INSERT INTO data_validation_log (table_name, record_id, validation_type, validation_status, error_message, original_data)
        VALUES ('network_stats', NEW.id, 'insert', 'failed', 'Current slot cannot be negative', to_jsonb(NEW));
        RAISE EXCEPTION 'Current slot cannot be negative: %', NEW.current_slot;
    END IF;
    
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION validate_transaction()
RETURNS TRIGGER AS $$
BEGIN
    -- Validate fee is not negative
    IF NEW.fee < 0 THEN
        INSERT INTO data_validation_log (table_name, record_id, validation_type, validation_status, error_message, original_data)
        VALUES ('transactions', NEW.id, 'insert', 'failed', 'Transaction fee cannot be negative', to_jsonb(NEW));
        RAISE EXCEPTION 'Transaction fee cannot be negative: %', NEW.fee;
    END IF;
    
    -- Validate compute units is positive
    IF NEW.compute_units <= 0 THEN
        INSERT INTO data_validation_log (table_name, record_id, validation_type, validation_status, error_message, original_data)
        VALUES ('transactions', NEW.id, 'insert', 'failed', 'Compute units must be positive', to_jsonb(NEW));
        RAISE EXCEPTION 'Compute units must be positive: %', NEW.compute_units;
    END IF;
    
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION validate_account()
RETURNS TRIGGER AS $$
BEGIN
    -- Validate lamports is not negative
    IF NEW.lamports < 0 THEN
        INSERT INTO data_validation_log (table_name, record_id, validation_type, validation_status, error_message, original_data)
        VALUES ('accounts', NEW.id, 'insert', 'failed', 'Lamports cannot be negative', to_jsonb(NEW));
        RAISE EXCEPTION 'Lamports cannot be negative: %', NEW.lamports;
    END IF;
    
    -- Validate SOL balance matches lamports
    IF ABS(NEW.sol_balance - (NEW.lamports / 1e9)) > 0.000001 THEN
        INSERT INTO data_validation_log (table_name, record_id, validation_type, validation_status, error_message, original_data, corrected_data)
        VALUES ('accounts', NEW.id, 'insert', 'corrected', 'SOL balance does not match lamports', to_jsonb(NEW), to_jsonb(NEW) || jsonb_build_object('sol_balance', NEW.lamports / 1e9));
        NEW.sol_balance := NEW.lamports / 1e9;
    END IF;
    
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Create Triggers for Data Validation
CREATE TRIGGER trigger_validate_network_stats
    BEFORE INSERT OR UPDATE ON network_stats
    FOR EACH ROW EXECUTE FUNCTION validate_network_stats();

CREATE TRIGGER trigger_validate_transaction
    BEFORE INSERT OR UPDATE ON transactions
    FOR EACH ROW EXECUTE FUNCTION validate_transaction();

CREATE TRIGGER trigger_validate_account
    BEFORE INSERT OR UPDATE ON accounts
    FOR EACH ROW EXECUTE FUNCTION validate_account();

-- Create Function for Data Cleanup (remove old data)
CREATE OR REPLACE FUNCTION cleanup_old_data()
RETURNS void AS $$
BEGIN
    -- Keep only last 7 days of network stats
    DELETE FROM network_stats WHERE timestamp < NOW() - INTERVAL '7 days';
    
    -- Keep only last 7 days of validator stats
    DELETE FROM validator_stats WHERE timestamp < NOW() - INTERVAL '7 days';
    
    -- Keep only last 7 days of supply stats
    DELETE FROM supply_stats WHERE timestamp < NOW() - INTERVAL '7 days';
    
    -- Keep only last 7 days of network health
    DELETE FROM network_health WHERE timestamp < NOW() - INTERVAL '7 days';
    
    -- Keep only last 3 days of blocks
    DELETE FROM blocks WHERE timestamp < NOW() - INTERVAL '3 days';
    
    -- Keep only last 3 days of transactions
    DELETE FROM transactions WHERE timestamp < NOW() - INTERVAL '3 days';
    
    -- Keep only last 1 day of memory pool data
    DELETE FROM memory_pool WHERE added_at < NOW() - INTERVAL '1 day';
    
    -- Keep only last 30 days of historical data
    DELETE FROM historical_data WHERE timestamp < NOW() - INTERVAL '30 days';
    
    -- Keep only last 30 days of validation logs
    DELETE FROM data_validation_log WHERE timestamp < NOW() - INTERVAL '30 days';
    
    -- Keep only last 7 days of system health
    DELETE FROM system_health WHERE timestamp < NOW() - INTERVAL '7 days';
    
    -- Log cleanup
    INSERT INTO system_health (component, status, message, timestamp)
    VALUES ('database', 'healthy', 'Data cleanup completed', NOW());
END;
$$ LANGUAGE plpgsql;

-- Create Function for System Health Check
CREATE OR REPLACE FUNCTION check_system_health()
RETURNS TABLE(component VARCHAR, status VARCHAR, message TEXT, last_check TIMESTAMP) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        'database'::VARCHAR as component,
        CASE 
            WHEN COUNT(*) > 0 THEN 'healthy'::VARCHAR
            ELSE 'error'::VARCHAR
        END as status,
        'Database connection and basic operations working'::TEXT as message,
        NOW() as last_check
    FROM network_stats
    WHERE timestamp > NOW() - INTERVAL '5 minutes'
    
    UNION ALL
    
    SELECT 
        'data_freshness'::VARCHAR as component,
        CASE 
            WHEN MAX(timestamp) > NOW() - INTERVAL '2 minutes' THEN 'healthy'::VARCHAR
            WHEN MAX(timestamp) > NOW() - INTERVAL '5 minutes' THEN 'warning'::VARCHAR
            ELSE 'error'::VARCHAR
        END as status,
        'Latest data timestamp: ' || COALESCE(MAX(timestamp)::TEXT, 'No data')::TEXT as message,
        NOW() as last_check
    FROM network_stats;
END;
$$ LANGUAGE plpgsql;

-- Insert initial system health record
INSERT INTO system_health (component, status, message, timestamp)
VALUES ('database', 'healthy', 'Database initialized successfully', NOW());

-- Create a scheduled job function (requires pg_cron extension)
-- This would be set up separately in production
COMMENT ON FUNCTION cleanup_old_data() IS 'Function to clean up old data. Should be called daily via cron job.';
COMMENT ON FUNCTION check_system_health() IS 'Function to check overall system health status.';
