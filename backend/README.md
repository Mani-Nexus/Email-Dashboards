# Email & Domain Health Monitoring Platform - Backend

## Quick Start

### 1. Install Dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env with your Supabase and SMTP credentials
```

### 3. Setup Supabase Database

```bash
# Apply migrations in Supabase dashboard or via CLI
cd ../supabase/migrations
# Run 001_initial_schema.sql
# Run 002_rls_policies.sql
```

### 4. Add Test Data

In Supabase, add:
- An organization
- A user linked to that organization
- A domain with sending IPs
- (Optional) Mailboxes for monitoring

### 5. Run Scanner

```bash
# Run single scan cycle (testing)
python main.py --run-once

# Run continuous monitoring
python main.py
```

## Architecture

```
backend/
├── main.py                 # Entry point
├── config.py              # Configuration
├── requirements.txt       # Dependencies
├── adapters/              # Provider adapters
│   ├── base.py
│   ├── gmail.py
│   ├── outlook.py
│   └── generic.py
├── scanners/              # Scan modules
│   ├── auth_scanner.py    # SPF/DKIM/DMARC
│   └── blocklist_scanner.py
├── engines/               # Processing engines
│   └── health_engine.py   # Health scoring
└── utils/                 # Utilities
    ├── db.py             # Database client
    ├── timezone.py       # Time handling
    └── metrics.py        # Self-monitoring
```

## Features Implemented

✅ DNS Authentication Scanning (SPF/DKIM/DMARC)  
✅ Blocklist Monitoring (10 major lists)  
✅ Health Score Computation  
✅ Provider Adapters (Gmail, Outlook, Generic)  
✅ Event-Driven Architecture  
✅ Self-Monitoring Metrics  
✅ Timezone Handling (UTC canonical)  

## Next Steps

- [ ] IMAP Scanner (mailbox monitoring)
- [ ] Bounce Analyzer
- [ ] Alert Engine
- [ ] Daily Report Generator
- [ ] Frontend Application

## Logs

Logs are written to:
- Console (stdout)
- `monitor.log` file

## Configuration

Key environment variables:
- `SUPABASE_URL`, `SUPABASE_KEY` - Database connection
- `SMTP_*` - Email delivery for alerts
- `SCAN_INTERVAL_MINUTES` - Scan frequency (default: 30)
- `HEALTH_SCORE_WINDOW_HOURS` - Metrics window (default: 24)
