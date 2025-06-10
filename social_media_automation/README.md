# 📱 Social Media Automation System

This module enables AI-generated short-form video scripts and caption content tailored for AdvoCare Independent Distributors. It powers a flexible content campaign engine that ensures compliance, personalization, and adaptability across platforms.

---

## 📁 Directory Structure

```
src/social_media_automation/
├── clients/
│   └── OpenAIClient.py             # Handles prompt-based script generation
├── config/
│   └── campaigns.json              # Campaign definitions, scripts, variables
├── utils/
│   ├── CampaignManager.py         # Manages campaigns, variables, execution
│   ├── ContentScriptManager.py    # Handles script storage and retrieval
│   ├── PromptManager.py           # Builds prompt templates and fills variables
│   ├── global_utils.py            # Load/save utility wrappers
```

---

## 🎯 Purpose

This engine powers the social content creation section of the dashboard, enabling:

* Dynamic video script and caption generation
* Compliance-enforced formatting
* Customizable campaigns and variables
* Reusable prompt templates

---

## 🧠 Workflow Overview

1. **Campaign Definition**

   * Defined in `campaigns.json`
   * Includes:

     * `key`, `name`, `description`
     * Prompt template
     * List of variables (`text`, `dropdown`, `source`)

2. **Prompt Generation**

   * Prompts are structured into labeled sections:

     * `System Instructions`
     * `Compliance Guidelines`
     * `Video Script`
     * `Environment`
     * `Instagram Caption`
     * `YouTube Metadata`
   * Variable placeholders like `{{product}}` are filled dynamically

3. **Script Generation**

   * OpenAIClient generates content using GPT
   * Scripts are saved with timestamps and linked to campaigns
   * History available per campaign via `ContentScriptManager`

---

## 🛠️ Example Usage

### Execute a Campaign Programmatically

```python
manager = CampaignManager(debug=True)
data = {"product": "Spark Energy", "persona": "busy professional"}
result = manager.execute_campaign("education", data)
print(result.data["script"])
```

### Save Manually Created Script

```python
script_manager = ContentScriptManager()
script_manager.save_script("education", "My custom script text")
```

---

## 🧩 Core Components

### `CampaignManager`

* CRUD operations on campaigns & variables
* Executes campaign scripts

### `PromptManager`

* Builds and parses prompt templates
* Handles variable injection and section structure

### `OpenAIClient`

* Handles actual LLM request with retry & fallback
* Uses structured messages for context

### `ContentScriptManager`

* Saves and retrieves generated scripts
* Supports updating or deleting entries

---

## 📄 Prompt Format

Each prompt contains the following sections:

```
## System Instructions
## Compliance Guidelines
## Video Script
## Environment
## Instagram Caption
## YouTube Metadata
## Variables
```

Placeholders like `{{product}}` or `{{persona}}` are replaced with real data before sending to OpenAI.

---

## 🚫 Compliance Built-In

* No medical claims
* No income or weight loss guarantees
* Required language: “I’m an AdvoCare Independent Distributor.”
* Banned hashtags automatically excluded

---

## 🔁 Data Flow

```
campaigns.json
    ↓
CampaignManager + PromptManager
    ↓
OpenAIClient (prompt → script)
    ↓
ContentScriptManager (save / retrieve)
```

---

## 📌 Config Example (`campaigns.json`)

```json
[
  {
    "key": "education",
    "name": "Education",
    "description": "Informative product intros",
    "variables": [
      { "name": "product", "type": "dropdown", "source": "products" },
      { "name": "persona", "type": "text" }
    ],
    "scripts": [],
    "prompt_template": "..."
  }
]
```

---

## 🛣 Roadmap

* Script versioning & approvals
* Multi-platform formatting (TikTok, Facebook)
* Dynamic thumbnail/image suggestion

---

## 🚜 Back to Dashboard

Return to [AdvoCare Dashboard Main README](../../README.md)