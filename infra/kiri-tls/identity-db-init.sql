-- Run only inside the isolated hosted Keycloak database network.
-- psql quotes the secret as a literal; never enable SQL echo.
\getenv app_password IDENTITY_DB_PASSWORD
SELECT format('CREATE ROLE keycloak_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS PASSWORD %L', :'app_password')
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'keycloak_app') \gexec
ALTER DATABASE keycloak OWNER TO keycloak_app;
REVOKE CONNECT ON DATABASE keycloak FROM PUBLIC;
GRANT CONNECT ON DATABASE keycloak TO keycloak_app;
