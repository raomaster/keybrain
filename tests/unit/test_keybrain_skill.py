from pathlib import Path


REPO_ROOT = Path(__file__).parent.parent.parent


def test_keybrain_skill_documents_process_model_configuration():
    content = (REPO_ROOT / "setup/skills/keybrain/SKILL.md").read_text()

    assert "Configure Inbox Processing Model" in content
    assert 'KB_PROCESS_MODEL="provider/model" kb process' in content
    assert "KB_PROCESS_VARIANT" in content
    assert "KB_PROCESS_EFFORT" in content
    assert "KB_PROCESS_MAX_BUDGET_USD" in content
    assert 'kb cron print --process-model "provider/model"' in content
