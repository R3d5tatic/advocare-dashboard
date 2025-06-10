# 📧 Email Automation System

This module powers intelligent, personalized, and campaign-driven email communication for the AdvoCare dashboard. It ensures timely, relevant, and respectful outreach through AI-powered content, configurable campaigns, and response-aware tracking.

---

## 🔹 Key Modules

```
src/email_automation/
├── email_automation_pipeline.py     # Entrypoint to run campaigns and follow-ups
├── config/                          # JSON-based configurations
├── campaigns/                       # Campaign-specific templates and prompts
├── clients/                         # OpenAI and SMTP clients
├── utils/                           # Campaign logic, data management, and personalization
```

---

## 🧰 Pipeline Overview

1. **Data Collection & Management**

   * Uses scraped customer data from `customer_profiles_<MM_YYYY>.csv`
   * Loaded via `CustomerDataManager`
   * Builds and updates `customer_info.json`

2. **Campaign Execution**

   * Run campaigns: `new`, `dormant`, `level_up`
   * Eligibility based on:

     * Last order date
     * Discount tier proximity
     * Segment (new/active/dormant)
   * Templates selected and filled with:

     * Purchase history
     * Product recommendations
     * AI-generated personalization

3. **Follow-Up Automation**

   * Configurable follow-up sequences
   * Sent automatically based on campaign logic and cooldowns
   * Managed via `FollowUpExecutor`

4. **Delivery & Tracking**

   * SMTP delivery via `SMTPClient`
   * Configured through `smtp_config.json`
   * Rate-limited and test-mode ready
   * Tracks:

     * Email history
     * Campaign status
     * Responses
     * Paused/excluded customers

---

## 📊 Config Files

* `automation_config.json`: Controls campaign cooldowns, follow-up sequences, and global email limits
* `campaign_config.json`: Contact info, campaign-specific prompt templates
* `customer_responses.json`: Tracks exclusions, replies, campaign history
* `smtp_config.json`: SMTP server settings and rate limits
* `products.json`: Used for AI product recommendation personalization

---

## 🚀 Running the Pipeline

```bash
uv run -m email_automation.email_automation_pipeline --mode all --debug
```

### CLI Options:

* `--mode all|campaigns|follow-ups`
* `--campaign new|dormant|level_up`
* `--email-limit 10`
* `--production` (remove test mode)

---

## 🤜 Test Mode vs Production

* **Test Mode**: All emails are sent to your own inbox for safe review
* **Production**: Sends real emails to customers

---

## 🔹 Key Components

### `CustomerDataManager`

* Loads and updates `customer_info.json`
* Handles eligibility, cooldowns, follow-up tracking, and email history

### `CampaignExecutor`

* Filters eligible customers for a campaign
* Fills templates and generates email previews

### `FollowUpExecutor`

* Identifies customers mid-sequence
* Triggers follow-ups based on configured day delays

### `EmailTemplate`

* Loads text templates
* Fills with variables from customer data + personalization

### `OpenAIClient`

* Loads prompts and injects customer/product data
* Returns warm, human-like recommendations

### `SMTPClient`

* Sends emails via configured SMTP server
* Supports test mode, TLS, and batching with logging

### `CustomerResponseManager`

* Tracks exclusions and follow-up pauses
* Supports resuming and future scheduling

---

## 🥇 Features

* ✅ Smart Campaign Targeting (new, dormant, level-up)
* 🌐 AI-Powered Personalization (OpenAI or fallback)
* ⌛ Follow-Up Sequences with Configurable Timing
* ⚠️ Cooldown + Rate Limits
* 🌐 SMTP Test Mode for Safe Preview
* 💡 Product Recommendation Engine

---

## 🔄 Data Flow

```
Scraper → Customer Profiles CSV
      ↓
CustomerDataManager → customer_info.json
      ↓
CampaignExecutor / FollowUpExecutor
      ↓
TemplateHandler + OpenAIClient → Final Email Text
      ↓
SMTPClient → Delivery + Logging
```

---

## 🚫 Exclusion System

* Customers can be paused manually or via response
* Resume automatically or after defined duration
* System checks `customer_responses.json` before sending

---

## 💡 Next Steps

* Add A/B testing
* Add image + HTML template support
* Expand to social media campaign triggers

---

## 🚜 Back to Dashboard

Return to [AdvoCare Dashboard Main README](../../README.md)

---

## Future Enhancements
- [ ] Enhanced template personalization
- [ ] A/B testing capabilities
- [ ] Advanced analytics dashboard
- [ ] Automated campaign scheduling
- [ ] Integration with CRM systems 