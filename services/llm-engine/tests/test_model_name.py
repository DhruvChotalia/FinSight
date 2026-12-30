import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.inference_client import model_name


@pytest.fixture
def foundry(monkeypatch):
    def configure(endpoint: str | None, deployment: str | None):
        for key, value in (("AZURE_FOUNDRY_ENDPOINT", endpoint), ("AZURE_FOUNDRY_DEPLOYMENT_NAME", deployment)):
            monkeypatch.setenv(key, value) if value is not None else monkeypatch.delenv(key, raising=False)
    return configure


@pytest.mark.parametrize("endpoint, deployment", [
    (None, None),
    ("https://your-resource.openai.azure.com/", "gpt-4o-mini"),  # .env.example as shipped
    ("https://real.openai.azure.com/", None),
])
def test_no_model_is_reported_until_one_is_configured(foundry, endpoint, deployment):
    foundry(endpoint, deployment)
    assert model_name() == "not configured"
    assert TestClient(app).get("/health").json()["model"] == "not configured"


def test_configured_deployment_is_reported(foundry):
    foundry("https://real.openai.azure.com/", "gpt-4o-mini")
    assert model_name() == "gpt-4o-mini"
