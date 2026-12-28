# Build ONLY the explicit archive from ontology/managed/context.py.
# All image/prerequisite arguments are REQUIRED independently approved inputs,
# with no mutable-tag/default substitution. The build rechecks every argument.
ARG NODE_IMAGE
ARG PYTHON_IMAGE
ARG UV_IMAGE
FROM --platform=linux/amd64 ${UV_IMAGE} AS uv
FROM --platform=linux/amd64 ${NODE_IMAGE} AS web
ARG NODE_IMAGE
ARG ONTOLOGY_MANAGED_BUILD_ID
ARG ONTOLOGY_MANAGED_CONTRACT_FINGERPRINT
WORKDIR /app
COPY ontology/web/package.json ontology/web/package-lock.json ./ontology/web/
RUN npm --prefix ontology/web ci --ignore-scripts --no-audit --no-fund
COPY ontology/web ./ontology/web
COPY ontology/contracts/catalog.schema.json ./ontology/contracts/catalog.schema.json
COPY ontology/managed/image-inputs.json ./ontology/managed/image-inputs.json
RUN node --input-type=module -e 'import fs from "node:fs"; const p=JSON.parse(fs.readFileSync("ontology/managed/image-inputs.json")); if(p.node_image!==process.env.NODE_IMAGE || p.build_id!==process.env.ONTOLOGY_MANAGED_BUILD_ID || p.contract_fingerprint!==process.env.ONTOLOGY_MANAGED_CONTRACT_FINGERPRINT) process.exit(1)'
RUN npm --prefix ontology/web run build:managed

FROM --platform=linux/amd64 ${PYTHON_IMAGE} AS runtime
ARG PYTHON_IMAGE
ARG UV_IMAGE
ARG DRIVER_URL
ARG DRIVER_SHA256
ARG UNIXODBC_VERSION
ARG CA_CERTIFICATES_VERSION
ARG KRB5_VERSION
ARG ONTOLOGY_MANAGED_BUILD_ID
ARG ONTOLOGY_MANAGED_CONTRACT_FINGERPRINT
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_NO_CACHE=1 \
    UV_PROJECT_ENVIRONMENT=/app/ontology/.venv UV_PYTHON_DOWNLOADS=never \
    PATH=/app/ontology/.venv/bin:$PATH ONTOLOGY_MANAGED_ENABLED=false
COPY --from=uv /uv /usr/local/bin/uv
COPY ontology/managed/image-inputs.json ./ontology/managed/image-inputs.json
RUN python -c 'import json,os,re; p=json.load(open("ontology/managed/image-inputs.json")); fields={"python_image":"PYTHON_IMAGE","uv_image":"UV_IMAGE","driver_url":"DRIVER_URL","driver_sha256":"DRIVER_SHA256","unixodbc_version":"UNIXODBC_VERSION","ca_certificates_version":"CA_CERTIFICATES_VERSION","krb5_version":"KRB5_VERSION","build_id":"ONTOLOGY_MANAGED_BUILD_ID","contract_fingerprint":"ONTOLOGY_MANAGED_CONTRACT_FINGERPRINT"}; assert all(p[k]==os.environ[v] for k,v in fields.items()); assert all(re.fullmatch(".+@sha256:[0-9a-f]{64}",p[k]) for k in ("python_image","uv_image","node_image")); assert re.fullmatch("https://packages[.]microsoft[.]com/debian/12/prod/pool/main/m/msodbcsql18/msodbcsql18_18[.][0-9.-]+_amd64[.]deb",p["driver_url"])'
RUN apt-get update && apt-get install -y --no-install-recommends \
    unixodbc=${UNIXODBC_VERSION} odbcinst=${UNIXODBC_VERSION} \
    libodbc2=${UNIXODBC_VERSION} libodbcinst2=${UNIXODBC_VERSION} \
    ca-certificates=${CA_CERTIFICATES_VERSION} libgssapi-krb5-2=${KRB5_VERSION} \
    && rm -rf /var/lib/apt/lists/*
ADD --checksum=sha256:${DRIVER_SHA256} ${DRIVER_URL} /tmp/managed-driver.deb
RUN ACCEPT_EULA=Y dpkg -i /tmp/managed-driver.deb && rm /tmp/managed-driver.deb
COPY runtime/ontology ./ontology
COPY runtime/foundry ./foundry
RUN uv sync --project ontology --locked --extra cloud-pilot --no-dev --no-editable
RUN python -c 'import os,sys; sys.path.insert(0,"ontology"); from api.managed_app import wire_fingerprint; assert wire_fingerprint()==os.environ["ONTOLOGY_MANAGED_CONTRACT_FINGERPRINT"]'
COPY --from=web /app/ontology/web/dist-managed ./ontology/web/dist-managed
RUN python -c 'import hashlib,json,pathlib; p=json.load(open("ontology/managed/image-inputs.json")); raw=pathlib.Path("ontology/web/dist-managed/managed-build.json").read_bytes(); assert hashlib.sha256(raw).hexdigest()==p["asset_manifest_sha256"]; m={"format":"ontology-managed-image-v1","build_id":p["build_id"],"contract_fingerprint":p["contract_fingerprint"],"asset_manifest_sha256":p["asset_manifest_sha256"]}; pathlib.Path("ontology/managed/image-release.json").write_text(json.dumps(m,separators=(",",":"),sort_keys=True))'
# Build-only web inputs are not served or retained in the runtime image.
RUN rm -rf ontology/web/src ontology/web/managed && \
    groupadd --gid 10001 ontology-managed && \
    useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin ontology-managed && \
    chown -R root:root /app && chmod -R go-w /app
USER 10001:10001
EXPOSE 8000
CMD ["python", "ontology/managed_startup.py"]
