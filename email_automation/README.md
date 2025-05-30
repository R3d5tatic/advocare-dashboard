# AdvoCare Email Automation System

## Overview
The Email Automation System is a sophisticated tool designed to manage and automate customer communication through targeted email campaigns and follow-up sequences. It integrates with customer data to deliver personalized, timely communications while maintaining proper email sending practices to avoid spam flags.

## System Architecture

### Data Flow
- Customer data is scraped and stored in `customer_info.json`
- This JSON file serves as the source of truth for:
  - Customer information (name, email, purchase history, etc.)
  - Campaign eligibility
  - Email history
  - Follow-up sequence status

### Core Components

#### EmailAutomationPipeline
The main orchestrator that handles:
- Running campaigns
- Running follow-ups
- Managing test/production modes
- Enforcing email limits

#### CustomerDataManager
Handles:
- Campaign eligibility determination
- Email history tracking
- Follow-up sequence management

#### CampaignExecutor
Manages campaign-specific logic and execution

#### FollowUpExecutor
Handles follow-up email sequences and timing

#### SMTPClient
Manages the actual email sending functionality

## Campaign Types

### New Customer Campaign
Targets newly registered customers to welcome them and introduce AdvoCare products.

### Dormant Customer Campaign
Re-engages customers who haven't made purchases in a while.

### Level Up Campaign
Targets customers who are close to reaching their next discount level.

## Follow-up System
- Each campaign has a configurable sequence of follow-up emails
- Follow-ups are tracked in customer_info.json
- System prevents overlapping follow-up sequences
- Configurable delays between follow-ups

## Streamlit Interface

### Features
1. **Settings Configuration**
   - Test/Production mode toggle
   - Email limits per campaign
   - Campaign selection
   - Configuration persistence

2. **Operation Controls**
   - Run All (Campaigns + Follow-ups)
   - Run Campaigns Only
   - Run Follow-ups Only
   - Campaign-specific execution

3. **Email Management**
   - Email preview
   - Content editing
   - Manual approval process
   - Send confirmation

4. **Monitoring & Debugging**
   - Results display
   - Debug information
   - Configuration status
   - Operation logs

## Directory Structure
```
email_automation/
├── __init__.py
├── email_automation_pipeline.py
├── campaigns/
│   ├── new/
│   ├── dormant/
│   └── level_up/
├── utils/
├── config/
├── clients/
└── logs/
```

## Usage

### Running the Pipeline
```bash
python email_automation_pipeline.py --mode [all|campaigns|follow-ups] --campaign [new|dormant|level_up] --production --debug --email-limit N
```

### Streamlit Interface
```bash
streamlit run app.py
```

## Best Practices
1. Always test in test mode first
2. Monitor email limits to avoid spam flags
3. Review generated emails before sending
4. Keep customer_info.json updated
5. Monitor follow-up sequences for proper timing

## Future Enhancements
- [ ] Enhanced template personalization
- [ ] A/B testing capabilities
- [ ] Advanced analytics dashboard
- [ ] Automated campaign scheduling
- [ ] Integration with CRM systems 