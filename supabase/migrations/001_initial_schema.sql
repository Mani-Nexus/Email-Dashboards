-- ============================================
-- Email & Domain Health Monitoring Platform
-- Supabase Database Schema
-- ============================================

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_cron";

-- ============================================
-- ORGANIZATIONS
-- ============================================
CREATE TABLE organizations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now(),
    active BOOLEAN DEFAULT true,
    settings JSONB DEFAULT '{}'::jsonb
);

-- ============================================
-- USERS
-- ============================================
CREATE TABLE users (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    organization_id UUID REFERENCES organizations(id),
    email VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL CHECK (role IN ('admin', 'viewer')),
    created_at TIMESTAMPTZ DEFAULT now(),
    last_login_at TIMESTAMPTZ
);

CREATE INDEX idx_users_org ON users(organization_id);
CREATE INDEX idx_users_role ON users(role);

-- ============================================
-- DOMAINS
-- ============================================
CREATE TABLE domains (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
    domain VARCHAR(255) NOT NULL,
    active BOOLEAN DEFAULT true,
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now(),
    
    -- Sending IPs for this domain
    sending_ips INET[] DEFAULT ARRAY[]::INET[],
    
    -- DKIM selectors to check
    dkim_selectors VARCHAR(100)[] DEFAULT ARRAY['default', 'google', 'k1']::VARCHAR[],
    
    -- Metadata (extensible)
    metadata JSONB DEFAULT '{}'::jsonb,
    
    -- Current health (cached, computed)
    current_health_score INTEGER CHECK (current_health_score >= 0 AND current_health_score <= 100),
    last_health_computed_at TIMESTAMPTZ,
    health_trend VARCHAR(20), -- 'IMPROVING', 'STABLE', 'DEGRADING'
    
    UNIQUE(organization_id, domain)
);

CREATE INDEX idx_domains_org ON domains(organization_id);
CREATE INDEX idx_domains_active ON domains(active);
CREATE INDEX idx_domains_health ON domains(current_health_score);

-- ============================================
-- MAILBOXES
-- ============================================
CREATE TABLE mailboxes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    domain_id UUID REFERENCES domains(id) ON DELETE CASCADE,
    organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
    
    email VARCHAR(255) NOT NULL,
    provider VARCHAR(50) NOT NULL, -- 'gmail', 'outlook', 'zoho', 'hostinger', 'namecheap', 'generic'
    active BOOLEAN DEFAULT true,
    
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now(),
    
    -- Encrypted credentials (store in Supabase Vault or encrypted JSONB)
    credentials JSONB, -- Encrypted
    
    -- Connection settings
    imap_host VARCHAR(255),
    imap_port INTEGER DEFAULT 993,
    imap_use_ssl BOOLEAN DEFAULT true,
    
    -- Metadata
    metadata JSONB DEFAULT '{}'::jsonb,
    
    -- Current health (cached, computed)
    current_health_score INTEGER CHECK (current_health_score >= 0 AND current_health_score <= 100),
    last_health_computed_at TIMESTAMPTZ,
    health_trend VARCHAR(20),
    
    -- Last successful scan
    last_scanned_at TIMESTAMPTZ,
    last_scan_status VARCHAR(50), -- 'SUCCESS', 'FAILED', 'PARTIAL'
    
    UNIQUE(organization_id, email)
);

CREATE INDEX idx_mailboxes_domain ON mailboxes(domain_id);
CREATE INDEX idx_mailboxes_org ON mailboxes(organization_id);
CREATE INDEX idx_mailboxes_active ON mailboxes(active);
CREATE INDEX idx_mailboxes_provider ON mailboxes(provider);
CREATE INDEX idx_mailboxes_health ON mailboxes(current_health_score);

-- ============================================
-- SCANS
-- ============================================
CREATE TABLE scans (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    started_at TIMESTAMPTZ DEFAULT now(),
    completed_at TIMESTAMPTZ,
    status VARCHAR(20) NOT NULL CHECK (status IN ('RUNNING', 'COMPLETED', 'PARTIAL_SUCCESS', 'FAILED')),
    
    -- Scan statistics
    duration_seconds NUMERIC(10, 2),
    domains_scanned INTEGER DEFAULT 0,
    mailboxes_scanned INTEGER DEFAULT 0,
    events_generated INTEGER DEFAULT 0,
    
    -- Errors (if any)
    errors JSONB DEFAULT '[]'::jsonb
);

CREATE INDEX idx_scans_status ON scans(status);
CREATE INDEX idx_scans_started ON scans(started_at DESC);

