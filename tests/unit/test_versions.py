from pathlib import Path


def test_required_stack_is_declared():
    pyproject = Path("pyproject.toml").read_text(encoding="utf-8")

    assert "langchain>=1.3.0" in pyproject
    assert "langgraph>=1.2.6" in pyproject
    assert "langgraph-checkpoint-redis" not in pyproject
    assert "redis>=" not in pyproject
    assert "psycopg[binary]>=3.2.0" in pyproject
    assert "langchain-postgres" not in pyproject
