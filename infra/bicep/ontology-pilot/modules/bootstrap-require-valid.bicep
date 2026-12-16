targetScope = 'subscription'

@allowed([true])
param governmentCloud bool
@allowed([true])
param scopeValid bool
@allowed([true])
param namesValid bool
@allowed([true])
param locationsValid bool

output inputsAdmitted bool = governmentCloud && scopeValid && namesValid && locationsValid
