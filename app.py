import os
from dotenv import load_dotenv
load_dotenv()

from agent_framework import ChatAgent, HostedMCPTool
from agent_framework.azure import AzureOpenAIResponsesClient
from azure.identity import AzureCliCredential
from agent_framework.github import GitHubCopilotAgent


from agent_framework import (  # Core chat primitives to build LLM requests
    AgentExecutorRequest,  # The message bundle sent to an AgentExecutor
    ChatAgent,  # Tracing event for agent execution steps
    WorkflowBuilder,  # Fluent builder for wiring the workflow graph
    WorkflowOutputEvent,  # Event emitted when workflow yields output
)


#
# setting up clients
#

# Get token for Azure OpenAI
credential = AzureCliCredential()
openai_token = credential.get_token("https://cognitiveservices.azure.com/.default")

chat_client = AzureOpenAIResponsesClient(
    endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
    deployment_name=os.environ["AZURE_OPENAI_RESPONSES_DEPLOYMENT_NAME"],
    ad_token=openai_token.token,
)

#
# Research agent that will ask questions to the data agent in Fabric and then create a report based on the answers it gets back
#

fabric_token = credential.get_token("https://api.fabric.microsoft.com/.default")

researcher = ChatAgent(
    name="Researcher Agent",
    instructions="""
    You are an analyst agent that is tasked to iterativly ask questions to the data agents in Fabric
    Ask questions to get extensive of information and then create a comprehensive report.
    """ .strip(), # This is a dummy instruction, you need to make this much better
    tools=HostedMCPTool(
        name="AdventureWorks Sales data MCP Tool",
        url=os.environ["FABRIC_MCP_URL"],
        approval_mode="never_require",
        headers={"Authorization": f"Bearer {fabric_token.token}"}
    ),
    chat_client=chat_client,
)

#
# Code agent that identified where in the code the vulnerability is located and then creates a devops issue with the details of the vulnerability and the code location
#

# Need to be implemented
def create_devops_issue(vulnerability_details: str, code_location: str) -> None:
    # This function would contain the logic to create a DevOps issue using the appropriate API
    print(f"Creating DevOps issue with details: {vulnerability_details} and code location: {code_location}")
    # Here you would add the actual API call to create the issue in your DevOps system

gh_copilot_cli = GitHubCopilotAgent(
    default_options={
        "instructions": """
        You are an coding assistant that are tasked to help find security vornabilities.
        Another agnet will give you an report of an vulnerability and your task is to find where in the code it is located
        When you have identified where in the code it is located, create a devops issue with the details of the vulnerability and the code location.
        """.strip(), # This is a dummy instruction, you need to make this much better
        "model": "gpt-5",
        "timeout": 120,
    },
    tools=[create_devops_issue]
)

#
# Orchestration of the agents in a workflow
#

workflow = (
    WorkflowBuilder()
    .set_start_executor(researcher)  
    .add_edge(researcher, gh_copilot_cli)
    .build()
)

async def main():
    # Create the initial request to start the workflow
    initial_request = AgentExecutorRequest(
        input={"question": "What are the latest vulnerabilities for application with id 3432?"}
    )

    # Run the workflow with the initial request
    async for event in workflow.run(initial_request):
        if isinstance(event, WorkflowOutputEvent):
            print("Workflow output:", event.output)