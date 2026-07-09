from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "BIGvisions API"
    api_prefix: str = "/api/v1"
    environment: str = "local"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    monitor_languagevault_url: str = "https://languagevault.com/login"
    monitor_default_interval_sec: int = 5
    monitor_default_failures_before_alert: int = 1
    monitor_default_timeout_ms: int = 4000
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_to_emails: str = "krish.gaba@biglanguage.com"
    smtp_use_starttls: bool = True
    smtp_use_ssl: bool = False
    teams_webhook_url: str = ""
    redis_enabled: bool = True
    redis_url: str = "redis://localhost:6380/0"
    redis_state_key: str = "bigvisions:monitor:state"
    redis_history_key: str = "bigvisions:monitor:history"
    redis_history_max: int = 20000
    mongo_uri: str = ""
    mongo_db_name: str = "bigvisions"
    auth_jwt_secret_key: str = "change-this-in-production"
    auth_jwt_algorithm: str = "HS256"
    auth_access_token_ttl_minutes: int = 120
    auth_cookie_name: str = "bigvisions_access_token"
    auth_cookie_domain: str = ""
    auth_cookie_secure: bool = False
    auth_cookie_samesite: str = "lax"
    auth_cookie_path: str = "/"
    integration_secret_encryption_key: str = ""
    azure_management_scope: str = "https://management.azure.com/.default"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


settings = Settings()
