@export()
@sealed()
type Admission = {
  tenant_id: string
  oid: string
  person_ref: string
  catalogs: {
    *: ('editor' | 'reviewer' | 'publisher')[]
  }
  use_case_ids: string[]
}

@export()
@sealed()
@secure()
type RuntimeSettings = {
  trusted_proxy_cidrs: string[]
  tenant_id: string
  api_client_id: string
  spa_client_ids: string[]
  web_client_id: string
  sql_server: string
  sql_database: string
  schema_sha256: string
  validator_sha256: string
  migration_sha256: string
  admission_sha256: string
  admission: Admission[]
  target_qualification_ref: string
}
