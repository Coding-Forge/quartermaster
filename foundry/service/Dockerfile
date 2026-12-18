FROM node:24-bookworm-slim AS web-build
WORKDIR /web
COPY foundry/service/web/package.json foundry/service/web/package-lock.json ./
RUN npm ci
COPY foundry/service/web/build.mjs ./
COPY foundry/service/web/src ./src
COPY images /images
RUN npm run build

FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl unixodbc \
    && curl -fsSL https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb -o /tmp/packages-microsoft-prod.deb \
    && dpkg -i /tmp/packages-microsoft-prod.deb \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 \
    && rm /tmp/packages-microsoft-prod.deb \
    && apt-get clean \
    && useradd --uid 10001 --create-home appuser

WORKDIR /app
COPY foundry/tools/requirements.txt foundry/tools/requirements.txt
COPY foundry/agents/requirements.txt foundry/agents/requirements.txt
COPY foundry/service/requirements.txt foundry/service/requirements.txt
RUN python -m pip install --no-cache-dir -r foundry/service/requirements.txt

COPY foundry/tools/exposure.py foundry/tools/exposure.py
COPY foundry/tools/obsolescence.py foundry/tools/obsolescence.py
COPY foundry/tools/supplier_risk.py foundry/tools/supplier_risk.py
COPY foundry/tools/material_readiness.py foundry/tools/material_readiness.py
COPY foundry/tools/supply_overview.py foundry/tools/supply_overview.py
COPY foundry/tools/source_dependencies.py foundry/tools/source_dependencies.py
COPY foundry/tools/source_catalog_contract.py foundry/tools/source_catalog_contract.py
COPY ontology/contracts/validate.py ontology/contracts/validate.py
COPY ontology/contracts/catalog.schema.json ontology/contracts/catalog.schema.json
COPY foundry/agents/program_exposure.py foundry/agents/program_exposure.py
COPY foundry/agents/assisted_questions.py foundry/agents/assisted_questions.py
COPY foundry/agents/source_questions.py foundry/agents/source_questions.py
COPY foundry/prompts/program-exposure-agent.system.md foundry/prompts/program-exposure-agent.system.md
COPY foundry/prompts/program-exposure-obsolescence-agent.system.md foundry/prompts/program-exposure-obsolescence-agent.system.md
COPY foundry/prompts/program-exposure-risk-agent.system.md foundry/prompts/program-exposure-risk-agent.system.md
COPY foundry/prompts/assisted-questions.system.md foundry/prompts/assisted-questions.system.md
COPY foundry/service/hosted.py foundry/service/hosted.py
COPY foundry/service/delegated_identity.py foundry/service/delegated_identity.py
COPY foundry/service/delegated_probe.py foundry/service/delegated_probe.py
COPY foundry/service/delegated_chat.py foundry/service/delegated_chat.py
COPY foundry/service/exploration.py foundry/service/exploration.py
COPY foundry/service/exploration_questions.py foundry/service/exploration_questions.py
COPY foundry/service/question_routing.py foundry/service/question_routing.py
COPY foundry/service/source_catalog.py foundry/service/source_catalog.py
COPY --from=web-build /web/dist foundry/service/web/dist

USER appuser
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "hosted:create_app_from_environment", "--factory", "--app-dir", "foundry/service", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
