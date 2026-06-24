"""Delete every resource created by _deploy_and_test.py. Reads _deploy_state.json.

Run:  AWS_PROFILE=demo-embeddings AWS_REGION=us-west-2 python _teardown.py
"""

import json
import os

import boto3
from bedrock_agentcore_starter_toolkit import Runtime

REGION = os.environ.get("AWS_REGION", "us-west-2")
STATE_FILE = "_deploy_state.json"

with open(STATE_FILE) as f:
    state = json.load(f)

# 1. Destroy the runtime (and its ECR repo).
try:
    rt = Runtime()
    rt.configure(entrypoint="memory_guardrails_agent.py", agent_name="memory_guardrails_demo",
                 region=REGION, non_interactive=True)
    rt.destroy(delete_ecr_repo=True)
    print("runtime + ECR destroyed")
except Exception as e:  # noqa: BLE001
    print(f"runtime destroy issue (check console): {e}")

# 2. Delete the memory resource.
if state.get("memory_id"):
    try:
        boto3.client("bedrock-agentcore-control", region_name=REGION).delete_memory(memoryId=state["memory_id"])
        print(f"memory {state['memory_id']} deleted")
    except Exception as e:  # noqa: BLE001
        print(f"memory delete issue: {e}")

# 3. Delete IAM roles we (or the toolkit) created: the execution role and the CodeBuild role.
iam = boto3.client("iam")
roles_to_delete = [r for r in [state.get("created_role")] if r]
# The starter toolkit creates a CodeBuild role named AmazonBedrockAgentCoreSDKCodeBuild-<region>-<hash>.
for r in iam.list_roles(MaxItems=200).get("Roles", []):
    if r["RoleName"].startswith("AmazonBedrockAgentCoreSDKCodeBuild-us-west-2"):
        roles_to_delete.append(r["RoleName"])

for role_name in roles_to_delete:
    try:
        for pn in iam.list_role_policies(RoleName=role_name).get("PolicyNames", []):
            iam.delete_role_policy(RoleName=role_name, PolicyName=pn)
        for ap in iam.list_attached_role_policies(RoleName=role_name).get("AttachedPolicies", []):
            iam.detach_role_policy(RoleName=role_name, PolicyArn=ap["PolicyArn"])
        iam.delete_role(RoleName=role_name)
        print(f"role {role_name} deleted")
    except Exception as e:  # noqa: BLE001
        print(f"role {role_name} delete issue: {e}")

print("teardown complete")
