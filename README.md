# Email & Domain Health Monitoring Platform

A comprehensive 24/7 monitoring system for email infrastructure health, preventing reputation damage and silent provider blocks.

## 🎯 Overview

This platform monitors:
- **Domain Authentication** (SPF, DKIM, DMARC)
- **IP Blocklists** (10 major lists)
- **Mailbox Health** (IMAP monitoring)
- **Bounce/NDR Detection**
- **Provider Warnings**
- **Health Scores** (0-100 with trends)

## 📦 Project Structure

```
Email Dashboards/
├── backend/          # Python monitoring engine (35+ files)
├── frontend/         # Next.js dashboard
├── supabase/         # Database migrations
├── docs/             # Documentation
├── README.md         # This file
└── SETUP.md          # Deployment guide
```

## 🚀 Quick Start

### Backend (Monitoring Engine)

```bash
cd backend
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your credentials
python main.py --run-once  # Test run
python main.py             # Continuous monitoring
```

### Frontend (Dashboard)

```bash
cd frontend
npm install
# Create .env.local with Supabase credentials (see ENV_TEMPLATE.md)
npm run dev
```

### Database (Supabase)

1. Create Supabase project
2. Run migrations in `supabase/migrations/`
3. Add initial organization, domains, and mailboxes

See [SETUP.md](SETUP.md) for detailed instructions.

## ✅ Features

### Monitoring (Backend)
- ✅ Automated scans every 30 minutes
- ✅ Domain authentication validation
- ✅ Blocklist monitoring (10 lists)
- ✅ Mailbox health via IMAP
- ✅ Bounce/NDR classification
- ✅ Provider warning detection
- ✅ Health scoring with trends
- ✅ Real-time email alerts
- ✅ Daily summary reports (9 PM UTC)

### Dashboard (Frontend)
- ✅ Real-time health overview
- ✅ Domain management
- ✅ Mailbox monitoring
- ✅ Incident tracking
- ✅ Event timeline
- ✅ Health visualizations

### Enterprise
- ✅ Multi-tenancy (organization isolation)
- ✅ Role-based access (admin/viewer)
- ✅ Event-driven architecture
- ✅ Auto-resolution
- ✅ Self-monitoring
- ✅ Audit logging

## 🔧 Tech Stack

**Backend:**
- Python 3.9+
- Supabase (PostgreSQL)
- DNS resolution
- IMAP (read-only)
- SMTP (alerts)

**Frontend:**
- Next.js 14
- TypeScript
- Tailwind CSS
- Supabase Auth

## 📊 What Gets Monitored

Every 30 minutes:
- SPF/DKIM/DMARC records
- IP blocklist status
- Mailbox connectivity
- Bounce messages
- Provider warnings
- Spam folder drift

Results stored as events → incidents → alerts

## 🚨 Alerting

**Real-time alerts** for:
- Blocklist listings (CRITICAL)
- Auth failures (HIGH)
- Provider warnings (HIGH)
- Reputation blocks (CRITICAL)
- Connection failures (MEDIUM)

**Daily reports** at 9 PM UTC with:
- System overview
- Domains at risk
- New incidents
- Key metrics

## 📝 Documentation

- [SETUP.md](SETUP.md) - Deployment guide
- [backend/README.md](backend/README.md) - Backend docs
- [frontend/README.md](frontend/README.md) - Frontend docs
- [Architecture](/.gemini/antigravity/brain/cda32578-9c52-43e6-a517-86e88d93bb90/architecture.md) - System design
- [Walkthrough](/.gemini/antigravity/brain/cda32578-9c52-43e6-a517-86e88d93bb90/walkthrough.md) - Build overview

## 🔐 Security

- RLS policies (organization isolation)
- Encrypted credentials
- Audit logging
- Role-based access
- Service role for backend

## 📈 Monitoring the Monitor

System self-monitors:
- Scan duration
- Success/failure rates
- Alert delivery
- System health

Check `system_metrics` table for details.

## 🤝 Contributing

This is a production monitoring system. Test thoroughly before deploying.

## 📄 License

Proprietary - Internal use only
