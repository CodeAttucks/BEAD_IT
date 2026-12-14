from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_ignore_empty=True,
        extra="ignore",
    )

    app_name: str = "BEAD_IT"
    database_url: str = (
        "postgresql+psycopg://beadit_app:change-me@localhost:5432/beadit"
    )
    migration_database_url: str | None = None
    test_admin_database_url: str | None = None
    oidc_issuer: str = ""
    oidc_audience: str = ""
    oidc_jwks_url: str = ""
    oidc_tenant_claim: str = "tenant_id"
    oidc_roles_claim: str = "roles"
    oidc_actor_type_claim: str = "actor_type"


settings = Settings()
