targetScope = 'resourceGroup'

@allowed([true])
param governmentCloud bool
@allowed([true])
param scopeValid bool
@allowed([true])
param namesValid bool
@allowed([true])
param imageValid bool
@allowed([true])
param ingressValid bool
@allowed([true])
param configurationValid bool
@allowed([true])
param startupValid bool

output provisioningStatus string = (governmentCloud && scopeValid && namesValid && imageValid && ingressValid && configurationValid && startupValid) ? 'SYNTHETIC_PILOT_DECLARATIVE_CANDIDATE_NOT_QUALIFIED' : 'BLOCKED_INVALID_INPUT'
