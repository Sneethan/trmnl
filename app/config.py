from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)

    ptv_dev_id: str
    ptv_api_key: str
    trmnl_webhook_url: str | None = None
    trmnl_client_id: str | None = None
    trmnl_client_secret: str | None = None
    dev_preview: bool = False
    database_path: str = "./data/trmnl.db"
    default_stop_id: int = 19843  # Melbourne Central
    default_route_type: int = 0  # 0=Train, 1=Tram, 2=Bus, 3=V/Line
    station_name: str = "Melbourne Central"
    platform_numbers: str | None = None  # Comma-separated, e.g. "1,2"
    refresh_minutes: int = 5
    public_cache_seconds: int = 60
    no_departures_cache_seconds: int = 30
    departure_cache_grace_seconds: int = 60
    render_freshness_seconds: int = 60


settings = Settings()
