import sys
import os

# Add serena src to path
sys.path.insert(0, "/home/aseps/MCP/deployments/services/serena/src")

from serena.agent import SerenaAgent, SerenaConfig
from serena.tools.efficiency_tools import AnalyzeProcessBottlenecksTool

def run_serena_audit():
    print("🧠 Starting Serena Process Efficiency Audit...")
    
    # Initialize agent with minimal config
    config = SerenaConfig(web_dashboard=False)
    agent = SerenaAgent(project="/home/aseps/MCP", serena_config=config)
    
    # Create and apply the new tool
    tool = AnalyzeProcessBottlenecksTool(agent)
    result = tool.apply()
    
    print(result)

if __name__ == "__main__":
    run_serena_audit()
