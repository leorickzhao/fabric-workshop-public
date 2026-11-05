targetScope = 'resourceGroup'

@description('部署前由管理员明确选择的全球商业云区域；本模板不会选择订阅。')
param location string

@description('新建的专用教学资源前缀，不用于改写已有共享资源。')
@minLength(3)
@maxLength(16)
param workloadName string = 'ccworkshop'

@description('可覆盖的全局唯一 Event Hubs namespace 名；需在线检查可用性。')
@minLength(6)
@maxLength(50)
param namespaceName string = 'evhns-${workloadName}-${uniqueString(resourceGroup().id)}'

@description('Standard 固定吞吐单元；1 仅为离线示例，不保证全班并发。')
@minValue(1)
@maxValue(20)
param throughputUnits int = 1

@description('每个 hub 的分区数；上线前按吞吐/消费者设计确认。')
@minValue(1)
@maxValue(32)
param partitionCount int = 2

@description('Standard 保留小时，24–168；存储和费用须确认。')
@minValue(24)
@maxValue(168)
param retentionHours int = 24

@description('新建教学 VNet 地址空间，需与组织网络避免重叠。')
param vnetAddressPrefix string = '10.77.0.0/16'

@description('新建 private endpoint 子网地址范围。')
param endpointSubnetPrefix string = '10.77.1.0/24'

@description('显式批准且区域支持后才启用可用区冗余；离线模板不验证区域。')
param zoneRedundant bool = false

@description('匿名资源标签；不得填入 secret、学员姓名或敏感项目数据。')
param tags object = {
  workload: 'cc-retail-workshop'
  environment: 'training'
}

module messaging 'modules/eventhubs.bicep' = {
  name: 'telemetry-messaging'
  params: {
    location: location
    namespaceName: namespaceName
    throughputUnits: throughputUnits
    partitionCount: partitionCount
    retentionHours: retentionHours
    zoneRedundant: zoneRedundant
    tags: tags
  }
}

module networking 'modules/private-network.bicep' = {
  name: 'telemetry-private-network'
  params: {
    location: location
    workloadName: workloadName
    namespaceResourceId: messaging.outputs.namespaceResourceId
    vnetAddressPrefix: vnetAddressPrefix
    endpointSubnetPrefix: endpointSubnetPrefix
    tags: tags
  }
}

@description('非秘密 FQDN；仍需要正确的私有 DNS、路由、Entra 身份与 RBAC。')
output fullyQualifiedNamespace string = messaging.outputs.fullyQualifiedNamespace
output namespaceResourceId string = messaging.outputs.namespaceResourceId
output eventHubNames array = messaging.outputs.eventHubNames
output consumerGroupName string = messaging.outputs.consumerGroupName
output virtualNetworkId string = networking.outputs.virtualNetworkId
output privateEndpointId string = networking.outputs.privateEndpointId
