from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Horrorverse AI"
    app_env: str = "development"
    host: str = "127.0.0.1"
    port: int = 8000
    output_dir: Path = Path("outputs")
    comfyui_output_dir: Path = Path.home() / "ComfyUI" / "output"
    comfyui_base_url: str = "http://127.0.0.1:8188"
    comfyui_workflow_path: Path | None = None
    piper_executable: str = "piper"
    piper_model_path: Path | None = None
    tts_provider: str = "piper"
    maya_python_executable: str | None = None
    maya_model_id: str = "maya-research/maya2-native"
    maya_default_voice: str = "Vasant"
    maya_language: str = "hi"
    maya_worker_script: Path | None = None
    maya_max_seats: int = 1
    maya_timeout_seconds: int = 900
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.1:8b"
    ollama_timeout_seconds: int = 180
    max_upload_mb: int = 100
    database_url: str = "postgresql+psycopg://localhost/horrorverse"


settings = Settings()
