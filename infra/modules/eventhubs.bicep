@description('管理员批准的全球云区域。')
param location string

@description('全局唯一 namespace 名，6–50 字符，字母开头、字母数字结尾。')
@minLength(6)
@maxLength(50)
param namespaceName string

@description('Standard 固定 TU，无自动扩容；部署前核对费用。')
@minValue(1)
@maxValue(20)
param throughputUnits int

@description('每个 hub 分区数。')
@minValue(1)
@maxValue(32)
param partitionCount int

@description('事件保留小时。')
@minValue(24)
@maxValue(168)
param retentionHours int

@description('可用区冗余由区域与成本批准决定。')
param zoneRedundant bool

@description('教学资源标签。')
param tags object

var hubNames = ['cc-fridge-telemetry', 'cc-truck-telemetry']
var consumerGroup = 'cg-eventstream'

resource telemetry 'Microsoft.EventHub/namespaces@2024-01-01' = {
  name: namespaceName
  location: location
  tags: tags
  identity: {
    type: 'SystemAssigned'
  }
  sku: {
    name: 'Standard'
    tier: 'Standard'
    capacity: throughputUnits
  }
  properties: {
    minimumTlsVersion: '1.2'
    publicNetworkAccess: 'Disabled'
    disableLocalAuth: true
    isAutoInflateEnabled: false
    zoneRedundant: zoneRedundant
  }
}

resource hubs 'Microsoft.EventHub/namespaces/eventhubs@2024-01-01' = [for hub in hubNames: {
  parent: telemetry
  name: hub
  properties: {
    partitionCount: partitionCount
    retentionDescription: {
      cleanupPolicy: 'Delete'
      retentionTimeInHours: retentionHours
    }
  }
}]

resource consumers 'Microsoft.EventHub/namespaces/eventhubs/consumergroups@2024-01-01' = [for (hub, index) in hubNames: {
  parent: hubs[index]
  name: consumerGroup
  properties: {
    userMetadata: 'Dedicated classroom Eventstream consumer; not an authorization boundary.'
  }
}]

output namespaceResourceId string = telemetry.id
output fullyQualifiedNamespace string = '${telemetry.name}.servicebus.windows.net'
output eventHubNames array = hubNames
output consumerGroupName string = consumerGroup
