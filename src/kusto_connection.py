from azure.identity import (
    InteractiveBrowserCredential
)
from azure.kusto.data import KustoClient, KustoConnectionStringBuilder
import logging
import sys

# Configure logging to output to console (which will be captured by the extension)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)  # Ensure output goes to stdout
    ]
)

logger = logging.getLogger(__name__)

def create_kusto_client(cluster: str) -> KustoClient:
    """Create and return a Kusto client with interactive login"""
    try:
        logger.info("🔐 Logging in for Kusto access...")
        kcsb = KustoConnectionStringBuilder.with_interactive_login(cluster)
        kusto_client = KustoClient(kcsb)
        logger.info("✅ Successfully authenticated with Kusto")
        return kusto_client
    except Exception as e:
        logger.error(f"❌ Error creating Kusto client: {e}")
        raise

def query_experiment_status(experiment_name: str, kusto_client: KustoClient, database: str) -> list:
    """Query Kusto for failed experiments"""
    query = fr"""
    getExperiments()
    | where experimentName == "{experiment_name}"
    | where experimentStatus == "Failed"
    | where environment !contains "vega"
    | project experimentId, experimentTimestamp = timestamp
    | join kind=inner (
        getExperimentStepsFailed()
        | project experimentId, stepName, errorType, errorMessages, errorCallstack
    ) on experimentId
    | project experimentId, experimentTimestamp, stepName, errorType, errorMessages, errorCallstack
    | sort by experimentTimestamp desc
    """
    
    logger.info("🚀 Connecting to Kusto...")

    try:
        """Query Kusto for failed experiments"""
        logger.info(f"📊 Querying for failed experiments named: {experiment_name}")
        
        response = kusto_client.execute(database, query)
        
        rows = list(response.primary_results[0])
        if rows:
            first_row = rows[0]  # Get first row only
            result = {
                "experimentId": first_row["experimentId"],
                "experimentTimestamp": first_row["experimentTimestamp"],
                "stepName": first_row["stepName"],
                "errorType": first_row["errorType"],
                "errorMessages": first_row["errorMessages"],
                "errorCallstack": first_row["errorCallstack"]
            }
            logger.info(f"📋 Found latest failed experiment: {result['experimentId']}")
            return result
        else:
            logger.info("No failed experiments found")
            return None

    except Exception as e:
        logger.error(f"❌ Error querying Kusto for failed experiments: {e}")
        return []

def poll_experiment_status(experiment_name: str, kusto_client: KustoClient, database: str) -> bool:
    """Poll Kusto for experiment status. This function will be the first to be called when the poll button is pressed."""
    query = f"""
    getExperiments()
    | where experimentName == "{experiment_name}"
    | where experimentStatus in ("Failed")
    | where environment !contains "vega"
    | project experimentId, experimentName, experimentStatus, timestamp, environment
    | sort by timestamp desc
    """
    try:
        response = kusto_client.execute(database, query)
        rows = list(response.primary_results[0])
        if rows:
            logger.info(f"🔔 New failed experiment detected: experimentId -> {rows[0]['experimentId']}")
            return True
        else:
            logger.info("ℹ️ No new failed experiments.")
            return False
    except Exception as e:
        logger.error(f"❌ Error polling for experiment status: {e}")
        return False