-- ============================================
-- EVENTS (Core of the system)
-- ============================================
CREATE TABLE events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_type VARCHAR(100) NOT NULL,
    timestamp TIMESTAMPTZ DEFAULT now(),
    
    -- Relationships
    organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
    domain_id UUID REFERENCES domains(id) ON DELETE CASCADE,
    mailbox_id UUID REFERENCES mailboxes(id) ON DELETE CASCADE,
    
    -- Event data (flexible JSON)
    data JSONB NOT NULL,
    
    -- Severity classification
    severity VARCHAR(20) NOT NULL CHECK (severity IN ('INFO', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
    
    -- Scan context
    scan_id UUID REFERENCES scans(id) ON DELETE SET NULL,
    
    -- Deduplication fingerprint
    fingerprint VARCHAR(64), -- SHA256 hash of (type + entity + key data)
    
    -- Lifecycle state
    state VARCHAR(20) DEFAULT 'NEW' CHECK (state IN ('NEW', 'ONGOING', 'RESOLVED')),
    first_seen_at TIMESTAMPTZ DEFAULT now(),
    last_seen_at TIMESTAMPTZ DEFAULT now(),
    resolved_at TIMESTAMPTZ,
    
    -- Incident linkage
    incident_id UUID REFERENCES incidents(id) ON DELETE SET NULL
);

CREATE INDEX idx_events_type ON events(event_type);
CREATE INDEX idx_events_timestamp ON events(timestamp DESC);
CREATE INDEX idx_events_org ON events(organization_id, timestamp DESC);
CREATE INDEX idx_events_domain ON events(domain_id, timestamp DESC);
CREATE INDEX idx_events_mailbox ON events(mailbox_id, timestamp DESC);
CREATE INDEX idx_events_severity ON events(severity);
CREATE INDEX idx_events_scan ON events(scan_id);
CREATE INDEX idx_events_state ON events(state);
CREATE INDEX idx_events_fingerprint ON events(fingerprint);
CREATE INDEX idx_events_incident ON events(incident_id);

-- ============================================
-- INCIDENTS
-- ============================================
CREATE TABLE incidents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now(),
    
    -- Incident details
    incident_type VARCHAR(100) NOT NULL,
    severity VARCHAR(20) NOT NULL CHECK (severity IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
    title TEXT NOT NULL,
    description TEXT,
    
    -- Related entities
    organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
    domain_id UUID REFERENCES domains(id) ON DELETE CASCADE,
    mailbox_id UUID REFERENCES mailboxes(id) ON DELETE CASCADE,
    
    -- State machine
    state VARCHAR(20) NOT NULL DEFAULT 'OPEN' CHECK (state IN ('OPEN', 'ACKNOWLEDGED', 'RESOLVED', 'SUPPRESSED')),
    
    -- Lifecycle timestamps
    acknowledged_at TIMESTAMPTZ,
    acknowledged_by UUID REFERENCES users(id),
    resolved_at TIMESTAMPTZ,
    resolved_by UUID REFERENCES users(id),
    
    -- Auto-resolution
    auto_resolved BOOLEAN DEFAULT false,
    
    -- Alert tracking
    alert_sent BOOLEAN DEFAULT false,
    alert_sent_at TIMESTAMPTZ,
    
    -- Suppression (maintenance windows)
    suppressed BOOLEAN DEFAULT false,
    suppressed_until TIMESTAMPTZ,
    suppressed_reason TEXT
);

CREATE INDEX idx_incidents_created ON incidents(created_at DESC);
CREATE INDEX idx_incidents_org ON incidents(organization_id);
CREATE INDEX idx_incidents_domain ON incidents(domain_id);
CREATE INDEX idx_incidents_mailbox ON incidents(mailbox_id);
CREATE INDEX idx_incidents_state ON incidents(state);
CREATE INDEX idx_incidents_severity ON incidents(severity);

-- ============================================
-- HEALTH_SCORES
-- ============================================
CREATE TABLE health_scores (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    computed_at TIMESTAMPTZ DEFAULT now(),
    
    -- Target
    organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
    domain_id UUID REFERENCES domains(id) ON DELETE CASCADE,
    mailbox_id UUID REFERENCES mailboxes(id) ON DELETE CASCADE,
    
    -- Scores
    score INTEGER NOT NULL CHECK (score >= 0 AND score <= 100),
    
    -- Score breakdown (for transparency)
    breakdown JSONB NOT NULL,
    
    -- Confidence (based on data volume)
    confidence VARCHAR(20) NOT NULL CHECK (confidence IN ('LOW', 'MEDIUM', 'HIGH')),
    
    CHECK (
        (domain_id IS NOT NULL AND mailbox_id IS NULL) OR
        (domain_id IS NULL AND mailbox_id IS NOT NULL)
    )
);

CREATE INDEX idx_health_org ON health_scores(organization_id, computed_at DESC);
CREATE INDEX idx_health_domain ON health_scores(domain_id, computed_at DESC);
CREATE INDEX idx_health_mailbox ON health_scores(mailbox_id, computed_at DESC);

-- ============================================
-- ALERTS
-- ============================================
CREATE TABLE alerts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at TIMESTAMPTZ DEFAULT now(),
    
    -- Alert details
    alert_type VARCHAR(100) NOT NULL,
    severity VARCHAR(20) NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    
    -- Related entities
    organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
    incident_id UUID REFERENCES incidents(id) ON DELETE CASCADE,
    
    -- Delivery status
    sent BOOLEAN DEFAULT false,
    sent_at TIMESTAMPTZ,
    recipients TEXT[],
    smtp_message_id TEXT,
    delivery_error TEXT
);

