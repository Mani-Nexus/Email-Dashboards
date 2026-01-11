# Email & Domain Health Monitoring Platform
## Setup & Deployment Guide

## 🚀 Quick Start

### Prerequisites

- Python 3.9+
- Supabase account
- SMTP server for alerts (Gmail, SendGrid, etc.)

### 1. Database Setup

1. **Create Supabase Project**
   - Go to [supabase.com](https://supabase.com)
   - Create a new project
   - Note your project URL and API keys

2. **Run Migrations**
   ```bash
   cd supabase/migrations
   ```
   
   In Supabase Dashboard → SQL Editor:
   - Run `001_initial_schema.sql`
   - Run `002_rls_policies.sql`

3. **Create Initial Data**
   
   In Supabase Dashboard → Table Editor:
   
   **Organizations table**:
   ```sql
   INSERT INTO organizations (name) VALUES ('Your Company');
   ```
   
   **Users table** (link to your Supabase Auth user):
   ```sql
   INSERT INTO users (id, organization_id, email, role)
   VALUES (
     'your-auth-user-id',  -- From auth.users
     'your-org-id',        -- From organizations table
     'admin@yourcompany.com',
     'admin'
   );
   ```
   
   **Domains table**:
   ```sql
   INSERT INTO domains (organization_id, domain, sending_ips, dkim_selectors)
   VALUES (
     'your-org-id',
     'yourdomain.com',
     ARRAY['1.2.3.4']::inet[],  -- Your sending IP(s)
     ARRAY['default', 'google', 'k1']::varchar[]
   );
   ```

### 2. Backend Setup

1. **Install Dependencies**
   ```bash
   cd backend
   pip install -r requirements.txt
   ```

2. **Configure Environment**
   ```bash
   cp .env.example .env
   ```
   
   Edit `.env`:
   ```env
   # Supabase
   SUPABASE_URL=https://your-project.supabase.co
   SUPABASE_KEY=your-anon-key
   SUPABASE_SERVICE_ROLE_KEY=your-service-role-key
   
   # SMTP (example: Gmail)
   SMTP_HOST=smtp.gmail.com
   SMTP_PORT=587
   SMTP_USERNAME=your-email@gmail.com
   SMTP_PASSWORD=your-app-password
   SMTP_FROM_EMAIL=monitor@yourdomain.com
   
   # Alert Recipients
   ALERT_RECIPIENTS=admin@yourdomain.com,ops@yourdomain.com
   
   # Scan Configuration
   SCAN_INTERVAL_MINUTES=30
   ```

3. **Test Single Scan**
   ```bash
   python main.py --run-once
   ```
   
   Expected output:
   ```
   Email & Domain Health Monitoring Platform
   Environment: production
   Scan interval: 30 minutes
   Running single scan cycle (--run-once mode)
   ============================================================
   Starting scan cycle at 2026-01-11T15:00:00+00:00
   ============================================================
   Found 1 active domains
   Scanning domain: yourdomain.com
     Auth scan: 3 events
     Blocklist scan: 1 IPs checked
     Stored 13 events
   Computing health scores...
   Scan completed in 2.34s
   Domains scanned: 1
   Errors: 0
   ```

4. **Run Continuous Monitoring**
   ```bash
   # Run in background
   nohup python main.py > monitor.log 2>&1 &
   
   # Or use systemd (recommended for production)
   ```

### 3. Systemd Service (Production)

Create `/etc/systemd/system/email-monitor.service`:

```ini
[Unit]
Description=Email & Domain Health Monitoring Platform
After=network.target

[Service]
Type=simple
User=your-user
WorkingDirectory=/path/to/Email Dashboards/backend
Environment="PATH=/path/to/venv/bin"
ExecStart=/path/to/venv/bin/python main.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl enable email-monitor
sudo systemctl start email-monitor
sudo systemctl status email-monitor
```

View logs:
```bash
sudo journalctl -u email-monitor -f
```

### 4. Verify Operation

1. **Check Scans Table**
   ```sql
   SELECT * FROM scans ORDER BY started_at DESC LIMIT 5;
   ```
   
   Should show completed scans.

2. **Check Events Table**
   ```sql
   SELECT event_type, severity, COUNT(*)
   FROM events
   WHERE timestamp > now() - interval '1 hour'
   GROUP BY event_type, severity;
   ```
   
   Should show AUTH_SPF_CHECK, AUTH_DKIM_CHECK, AUTH_DMARC_CHECK, BLOCKLIST_CHECK events.

3. **Check Health Scores**
   ```sql
   SELECT d.domain, d.current_health_score, d.health_trend, d.last_health_computed_at
   FROM domains d
   ORDER BY current_health_score ASC;
   ```
   
   Should show computed health scores.

4. **Check System Metrics**
   ```sql
   SELECT metric_type, COUNT(*), AVG(value)
   FROM system_metrics
   WHERE timestamp > now() - interval '24 hours'
   GROUP BY metric_type;
   ```

## 📊 What's Monitoring

### Every 30 Minutes

✅ **Domain Authentication**
- SPF record validation
- DKIM selector checking
- DMARC policy verification

✅ **Blocklist Status**
- 10 major DNS blocklists
- Per-IP checking
- Critical alerts on listings

✅ **Health Scoring**
- Domain health (0-100)
- Mailbox health (0-100)
- Trend analysis

### Stored as Events

All findings stored in `events` table:
- Flexible, event-driven architecture
- No schema changes needed for new checks
- Complete audit trail
- Recomputable health scores

## 🔧 Configuration

### Scan Interval

Change in `.env`:
```env
SCAN_INTERVAL_MINUTES=15  # Scan every 15 minutes
```

### Health Score Window

```env
HEALTH_SCORE_WINDOW_HOURS=48  # Use 48-hour window
```

### Add More Domains

```sql
INSERT INTO domains (organization_id, domain, sending_ips, dkim_selectors)
VALUES (
  'your-org-id',
  'anotherdomain.com',
  ARRAY['5.6.7.8']::inet[],
  ARRAY['default', 'k1']::varchar[]
);
```

## 📈 Monitoring the Monitor

### System Metrics

Check system health:
```sql
SELECT 
  metric_type,
  COUNT(*) as count,
  AVG(value) as avg_value,
  MAX(timestamp) as last_seen
FROM system_metrics
WHERE timestamp > now() - interval '24 hours'
GROUP BY metric_type
ORDER BY metric_type;
```

### Scan Success Rate

```sql
SELECT 
  status,
  COUNT(*),
  AVG(duration_seconds) as avg_duration
FROM scans
WHERE started_at > now() - interval '7 days'
GROUP BY status;
```

### Failed Scans

```sql
SELECT started_at, errors
FROM scans
WHERE status IN ('FAILED', 'PARTIAL_SUCCESS')
ORDER BY started_at DESC
LIMIT 10;
```

## 🚨 Troubleshooting

### No Events Generated

1. Check domain configuration:
   ```sql
   SELECT * FROM domains WHERE active = true;
   ```

2. Check scan logs:
   ```bash
   tail -f monitor.log
   ```

3. Verify DNS resolution:
   ```bash
   dig yourdomain.com TXT
   dig _dmarc.yourdomain.com TXT
   ```

### Blocklist Checks Failing

- Ensure sending IPs are configured
- Check network connectivity to blocklist services
- Some blocklists may rate-limit queries

### Health Scores Not Computing

- Ensure events are being generated
- Check `health_scores` table for errors
- Verify organization_id is set on events

## 📝 Logs

Logs written to:
- `monitor.log` (file)
- stdout (console)
- systemd journal (if using systemd)

Log level controlled by:
```env
LOG_LEVEL=INFO  # DEBUG, INFO, WARNING, ERROR
```

## 🔐 Security

- ✅ RLS policies enforce organization isolation
- ✅ Service role key used for backend (bypasses RLS)
- ✅ Credentials stored in database (consider Supabase Vault for production)
- ✅ Audit log tracks all admin actions

## 🎯 Next Steps

1. **Add Mailbox Monitoring** - IMAP scanner for bounce/warning detection
2. **Implement Alerting** - Real-time email alerts on issues
3. **Daily Reports** - Summary emails at 9 PM UTC
4. **Frontend Dashboard** - Next.js UI for visualization
5. **Additional Providers** - Zoho, Hostinger, Namecheap adapters

## 📚 Architecture

See [architecture.md](/.gemini/antigravity/brain/cda32578-9c52-43e6-a517-86e88d93bb90/architecture.md) for complete system design.

## 🤝 Support

For issues or questions, check:
- Backend logs: `monitor.log`
- Supabase logs: Dashboard → Logs
- System metrics: `system_metrics` table
