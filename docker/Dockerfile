FROM python:3.11-slim

WORKDIR /app

# Add metadata for multi-arch support
LABEL org.opencontainers.image.source="https://github.com/13shivam/gitlab-mcp-server"
LABEL org.opencontainers.image.description="GitLab MCP Server - Multi-architecture support"

# Install system dependencies
RUN apt-get update && apt-get install -y git && rm -rf /var/lib/apt/lists/*

# Copy app specific files and directories
COPY ../src ./src
COPY ../requirements.txt ./requirements.txt
COPY ../pyproject.toml ./pyproject.toml
COPY ../README.md ./README.md

# Install dependencies
RUN pip install --trusted-host pypi.org --trusted-host pypi.python.org --trusted-host files.pythonhosted.org -r requirements.txt
RUN pip install --trusted-host pypi.org --trusted-host pypi.python.org --trusted-host files.pythonhosted.org .

# Environment variables
ARG GITLAB_URL
ARG GITLAB_TOKEN
ARG ENVIRONMENT=production
ARG GITLAB_TIMEOUT=30
ARG GITLAB_MAX_RETRIES=3
ARG GITLAB_SSL_VERIFY=false
ARG CACHE_TTL=300
ARG RATE_LIMIT_REQUESTS=100
ARG RATE_LIMIT_WINDOW=60
ARG MCP_TRANSPORT=stdio
ARG MCP_HOST=0.0.0.0
ARG MCP_PORT=8000
ARG LOG_LEVEL=INFO
ARG LOG_FILE=
ARG READ_ONLY_MODE=true
ARG ENABLED_TOOLS=
ARG ENABLED_CATEGORIES=
ARG ENABLED_PROCESSORS=

ENV GITLAB_URL=$GITLAB_URL
ENV GITLAB_TOKEN=$GITLAB_TOKEN
ENV ENVIRONMENT=$ENVIRONMENT
ENV GITLAB_TIMEOUT=$GITLAB_TIMEOUT
ENV GITLAB_MAX_RETRIES=$GITLAB_MAX_RETRIES
ENV GITLAB_SSL_VERIFY=$GITLAB_SSL_VERIFY
ENV CACHE_TTL=$CACHE_TTL
ENV RATE_LIMIT_REQUESTS=$RATE_LIMIT_REQUESTS
ENV RATE_LIMIT_WINDOW=$RATE_LIMIT_WINDOW
ENV MCP_TRANSPORT=$MCP_TRANSPORT
ENV MCP_HOST=$MCP_HOST
ENV MCP_PORT=$MCP_PORT
ENV LOG_LEVEL=$LOG_LEVEL
ENV LOG_FILE=$LOG_FILE
ENV READ_ONLY_MODE=$READ_ONLY_MODE
ENV ENABLED_TOOLS=$ENABLED_TOOLS
ENV ENABLED_CATEGORIES=$ENABLED_CATEGORIES
ENV ENABLED_PROCESSORS=$ENABLED_PROCESSORS

EXPOSE 8000

CMD ["python", "-m", "src.server"]
