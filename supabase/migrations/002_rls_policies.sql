-- ============================================
-- Row Level Security (RLS) Policies
-- ============================================

-- Enable RLS on all tables
ALTER TABLE organizations ENABLE ROW LEVEL SECURITY;
ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE domains ENABLE ROW LEVEL SECURITY;
ALTER TABLE mailboxes ENABLE ROW LEVEL SECURITY;
ALTER TABLE events ENABLE ROW LEVEL SECURITY;
ALTER TABLE incidents ENABLE ROW LEVEL SECURITY;
ALTER TABLE health_scores ENABLE ROW LEVEL SECURITY;
ALTER TABLE alerts ENABLE ROW LEVEL SECURITY;
ALTER TABLE daily_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE configuration ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY;
ALTER TABLE maintenance_windows ENABLE ROW LEVEL SECURITY;

-- ============================================
-- Helper Functions
-- ============================================

-- Get user's organization
CREATE OR REPLACE FUNCTION get_user_organization_id()
RETURNS UUID AS $$
    SELECT organization_id FROM users WHERE id = auth.uid();
$$ LANGUAGE SQL SECURITY DEFINER;

-- Check if user is admin
CREATE OR REPLACE FUNCTION is_admin()
RETURNS BOOLEAN AS $$
    SELECT role = 'admin' FROM users WHERE id = auth.uid();
$$ LANGUAGE SQL SECURITY DEFINER;

-- ============================================
-- RLS Policies
-- ============================================

-- Organizations: Users can only see their own organization
CREATE POLICY "Users can view own organization"
    ON organizations FOR SELECT
    USING (id = get_user_organization_id());

-- Users: Can view users in same organization
CREATE POLICY "Users can view same org users"
    ON users FOR SELECT
    USING (organization_id = get_user_organization_id());

-- Domains: Organization-scoped
CREATE POLICY "Users can view own org domains"
    ON domains FOR SELECT
    USING (organization_id = get_user_organization_id());

CREATE POLICY "Admins can manage domains"
    ON domains FOR ALL
    USING (organization_id = get_user_organization_id() AND is_admin());

-- Mailboxes: Organization-scoped
CREATE POLICY "Users can view own org mailboxes"
    ON mailboxes FOR SELECT
    USING (organization_id = get_user_organization_id());

CREATE POLICY "Admins can manage mailboxes"
    ON mailboxes FOR ALL
    USING (organization_id = get_user_organization_id() AND is_admin());

-- Events: Organization-scoped
CREATE POLICY "Users can view own org events"
    ON events FOR SELECT
    USING (organization_id = get_user_organization_id());

-- Incidents: Organization-scoped
CREATE POLICY "Users can view own org incidents"
    ON incidents FOR SELECT
    USING (organization_id = get_user_organization_id());

CREATE POLICY "Admins can manage incidents"
    ON incidents FOR ALL
    USING (organization_id = get_user_organization_id() AND is_admin());

-- Health Scores: Organization-scoped
CREATE POLICY "Users can view own org health scores"
    ON health_scores FOR SELECT
    USING (organization_id = get_user_organization_id());

-- Alerts: Organization-scoped
CREATE POLICY "Users can view own org alerts"
    ON alerts FOR SELECT
    USING (organization_id = get_user_organization_id());

-- Daily Reports: Organization-scoped
CREATE POLICY "Users can view own org reports"
    ON daily_reports FOR SELECT
    USING (organization_id = get_user_organization_id());

-- Configuration: Organization-scoped
CREATE POLICY "Users can view own org config"
    ON configuration FOR SELECT
    USING (organization_id = get_user_organization_id());

CREATE POLICY "Admins can manage config"
    ON configuration FOR ALL
    USING (organization_id = get_user_organization_id() AND is_admin());

-- Audit Log: Read-only for admins
CREATE POLICY "Admins can view audit log"
    ON audit_log FOR SELECT
    USING (is_admin());

-- Maintenance Windows: Organization-scoped
CREATE POLICY "Users can view own org maintenance"
    ON maintenance_windows FOR SELECT
    USING (organization_id = get_user_organization_id());

CREATE POLICY "Admins can manage maintenance"
    ON maintenance_windows FOR ALL
    USING (organization_id = get_user_organization_id() AND is_admin());
