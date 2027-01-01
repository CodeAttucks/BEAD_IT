FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY bead_api bead_api
COPY bead_core bead_core
COPY migrations migrations
COPY deployment deployment
COPY tests tests
COPY app app
COPY alembic.ini .
COPY scripts scripts
COPY deployment/acceptance_guard.py /app/acceptance_guard.py
ENTRYPOINT ["python", "/app/acceptance_guard.py"]
CMD ["python", "-m", "pytest", "tests/test_deployment_acceptance.py", "tests/test_two_tenant_acceptance.py", "tests/test_tenant_api.py", "tests/test_worker_restart_recovery.py", "tests/test_worker_retry.py", "tests/test_oidc_security.py", "tests/test_keycloak_realm.py", "tests/test_pilot_sso_contract.py", "-v", "--tb=short"]
