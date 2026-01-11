# Vercel Deployment Guide

## 🎯 Important: What Vercel Can Deploy

**✅ Vercel CAN deploy:**
- Frontend (Next.js dashboard)

**❌ Vercel CANNOT deploy:**
- Backend (Python monitoring engine)
- The backend needs a VPS/server that runs 24/7

## 📦 Deployment Architecture

```
┌─────────────────────────────────────────┐
│  Vercel (Frontend)                      │
│  - Next.js Dashboard                    │
│  - Real-time UI                         │
│  - Connects to Supabase                 │
└─────────────────────────────────────────┘
              ↓ ↑
         (Supabase API)
              ↓ ↑
┌─────────────────────────────────────────┐
│  Supabase (Database)                    │
│  - PostgreSQL                           │
│  - Real-time subscriptions              │
│  - Authentication                       │
└─────────────────────────────────────────┘
              ↑
         (writes data)
              ↑
┌─────────────────────────────────────────┐
│  VPS/Server (Backend)                   │
│  - Python monitoring engine             │
│  - Runs 24/7                            │
│  - Scans every 30 min                   │
│  - Sends alerts                         │
└─────────────────────────────────────────┘
```

## 🚀 Deploy Frontend to Vercel

### Step 1: Prepare Frontend

The frontend is already in `frontend/` directory but needs to be at root for Vercel. You have two options:

**Option A: Deploy from subdirectory** (Recommended)
Vercel can deploy from the `frontend/` subdirectory.

**Option B: Move frontend to root**
```bash
# Not recommended - keep current structure
```

### Step 2: Deploy to Vercel

