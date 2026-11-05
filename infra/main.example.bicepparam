using './main.bicep'

// 仅供离线编译；eastasia 是匿名语法示例，不是已批准/已验证的部署区域。
// 部署前复制为忽略的 *.local.bicepparam，明确区域、SKU、费用与专用资源名。
param location = 'eastasia'
param workloadName = 'ccworkshop'
param throughputUnits = 1
param partitionCount = 2
param retentionHours = 24
param zoneRedundant = false
param vnetAddressPrefix = '10.77.0.0/16'
param endpointSubnetPrefix = '10.77.1.0/24'
