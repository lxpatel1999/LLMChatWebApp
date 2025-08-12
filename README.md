# Azure OpenAI Chat (Flask)

Minimal Flask app for Azure App Service that calls Azure OpenAI Chat Completions and keeps chat history under a token budget.

## Configure
Set these environment variables in Azure App Service (Configuration > Application settings) or locally:

```
AZURE_OPENAI_ENDPOINT="https://YOUR_RESOURCE_NAME.openai.azure.com"
AZURE_OPENAI_API_KEY="YOUR_KEY"
AZURE_OPENAI_DEPLOYMENT="YOUR_DEPLOYMENT_NAME"
AZURE_OPENAI_API_VERSION="2024-10-21"   # choose a GA version supported in your region
SYSTEM_PROMPT="You are a helpful assistant."
MAX_HISTORY_TOKENS=1500
MAX_RESPONSE_TOKENS=512
```

## Run locally
```
python -m venv .venv
. .venv/bin/activate  # Windows: .venv\Scriptsctivate
pip install -r requirements.txt
python app.py  # http://localhost:8000
```

## Deploy (Azure CLI, zip deploy)
```
RG="rg-openai-chat"
LOC="eastus"
APP="openai-chat-$RANDOM"

az group create -n $RG -l $LOC
az appservice plan create -n "$APP-plan" -g $RG --sku B1 --is-linux
az webapp create -n $APP -g $RG --plan "$APP-plan" --runtime "PYTHON:3.11"

az webapp config appsettings set -g $RG -n $APP --settings   AZURE_OPENAI_ENDPOINT="https://YOUR_RESOURCE_NAME.openai.azure.com"   AZURE_OPENAI_API_KEY="YOUR_KEY"   AZURE_OPENAI_DEPLOYMENT="YOUR_DEPLOYMENT_NAME"   AZURE_OPENAI_API_VERSION="2024-10-21"   SYSTEM_PROMPT="You are a helpful assistant."   MAX_HISTORY_TOKENS="1500"   MAX_RESPONSE_TOKENS="512"

zip -r app.zip . -x "*.git*"
az webapp deployment source config-zip -g $RG -n $APP --src app.zip
az webapp browse -g $RG -n $APP
```

## Notes
- Endpoint format (Azure REST): `POST https://{endpoint}/openai/deployments/{deployment}/chat/completions?api-version={api-version}`
- If your entrypoint is `app.py` with Flask object `app`, Azure App Service will auto-start Gunicorn; no Procfile needed.
- This sample stores chat history **in memory** per session cookie; use a durable store for production.