CREATE INDEX idx_alerts_created ON alerts(created_at DESC);
CREATE INDEX idx_alerts_org ON alerts(organization_id);
CREATE INDEX idx_alerts_incident ON alerts(incident_id);
CREATE INDEX idx_alerts_sent ON alerts(sent);

-- ============================================
-- DAILY_REPORTS
-- ============================================
CREATE TABLE daily_reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
    
    report_date DATE NOT NULL,
    generated_at TIMESTAMPTZ DEFAULT now(),
    
    -- Report content
    content JSONB NOT NULL,
    html_body TEXT,
    
    -- Delivery
    sent BOOLEAN DEFAULT false,
    sent_at TIMESTAMPTZ,
    recipients TEXT[],
    smtp_message_id TEXT,
    delivery_error TEXT,
    
    UNIQUE(organization_id, report_date)
);

CREATE INDEX idx_daily_reports_org ON daily_reports(organization_id);
CREATE INDEX idx_daily_reports_date ON daily_reports(report_date DESC);

-- ============================================
-- CONFIGURATION
-- ============================================
CREATE TABLE configuration (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
    
    key VARCHAR(100) NOT NULL,
    value JSONB NOT NULL,
    
    updated_at TIMESTAMPTZ DEFAULT now(),
    updated_by UUID REFERENCES users(id),
    
    -- Config metadata
    description TEXT,
    config_type VARCHAR(50), -- 'THRESHOLD', 'SCHEDULE', 'PROVIDER', 'ALERT'
    
    UNIQUE(organization_id, key)
);

CREATE INDEX idx_config_org ON configuration(organization_id);
CREATE INDEX idx_config_type ON configuration(config_type);

-- ============================================
-- SYSTEM_METRICS
-- ============================================
CREATE TABLE system_metrics (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    timestamp TIMESTAMPTZ DEFAULT now(),
    
    metric_type VARCHAR(100) NOT NULL,
    metric_name VARCHAR(100),
    value NUMERIC,
    
    -- Metric data
    data JSONB DEFAULT '{}'::jsonb
);

CREATE INDEX idx_metrics_timestamp ON system_metrics(timestamp DESC);
CREATE INDEX idx_metrics_type ON system_metrics(metric_type);

-- ============================================
-- AUDIT_LOG
-- ============================================
CREATE TABLE audit_log (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    timestamp TIMESTAMPTZ DEFAULT now(),
    
    -- Actor
    user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    user_email VARCHAR(255),
    
    -- Action
    action VARCHAR(100) NOT NULL,
    resource_type VARCHAR(50),
    resource_id UUID,
    
    -- Details
    details JSONB DEFAULT '{}'::jsonb,
    
    -- Request context
    ip_address INET,
    user_agent TEXT
);

CREATE INDEX idx_audit_timestamp ON audit_log(timestamp DESC);
CREATE INDEX idx_audit_user ON audit_log(user_id);
CREATE INDEX idx_audit_action ON audit_log(action);
CREATE INDEX idx_audit_resource ON audit_log(resource_type, resource_id);

-- ============================================
-- MAINTENANCE_WINDOWS
-- ============================================
CREATE TABLE maintenance_windows (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
    
    -- Scope
    domain_id UUID REFERENCES domains(id) ON DELETE CASCADE,
    mailbox_id UUID REFERENCES mailboxes(id) ON DELETE CASCADE,
    
    -- Window
    start_time TIMESTAMPTZ NOT NULL,
    end_time TIMESTAMPTZ NOT NULL,
    
    -- Details
    reason TEXT,
    suppress_alerts BOOLEAN DEFAULT true,
    suppress_health_degradation BOOLEAN DEFAULT true,
    
    created_by UUID REFERENCES users(id),
    created_at TIMESTAMPTZ DEFAULT now(),
    
    CHECK (end_time > start_time)
);

CREATE INDEX idx_maintenance_org ON maintenance_windows(organization_id);
CREATE INDEX idx_maintenance_time ON maintenance_windows(start_time, end_time);
