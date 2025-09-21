# Self-Healing Benchmark Pipeline

This project provides an automated pipeline for benchmarking and self-healing orchestration systems through intelligent failure detection and remediation.

## Description

Every orchestrator requires a trigger to submit a job and run the orchestration task. This project provides a comprehensive solution where users provide an **execution goal**—a JSON document containing detailed steps on what and how the orchestrator should run the job. 

### Workflow Overview

**1. Execution Goal Submission:**
The UI features a text editor for pasting the execution goal JSON, which is then saved to the local file system. Users select the target environment from a dropdown (Dev, PPE, or Prod). Once all necessary information is provided, the execution goal is submitted to the orchestrator via PowerShell commands. Submission status and details are displayed in the console output.

**2. Polling and Remediation:**
After successful submission, users navigate to the Poll and Remediation tab where the system continuously monitors the database for experiment results. The system queries Azure Data Explorer (Kusto) to search for new experiments launched and completed with the given experiment name. If no failures are detected, the console indicates there are no failed runs.

**3. Automated Failure Analysis:**
When a failure is detected, the system automatically begins analysis by:
- Extracting comprehensive failure information from the database
- Curating intelligent prompts to query an agent hosted on Azure AI Foundry
- Performing root cause analysis of the detected errors

**4. Intelligent Remediation:**
The Azure AI Foundry agent provides rich analytical information including:
- **Root Cause Analysis** for the specific error encountered
- **Relevant Troubleshooting Guides (TSGs)** referenced for the failure type
- **Step-by-step resolution** procedures for addressing the failure

**5. Code Diff Generation and Application:**
For failures that can be resolved by modifying the execution goal, the system generates a code diff showing:
- Original execution goal content
- Proposed changes with insertions and deletions
- Detailed explanation of what modifications were made

Users are presented with clear options to either apply the suggested changes or reject them. Once changes are applied, the updated execution goal can be resubmitted to resolve the issue automatically.

## Installation

Install the required dependencies:

```bash
pip install -r requirements.txt
```

## Code Structure

### Core Application Files
- **`src/ui.py`**: Main Streamlit application providing the interactive web interface with tabbed navigation for execution goal submission and polling/remediation workflows. Handles user interactions, code editing with syntax highlighting, environment selection, and diff application logic.

### Backend Processing Modules
- **`src/submit_button.py`**: Manages execution goal persistence and submission workflow. Handles JSON serialization, file system operations for saving goals to the `execution-goals/` directory, and PowerShell command execution for orchestrator communication. Includes logging and error handling for submission operations.

- **`src/agent_connection.py`**: Orchestrates the complete remediation pipeline including failure detection, root cause analysis, and fix generation. Integrates with Azure AI Foundry agent for intelligent analysis, manages the multi-step remediation process (RCA → TSG matching → step-by-step guides → diff generation), and handles JSON parsing and file operations for updated execution goals.

- **`src/kusto_connection.py`**: Provides Azure Data Explorer (Kusto) connectivity and querying capabilities. Handles interactive browser authentication, executes custom KQL queries for experiment status monitoring, and extracts detailed failure information including error messages, call stacks, and timestamps.

### Data and Configuration
- **`execution-goals/`**: Directory containing execution goal JSON files at various stages:
  - Original submitted execution goals
  - `original_execution_goal.json`: Backup of the initial submission
  - `updated_execution_goal.json`: AI-generated remediated version
- **`requirements.txt`**: Python package dependencies including Streamlit, Azure SDK components, and data processing libraries

## How to Run

Start the Streamlit web application:

```bash
streamlit run src/ui.py
```

The application will open in your default web browser. Follow the interactive UI workflow:

1. **Submit Tab**: Paste your execution goal JSON, select environment, and submit
2. **Poll & Remediation Tab**: Monitor for failures and apply AI-generated fixes
3. Use the console outputs to track operation status and remediation progress
4. Apply or reject suggested code diffs through the intuitive UI controls

All interactions are handled through the web interface with real-time feedback and logging.
