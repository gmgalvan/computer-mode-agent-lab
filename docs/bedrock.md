# Bedrock Model Selection And AWS Account

This project calls Amazon Bedrock from Python using `boto3`.

The Bedrock client lives in:

```text
bedrock.py
```

## 1. How The Model Is Selected

The base model ID requested for this project is:

```text
anthropic.claude-sonnet-4-5-20250929-v1:0
```

Some newer Bedrock models cannot be invoked directly with on-demand throughput.
When that happens, Bedrock returns an error like:

```text
Invocation of model ID ... with on-demand throughput is not supported.
Retry your request with the ID or ARN of an inference profile that contains this model.
```

For that reason, the code uses an inference profile by default:

```text
us.anthropic.claude-sonnet-4-5-20250929-v1:0
```

In `bedrock.py`, these values are stored as:

```python
BASE_MODEL_ID = "anthropic.claude-sonnet-4-5-20250929-v1:0"
DEFAULT_MODEL_ID = "us.anthropic.claude-sonnet-4-5-20250929-v1:0"
```

The runtime model selection order is:

```text
1. model_id passed directly to BedrockClaudeClient(...)
2. BEDROCK_MODEL_ID environment variable
3. DEFAULT_MODEL_ID from bedrock.py
```

Example using the default:

```python
client = BedrockClaudeClient()
```

Example passing a model or inference profile in code:

```python
client = BedrockClaudeClient(
    model_id="us.anthropic.claude-sonnet-4-5-20250929-v1:0"
)
```

Example overriding it from the terminal:

```bash
export BEDROCK_MODEL_ID="us.anthropic.claude-sonnet-4-5-20250929-v1:0"
python main.py
```

To list inference profiles available in an AWS region:

```bash
aws bedrock list-inference-profiles --region us-east-1 --output table
```

## 2. Which AWS Account Is Used

The code does not hardcode an AWS account.
It uses whichever AWS identity is active in your local environment.

Because `bedrock.py` creates the client with:

```python
boto3.client("bedrock-runtime", region_name=self.region_name)
```

`boto3` follows the normal AWS credential chain.

Common sources are:

```text
AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY / AWS_SESSION_TOKEN
AWS_PROFILE
~/.aws/credentials
~/.aws/config
IAM role credentials, if running on AWS infrastructure
```

To see which account your terminal is currently using:

```bash
aws sts get-caller-identity
```

To use a specific AWS profile:

```bash
export AWS_PROFILE="your-profile-name"
python main.py
```

To use a specific region:

```bash
export AWS_REGION="us-east-1"
python main.py
```

The code chooses the region in this order:

```text
1. region_name passed directly to BedrockClaudeClient(...)
2. AWS_REGION
3. AWS_DEFAULT_REGION
4. us-east-1
```

So yes: when you run `python main.py`, the Bedrock call is made from your active AWS account and region.
