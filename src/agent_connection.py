from azure.ai.projects import AIProjectClient
from azure.identity import InteractiveBrowserCredential
from azure.ai.agents.models import ListSortOrder
import logging
import sys
import json
import os

from kusto_connection import query_experiment_status, poll_experiment_status, create_kusto_client

# Configure logging to output to console (which will be captured by the extension)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)  # Ensure output goes to stdout
    ]
)

logger = logging.getLogger(__name__)

def poll_and_remediate(execution_goal_text: str) -> tuple[bool, str]:
    """Poll Kusto for failed experiments and remediate the execution goal if failures are found"""
    # 1. Serialize the execution goal string into JSON format
    execution_goal_json = json.loads(execution_goal_text)

    # 2. Extract execution goal name and experiment name
    experiment_name = execution_goal_json.get("definition", {}).get("experimentName")
    
    cluster = "https://azurecrc.westus2.kusto.windows.net"
    database = "JunoIngestion"
    kusto_client = create_kusto_client(cluster)

    # 3. Poll Kusto for failed experiments
    if not poll_experiment_status(experiment_name, kusto_client, database):
        logger.info("✅ No failed experiments found.")
        return False, "✅ No failed experiments found."
    
    # 4. Extract failure information
    failed_experiment = query_experiment_status(experiment_name, kusto_client, database)
    if not failed_experiment:
        logger.info("✅ No failed experiments found.")
        return False, "✅ No failed experiments found."

    logger.info("⚠️ Failed experiment detected:\n Analysing the latest failed experiment.\n")

    exp_id = failed_experiment['experimentId']
    exp_time = failed_experiment['experimentTimestamp']
    step_name = failed_experiment['stepName']
    error_type = failed_experiment['errorType']
    error_messages = failed_experiment['errorMessages']
    error_callstack = failed_experiment['errorCallstack']

    logger.info("🚩 Failure Information:\n")
    logger.info(f"Experiment ID: {exp_id}\n")
    logger.info(f"Timestamp: {exp_time}\n")
    logger.info(f"Step Name: {step_name}\n")
    logger.info(f"Error Type: {error_type}\n")
    logger.info(f"Error Messages: {error_messages}\n")
    logger.info(f"Callstack: {error_callstack}\n")

    # 5. Make the base prompt
    base_prompt = f"""
FAILURE INFORMATION:
Experiment ID: {exp_id}
Timestamp: {exp_time}
Step Name: {step_name}
Error Type: {error_type}
Error Messages: {error_messages}
Callstack: {error_callstack}

Execution Goal:
{execution_goal_text}

Request:\n
    """

    # 6. Perform and report the RCA
    prompt = base_prompt + "Please perform Root-Cause Analysis.\n"
    logger.info("🔎 Root Cause Analysis:\n")
    logger.info(chat_with_ai_foundry_agent(prompt))

    # 7. Check whether there is a TSG that matches this issue
    prompt = base_prompt + "Is there a matching TSG for this?\n"
    response = chat_with_ai_foundry_agent(prompt)
    if "no" in response:
        logger.info("❌ There was no matching TSG found, the issue requires manual attention.")

        return False, "❌ There was no matching TSG found, the issue requires manual attention."

    # 8. Get step-by-step remediation guide
    prompt = base_prompt + "Please provide a step-by-step remediation guide.\n"
    logger.info("📋 Step-by-step Remediation Guide:\n")
    logger.info(chat_with_ai_foundry_agent(prompt))

    # 9. Check whether the issue can be solved with updates in execution goal
    prompt = base_prompt + "Can the issue be fixed by updating the execution goal?\n"
    response = chat_with_ai_foundry_agent(prompt)
    if "no" in response:
        logger.info("❌ The issue cannot be fixed by updating the execution goal.")

        return False, "❌ The issue cannot be fixed by updating the execution goal."

    # 10. Extract fixed execution goal JSON
    prompt = base_prompt + "Please refer the TSGs and provide the complete updated execution goal with the changes included.\n"
    response = chat_with_ai_foundry_agent(prompt)

    try:
        parsed = json.loads(response)
        # Create execution-goals folder if it doesn't exist
        root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        goals_dir = os.path.join(root_dir, "execution-goals")
        os.makedirs(goals_dir, exist_ok=True)

        # 4. Save the execution goal into a JSON file in execution-goals
        goal_path = os.path.join(goals_dir, "updated_execution_goal.json")
        with open(goal_path, "w", encoding="utf-8") as f:
            json.dump(parsed, f, indent=2)
    except Exception:
        # If not valid JSON, just write as is
        # Create execution-goals folder if it doesn't exist
        root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        goals_dir = os.path.join(root_dir, "execution-goals")
        os.makedirs(goals_dir, exist_ok=True)

        # 4. Save the execution goal into a JSON file in execution-goals
        goal_path = os.path.join(goals_dir, "updated_execution_goal.json")
        with open(goal_path, "w", encoding="utf-8") as f:
            f.write(response)

    # 11. Extract fixes in diff format
    prompt = base_prompt + "Please refer the TSGs and provide only the execution goal JSON diff to fix this issue.\n"
    return True, chat_with_ai_foundry_agent(prompt)

def chat_with_ai_foundry_agent(prompt: str) -> str:
    """Connect with AI Foundry Agent, send a prompt, and return the agent's response as a string"""
    try:
        project = AIProjectClient(
            credential=InteractiveBrowserCredential(),
            endpoint="https://crc-experiments-ai-foundry.services.ai.azure.com/api/projects/ExperimentsFoundry"
        )

        agent = project.agents.get_agent("asst_HIPtS7Dah7F0wG5RcgZzDEVm")
        thread = project.agents.threads.create()

        # Send your custom prompt
        project.agents.messages.create(
            thread_id=thread.id,
            role="user",
            content=prompt
        )

        run = project.agents.runs.create_and_process(
            thread_id=thread.id,
            agent_id=agent.id
        )

        if run.status == "failed":
            logger.error(f"Run failed: {run.last_error}")
            return ""
        else:
            messages = project.agents.messages.list(thread_id=thread.id, order=ListSortOrder.ASCENDING)
            # Find the latest assistant message
            assistant_messages = [m for m in messages if m.role == "assistant" and m.text_messages]
            if assistant_messages:
                response = assistant_messages[-1].text_messages[-1].text.value
                return response
            else:
                logger.info("No assistant response found.")
                return ""
    except Exception as e:
        logger.error(f"❌ Error connecting to the agent: {e}")
        return ""