1. **Go to [vercel.com](https://vercel.com)**

2. **Import Repository**:
   - Click "Add New" → "Project"
   - Import `Mani-Nexus/Email-Dashboards`
   - Authorize GitHub access

3. **Configure Project**:
   - **Framework Preset**: Next.js
   - **Root Directory**: `frontend` ⚠️ IMPORTANT
   - **Build Command**: `npm run build`
   - **Output Directory**: `.next`
   - **Install Command**: `npm install`

4. **Environment Variables**:
   Add these in Vercel dashboard:
   ```
   NEXT_PUBLIC_SUPABASE_URL=your-supabase-url
   NEXT_PUBLIC_SUPABASE_ANON_KEY=your-supabase-anon-key
   ```

5. **Deploy**:
   - Click "Deploy"
   - Wait 2-3 minutes
   - Your dashboard will be live at `https://your-project.vercel.app`

### Step 3: Configure Vercel Settings

After first deployment:

1. **Domain** (Optional):
   - Settings → Domains
   - Add custom domain if you have one

2. **Environment Variables**:
   - Settings → Environment Variables
   - Verify Supabase credentials are set

3. **Git Integration**:
   - Auto-deploys on push to `main`
   - Preview deployments for PRs

## 🖥️ Deploy Backend (Required for Monitoring)

The Python backend **must run on a server**. Options:

### Option 1: DigitalOcean/Linode/Vultr VPS ($5-10/month)

```bash
# SSH into your VPS
ssh user@your-server-ip

# Clone repository
git clone https://github.com/Mani-Nexus/Email-Dashboards.git
cd Email-Dashboards/backend

# Install Python dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
nano .env  # Add your credentials

# Test run
python main.py --run-once

# Run as systemd service (production)
sudo nano /etc/systemd/system/email-monitor.service
```

**Systemd service file**:
```ini
[Unit]
Description=Email Health Monitoring Backend
After=network.target

[Service]
Type=simple
User=your-user
WorkingDirectory=/home/your-user/Email-Dashboards/backend
Environment="PATH=/home/your-user/.local/bin:/usr/bin"
ExecStart=/usr/bin/python3 main.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```bash
# Enable and start
sudo systemctl enable email-monitor
sudo systemctl start email-monitor
sudo systemctl status email-monitor
```

### Option 2: Railway.app (Python-friendly PaaS)

1. Go to [railway.app](https://railway.app)
2. Import GitHub repo
3. Select `backend` directory
4. Add environment variables
5. Deploy

### Option 3: Render.com (Free tier available)

1. Go to [render.com](https://render.com)
2. New → Background Worker
3. Connect GitHub repo
4. Root Directory: `backend`
5. Build Command: `pip install -r requirements.txt`
6. Start Command: `python main.py`
7. Add environment variables

## 📋 Complete Deployment Checklist

### 1. Supabase Setup
- [ ] Create Supabase project
- [ ] Run migration: `001_initial_schema.sql`
- [ ] Run migration: `002_rls_policies.sql`
- [ ] Create organization record
- [ ] Add domains and mailboxes
- [ ] Copy Supabase URL and keys

### 2. Backend Deployment
- [ ] Choose hosting (VPS/Railway/Render)
- [ ] Deploy backend code
- [ ] Configure `.env` file
- [ ] Test with `python main.py --run-once`
- [ ] Set up as background service
- [ ] Verify scans are running

### 3. Frontend Deployment (Vercel)
- [ ] Import repo to Vercel
- [ ] Set root directory to `frontend`
- [ ] Add environment variables
- [ ] Deploy
- [ ] Test dashboard access
- [ ] Verify Supabase connection

### 4. Verification
- [ ] Backend is scanning (check `scans` table)
- [ ] Events are being created
- [ ] Health scores are computed
- [ ] Alerts are being sent
- [ ] Daily reports work
- [ ] Frontend shows real-time data

## 🔧 Vercel-Specific Configuration

### vercel.json (Optional)

Create `frontend/vercel.json`:
```json
{
  "buildCommand": "npm run build",
  "devCommand": "npm run dev",
  "installCommand": "npm install",
  "framework": "nextjs",
  "outputDirectory": ".next"
}
```

### Environment Variables

Required in Vercel:
- `NEXT_PUBLIC_SUPABASE_URL`
- `NEXT_PUBLIC_SUPABASE_ANON_KEY`

### Automatic Deployments

- **Production**: Pushes to `main` → auto-deploy
- **Preview**: PRs → preview deployment
- **Rollback**: Vercel dashboard → Deployments → Rollback

## 🌐 Access Your Dashboard

After deployment:
- **Vercel URL**: `https://email-dashboards.vercel.app` (or your custom domain)
- **Backend**: Running on your VPS/Railway/Render
- **Database**: Supabase cloud

## 🔐 Security Notes

1. **Never commit** `.env` files
2. **Use Vercel Environment Variables** for secrets
3. **Enable Supabase RLS** (already configured)
4. **Use HTTPS** (Vercel provides automatically)

## 📊 Monitoring Deployment

### Check Backend Status
```bash
# On your server
sudo systemctl status email-monitor
tail -f /path/to/Email-Dashboards/backend/monitor.log
```

### Check Supabase
```sql
-- Recent scans
SELECT * FROM scans ORDER BY started_at DESC LIMIT 5;

-- Recent events
SELECT event_type, COUNT(*) 
FROM events 
WHERE timestamp > now() - interval '1 hour'
GROUP BY event_type;
```

### Check Frontend
- Visit your Vercel URL
- Check browser console for errors
- Verify data is loading

## 🆘 Troubleshooting

### Frontend not loading data
- Check Vercel environment variables
- Verify Supabase URL is correct
- Check browser console for errors

### Backend not scanning
- Check systemd service status
- Review `monitor.log`
- Verify `.env` configuration
- Test with `python main.py --run-once`

### No alerts being sent
- Check SMTP configuration in backend `.env`
- Verify `alert_recipients_list` is set
- Check `alerts` table in Supabase

## 💡 Pro Tips

1. **Use Vercel CLI** for local testing:
   ```bash
   npm i -g vercel
   cd frontend
   vercel dev
   ```

2. **Monitor Vercel deployments**:
   - Vercel dashboard shows build logs
   - Set up Slack/Discord notifications

3. **Backend monitoring**:
   - Use systemd for auto-restart
   - Set up log rotation
   - Monitor with Uptime Robot

---

**Next Steps**: 
1. Deploy frontend to Vercel (5 minutes)
2. Deploy backend to VPS/Railway (15 minutes)
3. Setup Supabase (10 minutes)
4. Start monitoring! 🚀
