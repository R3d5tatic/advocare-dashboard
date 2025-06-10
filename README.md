# AdvoCare Dashboard

A comprehensive automation dashboard for managing customer communications and marketing campaigns.

## Email Automation System

The email automation system is designed to intelligently manage customer communications through a sophisticated pipeline that ensures timely, relevant, and non-spammy interactions.

### Pipeline Overview

1. **Data Collection & Processing**
   - Scraper collects latest customer data from AdvoCare system
   - Customer data is processed and stored in `customer_info.json`
   - Data includes purchase history, customer type, discount levels, and communication history

2. **Customer Data Management**
   - `CustomerDataManager` maintains and updates customer records
   - Tracks email history, follow-up sequences, and campaign eligibility
   - Updates customer segments and purchase metrics
   - Prevents email fatigue through cooldown periods and campaign prioritization

3. **Campaign Management**
   - Three main campaign types:
     - **New Customer**: Welcome sequence for first-time customers
     - **Dormant**: Re-engagement for inactive customers
     - **Level Up**: Encouragement for customers close to next discount tier
   - Each campaign has configurable:
     - Cooldown periods
     - Follow-up sequences
     - Eligibility criteria

4. **Email Generation & Personalization**
   - Templates are dynamically selected based on customer data
   - AI-powered personalization using customer purchase history
   - Smart content selection based on customer preferences
   - Follow-up sequences with increasing urgency

5. **Delivery & Tracking**
   - Test mode available for safe testing
   - SMTP integration for reliable delivery
   - Comprehensive tracking of:
     - Email history
     - Campaign participation
     - Follow-up sequence progress
     - Customer responses

### Key Features

- **Smart Eligibility**: Customers are only included in campaigns they qualify for
- **Anti-Spam Protection**: Built-in cooldown periods and campaign prioritization
- **Follow-up Sequences**: Automated follow-ups with increasing urgency
- **Test Mode**: Safe testing environment before production deployment
- **Data-Driven**: All decisions based on customer purchase history and behavior

### Configuration

The system is configured through `automation_config.json` which controls:
- Campaign parameters
- Cooldown periods
- Follow-up sequences
- Email templates
- Delivery settings

### Usage

1. **Setup**
   ```bash
   # Install dependencies
   pip install -r requirements.txt
   
   # Configure settings
   cp .env.example .env
   # Edit .env with your settings
   ```

2. **Running Campaigns**
   - Use the Streamlit dashboard (`streamlit run app.py`)
   - Select campaign type
   - Choose test/production mode
   - Monitor results in real-time

3. **Monitoring**
   - Track campaign performance
   - Monitor customer engagement
   - Review email history
   - Analyze follow-up effectiveness

### Data Flow

1. Scraper → Customer Data
2. Customer Data → Eligibility Check
3. Eligibility → Campaign Selection
4. Campaign → Template Selection
5. Template → Personalization
6. Personalization → Delivery
7. Delivery → Customer History Update

### Coming Soon

- Social Media Automation
- Advanced Analytics
- A/B Testing
- Custom Campaign Builder

## Contributing

Please read CONTRIBUTING.md for details on our code of conduct and the process for submitting pull requests.

## License

This project is licensed under the MIT License - see the LICENSE.md file for details
```
advocare-dashboard
├─ .python-version
├─ app.py
├─ data
│  └─ products.json
├─ Dockerfile
├─ pages
│  ├─ email.py
│  ├─ home.py
│  ├─ products.py
│  ├─ scraping.py
│  └─ social_media.py
├─ pyproject.toml
├─ README.md
├─ src
│  ├─ email_automation
│  │  ├─ campaigns
│  │  │  ├─ dormant
│  │  │  │  ├─ email_templates
│  │  │  │  │  ├─ follow_up_1.txt
│  │  │  │  │  ├─ follow_up_2.txt
│  │  │  │  │  └─ intro_email.txt
│  │  │  │  ├─ intro.txt
│  │  │  │  └─ prompt_templates
│  │  │  │     └─ recommendation.txt
│  │  │  ├─ level_up
│  │  │  │  ├─ email_templates
│  │  │  │  │  ├─ follow_up_1.txt
│  │  │  │  │  ├─ follow_up_2.txt
│  │  │  │  │  └─ intro_email.txt
│  │  │  │  └─ prompt_templates
│  │  │  │     └─ recommendation.txt
│  │  │  └─ new
│  │  │     ├─ email_templates
│  │  │     │  ├─ follow_up_1.txt
│  │  │     │  ├─ follow_up_2.txt
│  │  │     │  ├─ intro_email.txt
│  │  │     │  └─ intro_no_purchase.txt
│  │  │     └─ prompt_templates
│  │  │        └─ recommendation.txt
│  │  ├─ clients
│  │  │  ├─ OpenAIClient.py
│  │  │  ├─ SMTPClient.py
│  │  │  └─ __init__.py
│  │  ├─ config
│  │  │  ├─ automation_config.json
│  │  │  ├─ campaign_config.json
│  │  │  ├─ customer_responses.json
│  │  │  └─ smtp_config.json
│  │  ├─ email_automation_pipeline.py
│  │  ├─ README.md
│  │  ├─ utils
│  │  │  ├─ CampaignExecutor.py
│  │  │  ├─ CustomerDataManager.py
│  │  │  ├─ CustomerResponseManager.py
│  │  │  ├─ EmailPersonalization.py
│  │  │  ├─ EmailTemplate.py
│  │  │  ├─ FollowUpExecutor.py
│  │  │  ├─ TemplateHandler.py
│  │  │  └─ __init__.py
│  │  └─ __init__.py
│  ├─ scraper
│  │  ├─ scraper_pipline.py
│  │  ├─ utils
│  │  │  ├─ browser_driver.py
│  │  │  ├─ generic_tools.py
│  │  │  ├─ log_writer.py
│  │  │  ├─ metrics_builder.py
│  │  │  ├─ orders_tools.py
│  │  │  ├─ reports_tools.py
│  │  │  ├─ stealth_tools.py
│  │  │  └─ __init__.py
│  │  └─ __init__.py
│  └─ social_media_automation
│     ├─ clients
│     │  ├─ OpenAIClient.py
│     │  └─ __init__.py
│     ├─ config
│     │  └─ campaigns.json
│     ├─ utils
│     │  ├─ CampaignManager.py
│     │  ├─ ContentScriptManager.py
│     │  ├─ global_utils.py
│     │  ├─ PromptManager.py
│     │  └─ __init__.py
│     └─ __init__.py
├─ utils
│  ├─ env_state_manager.py
│  ├─ log_writer.py
│  ├─ path_manager.py
│  ├─ products_state_manager.py
│  └─ result.py
└─ uv.lock

```