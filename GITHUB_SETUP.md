# GitHub Setup Guide

## Initial Setup

### 1. Initialize Git Repository

```bash
cd "/Users/dileepkumarveldi/Downloads/Email Dashboards"
git init
git add .
git commit -m "Initial commit: Email & Domain Health Monitoring Platform

- Complete Python backend (35+ files)
- Supabase database schema (14 tables)
- Next.js frontend setup
- Comprehensive documentation"
```

### 2. Create GitHub Repository

1. Go to [GitHub](https://github.com)
2. Click "New repository"
3. Name: `email-health-monitoring` (or your preferred name)
4. Description: "24/7 Email & Domain Health Monitoring Platform"
5. **Keep it Private** (contains sensitive monitoring logic)
6. **Do NOT** initialize with README (we already have one)
7. Click "Create repository"

### 3. Connect and Push

```bash
# Add remote (replace with your GitHub username/org)
git remote add origin https://github.com/YOUR_USERNAME/email-health-monitoring.git

# Push to GitHub
git branch -M main
git push -u origin main
```

## 🔐 Security Checklist

Before pushing, ensure:

- ✅ `.gitignore` is in place
- ✅ No `.env` files are committed
- ✅ No credentials in code
- ✅ `backend/.env` is gitignored
- ✅ `frontend/.env.local` is gitignored

## 📝 Repository Settings

### Recommended Settings

1. **Branch Protection** (Settings → Branches):
   - Protect `main` branch
   - Require pull request reviews
   - Require status checks

2. **Secrets** (Settings → Secrets and variables → Actions):
   Add for CI/CD:
   - `SUPABASE_URL`
   - `SUPABASE_SERVICE_ROLE_KEY`
   - `SMTP_PASSWORD`

3. **Collaborators** (Settings → Collaborators):
   - Add team members
   - Set appropriate permissions

## 🚀 Deployment

### Backend Deployment

**Option 1: VPS/Server**
```bash
git clone https://github.com/YOUR_USERNAME/email-health-monitoring.git
cd email-health-monitoring/backend
pip install -r requirements.txt
cp .env.example .env
# Edit .env
python main.py
```

**Option 2: Docker** (create Dockerfile if needed)

### Frontend Deployment

**Vercel** (Recommended):
1. Import repository in Vercel
2. Set environment variables
3. Deploy

**Netlify**:
1. Connect repository
2. Build command: `cd frontend && npm run build`
3. Publish directory: `frontend/.next`

## 📦 Project Structure on GitHub

```
email-health-monitoring/
├── .github/              # GitHub workflows (optional)
├── backend/              # Python monitoring engine
├── frontend/             # Next.js dashboard
├── supabase/             # Database migrations
├── docs/                 # Additional documentation
├── .gitignore
├── README.md
└── SETUP.md
```

## 🔄 Workflow

### Making Changes

```bash
# Create feature branch
git checkout -b feature/your-feature

# Make changes
git add .
git commit -m "Description of changes"

# Push branch
git push origin feature/your-feature

# Create Pull Request on GitHub
```

### Keeping Updated

```bash
git pull origin main
```

## 📊 GitHub Actions (Optional)

Create `.github/workflows/test.yml` for automated testing:

```yaml
name: Test Backend

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-python@v4
        with:
          python-version: '3.9'
      - run: |
          cd backend
          pip install -r requirements.txt
          # Add tests here
```

## 🏷️ Tagging Releases

```bash
# Create version tag
git tag -a v1.0.0 -m "Initial release"
git push origin v1.0.0
```

## 📝 Commit Message Convention

Use conventional commits:
- `feat:` New feature
- `fix:` Bug fix
- `docs:` Documentation
- `refactor:` Code refactoring
- `test:` Tests
- `chore:` Maintenance

Example:
```bash
git commit -m "feat: add DMARC report parser"
git commit -m "fix: resolve IMAP connection timeout"
git commit -m "docs: update setup guide"
```

## 🔍 .gitignore Highlights

Already configured to ignore:
- `.env` and `.env.local` files
- Python cache (`__pycache__/`)
- Node modules
- Build outputs
- Logs
- IDE files

## ⚠️ Important Notes

1. **Never commit**:
   - `.env` files
   - Credentials
   - API keys
   - Passwords

2. **Always review** before pushing:
   ```bash
   git status
   git diff
   ```

3. **Use environment variables** for all secrets

4. **Keep repository private** if it contains:
   - Business logic
   - Internal monitoring rules
   - Organization-specific configurations

## 🤝 Collaboration

### For Team Members

1. Clone repository:
   ```bash
   git clone https://github.com/YOUR_USERNAME/email-health-monitoring.git
   ```

2. Create `.env` files (not in repo):
   - `backend/.env` (from `.env.example`)
   - `frontend/.env.local` (from `ENV_TEMPLATE.md`)

3. Install dependencies:
   ```bash
   # Backend
   cd backend && pip install -r requirements.txt
   
   # Frontend
   cd frontend && npm install
   ```

4. Start developing!

## 📞 Support

For issues:
1. Check existing issues on GitHub
2. Create new issue with template
3. Tag appropriately (bug, feature, documentation)

---

**Ready to push to GitHub!** Follow steps 1-3 above.
