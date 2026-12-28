FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/
COPY mcp_runner.py ./

EXPOSE 8005

# Default: REST API server
# Override with: docker run ... python mcp_runner.py  (stdio MCP server)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8005"]
