# 📊 AdvoCare Automation Dashboard

This Streamlit-powered dashboard helps AdvoCare distributors automate customer engagement across email and social media while scraping fresh data from their back office portal.

---

## 🧠 Core Modules

This app is built from three automation pipelines:

### 1. [📧 Email Automation](src/email_automation/README.md)

Generate and send campaign-based, personalized emails for new, dormant, and active customers — powered by OpenAI personalization, SMTP delivery, and customer history.

### 2. [🎥 Social Media Automation](src/social_media_automation/README.md)

Build short-form video scripts and caption content using AI prompts, product metadata, and user-defined campaigns. Exports to platforms like Instagram, YouTube, and TikTok.

### 3. [🕷️ Data Scraper](src/scraper/README.md)

Fully automated headless browser scraping of AdvoCare reports, orders, and customer histories. Output CSVs are the foundation for email and social workflows.

---

## 🖥️ Streamlit Pages

All Streamlit views live under `pages/` and are auto-registered by Streamlit.

| Page              | Description                                                |
| ----------------- | ---------------------------------------------------------- |
| `home.py`         | High-level customer metrics and segmentation dashboard     |
| `email.py`        | Run, preview, and send email campaigns and follow-ups      |
| `social_media.py` | Build and manage AI-generated social media scripts         |
| `scraping.py`     | Trigger scraping pipeline, load credentials, and view logs |
| `products.py`     | Manage product catalog used in email and video campaigns   |

---

## 🔧 Configuration and State

* All persistent state is managed with `.env`, `customer_info.json`, and campaign/script JSONs
* Runtime state is controlled using Streamlit `session_state`

### `.env` Variables

```env
ADVOCARE_USERNAME=...
PROXY_HOST=...
SCRAPER_HEADLESS=true
SCRAPER_DEBUG=false
```

These are automatically saved/loaded using `env_state_manager.py`.

---

## 🚀 Getting Started

```bash
# From root directory
uv venv
uv pip install -r requirements.txt

streamlit run app.py
```

---

## 📦 Outputs

All generated data is saved under `data/`:

* `customer_profiles_<MM_YYYY>.csv` — enriched output from scraper + segmentation
* `customer_info.json` — dynamic state file for email eligibility and tracking
* `products.json` — editable product catalog for campaigns
* `campaigns.json` — social media campaign definitions and script logs

---

## 📁 Developer Shortcuts

```bash
# Run full scraping pipeline
uv run -m scraper.scraper_pipeline

# Run email automation in test mode
uv run -m email_automation.email_automation_pipeline --mode all --debug
```

---

## 🧭 Module Docs

* [📧 Email Automation](src/email_automation/README.md)
* [🎥 Social Media Automation](src/social_media_automation/README.md)
* [🕷️ Scraper Pipeline](src/scraper/README.md)

---

## 🪪 License

MIT License — see [LICENSE](LICENSE.md)
