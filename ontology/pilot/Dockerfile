# syntax=docker/dockerfile:1
# Required reviewed immutable build arguments, e.g. repository@sha256:<digest>.
# No mutable base-image defaults or workstation native-package installation.
ARG NODE_IMAGE
ARG PYTHON_IMAGE
ARG UV_IMAGE
FROM ${NODE_IMAGE} AS web
ARG NODE_IMAGE
WORKDIR /build/ontology/web
COPY ontology/web/package.json ontology/web/package-lock.json ./
RUN case "$NODE_IMAGE" in *@sha256:*) ;; *) exit 1 ;; esac \
    && node -e "if(process.versions.node.split('.')[0]!=='24')process.exit(1)" && npm ci --ignore-scripts
COPY ontology/web/ ./
COPY ontology/contracts/catalog.schema.json /build/ontology/contracts/catalog.schema.json
RUN npm run build:pilot

FROM ${UV_IMAGE} AS uv
FROM ${PYTHON_IMAGE} AS python-deps
ARG PYTHON_IMAGE
ARG UV_IMAGE
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /build
COPY ontology/pyproject.toml ontology/uv.lock ./ontology/
RUN case "$PYTHON_IMAGE" in *@sha256:*) ;; *) exit 1 ;; esac \
    && case "$UV_IMAGE" in *@sha256:*) ;; *) exit 1 ;; esac \
    && python -c "import sys; assert sys.version_info[:2] == (3, 13)" \
    && uv sync --project ontology --locked --no-dev --extra cloud-pilot --no-install-project --no-editable

FROM ${PYTHON_IMAGE} AS runtime
# The Python base must be an owner-reviewed Debian 12 Python 3.13 image.
# Version pins are required build inputs and must be qualified/updated together.
ARG MSODBCSQL_VERSION
ARG UNIXODBC_VERSION
ARG CA_CERTIFICATES_VERSION
ARG MS_REPOSITORY_DEB_SHA256
RUN test -n "$MSODBCSQL_VERSION" && test -n "$UNIXODBC_VERSION" \
    && test -n "$CA_CERTIFICATES_VERSION" && test -n "$MS_REPOSITORY_DEB_SHA256"
# Microsoft repository bootstrap is HTTPS and checksum-pinned. No curl|shell.
ADD https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb /tmp/ms-repository.deb
RUN echo "$MS_REPOSITORY_DEB_SHA256  /tmp/ms-repository.deb" | sha256sum -c - \
    && dpkg -i /tmp/ms-repository.deb && rm /tmp/ms-repository.deb \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y --no-install-recommends \
       "msodbcsql18=$MSODBCSQL_VERSION" "unixodbc=$UNIXODBC_VERSION" "ca-certificates=$CA_CERTIFICATES_VERSION" \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 pilot && useradd --uid 10001 --gid pilot --no-create-home pilot
WORKDIR /srv
COPY --from=python-deps /build/ontology/.venv /srv/ontology/.venv
COPY ontology/cloud_pilot.py ./ontology/
COPY ontology/pilot/__init__.py ontology/pilot/contracts.py ontology/pilot/settings.py ontology/pilot/identity.py ontology/pilot/store.py ./ontology/pilot/
COPY ontology/api/cloud_pilot/__init__.py ./ontology/api/cloud_pilot/
COPY ontology/contracts/catalog.schema.json ontology/contracts/validate.py ./ontology/contracts/
COPY foundry/service/delegated_identity.py foundry/service/delegated_probe.py ./foundry/service/
COPY foundry/tools/exposure.py ./foundry/tools/
COPY --from=web /build/ontology/web/dist-pilot/ ./ontology/web/dist-pilot/
# Normalize readability/traversal for copied sources and stage-generated assets
# without making runtime contents group/world writable or losing venv executables.
RUN chmod 0755 /srv && chmod -R a+rX,go-w /srv/ontology /srv/foundry
ENV PATH="/srv/ontology/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    ONTOLOGY_PILOT_ENABLED=false
USER 10001:10001
EXPOSE 8000
CMD ["python", "ontology/cloud_pilot.py"]
