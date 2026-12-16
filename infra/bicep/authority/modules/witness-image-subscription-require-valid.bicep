targetScope = 'subscription'

// Computed constraints must pass before the entry can create its resource group.
@allowed([true])
param governmentCloud bool
@allowed([true])
param scopeValid bool
@allowed([true])
param namesValid bool
@allowed([true])
param sourceImageValid bool
@allowed([true])
param identifierValid bool

output provisioningStatus string = (governmentCloud && scopeValid && namesValid && sourceImageValid && identifierValid) ? 'DECLARATIVE_CANDIDATE_IMAGE_ONLY_NOT_QUALIFIED' : 'BLOCKED_INVALID_INPUT'
