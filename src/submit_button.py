import json
import subprocess
import logging
import sys
import os

# Configure logging to output to console (which will be captured by the extension)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)  # Ensure output goes to stdout
    ]
)

logger = logging.getLogger(__name__)

def submit_execution_goal(execution_goal_text: str, environment: str) -> str:
    """
    Submits an execution goal to the system using PowerShell 7 commands.
    Args:
        execution_goal_text (str): The execution goal JSON as a string.
        environment (str): The environment name (e.g., "Dev", "Ppe", "Prod").
    Returns:
        str: Status message.
    """
    try:
        logger.info(execution_goal_text)
        # 1. Serialize the execution goal string into JSON format
        execution_goal_json = json.loads(execution_goal_text)

        # 2. Extract execution goal name and experiment name
        execution_goal_name = execution_goal_json.get("id")
        experiment_name = execution_goal_json.get("definition", {}).get("experimentName")

        if not execution_goal_name or not experiment_name:
            message = "❌ Could not extract execution goal name or experiment name."
            logger.error(message)
            return message

        # 3. Create execution-goals folder if it doesn't exist
        root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        goals_dir = os.path.join(root_dir, "execution-goals")
        os.makedirs(goals_dir, exist_ok=True)

        # 4. Save the execution goal into a JSON file in execution-goals
        goal_path = os.path.join(goals_dir, execution_goal_name)
        with open(goal_path, "w", encoding="utf-8") as f:
            json.dump(execution_goal_json, f, indent=2)

        # 5. Also save as original_execution_goal.json in execution-goals
        original_goal_path = os.path.join(goals_dir, "original_execution_goal.json")
        with open(original_goal_path, "w", encoding="utf-8") as f:
            json.dump(execution_goal_json, f, indent=2)

        # 6. Compose the PowerShell script as a string
        ps_script = f"""
        $ErrorActionPreference = 'Stop'
        Get-AccessToken -Environment {environment}01
        $eg = Get-ExecutionGoal -Id "{execution_goal_name}" -View Full -TeamName "CRC AIR" -AsJson
        if ($eg -like "*Not Found(404)*") {{
            Create-ExecutionGoal -FilePath "{goal_path}"
            Write-Output "✅ Created new execution goal: {execution_goal_name}"
        }} else {{
            Update-ExecutionGoal -FilePath "{goal_path}"
            Write-Output "✅ Updated execution goal: {execution_goal_name}"
        }}
        """

        # 7. Run the script in a single pwsh session
        proc = subprocess.run(
            ["pwsh", "-Command", ps_script],
            capture_output=True, text=True
        )
        if proc.returncode == 0:
            logger.info(proc.stdout)
            return proc.stdout
        else:
            logger.error(proc.stderr)
            return f"❌ PowerShell error: {proc.stderr}"

    except Exception as e:
        message = f"❌ Exception occurred: {e}"
        logger.error(message)
        return message
