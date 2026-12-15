targetScope = 'resourceGroup'

// Only computed constraints enter this resource-free deployment. Dependencies
// force ARM's allowedValues checks before the witness resource graph can run.
@allowed([true])
param governmentCloud bool
@allowed([true])
param scopeValid bool
@allowed([true])
param namesValid bool
@allowed([true])
param reviewsValid bool
@allowed([true])
param imageValid bool
@allowed([true])
param administratorValid bool
@allowed([true])
param sshKeyValid bool
@allowed([true])
param networkValid bool
@allowed([true])
param addressingValid bool
@allowed([true])
param stateValid bool

output provisioningStatus string = (governmentCloud && scopeValid && namesValid && reviewsValid && imageValid && administratorValid && sshKeyValid && networkValid && addressingValid && stateValid) ? 'DECLARATIVE_VM_SHELL_ONLY_NOT_QUALIFIED' : 'BLOCKED_INVALID_INPUT'
