targetScope = 'resourceGroup'

// ARM validates allowedValues on this nested deployment before dependent
// resources can run. Callers compute these values; they are not approval inputs.
// Callers use compile-time any() for dynamic booleans because Bicep otherwise
// requires a literal true. ARM still receives and validates the actual boolean.
@allowed([true])
param namesValid bool

@allowed([true])
param peerDistinct bool

@allowed([true])
param skuConsistent bool

@allowed([true])
param keyReferenceValid bool

@allowed([true])
param governmentCloud bool

output provisioningStatus string = (namesValid && peerDistinct && skuConsistent && keyReferenceValid && governmentCloud) ? 'PROVISIONING_ONLY_NOT_QUALIFIED' : 'BLOCKED_INVALID_INPUT'
