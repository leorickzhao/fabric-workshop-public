@description('管理员批准的全球云区域。')
param location string

@description('新建教学资源前缀。')
param workloadName string

@description('此模板创建的 Event Hubs namespace ID，不读取 keys。')
param namespaceResourceId string

@description('新建教学 VNet 的无重叠 CIDR。')
param vnetAddressPrefix string

@description('private endpoint 子网 CIDR。')
param endpointSubnetPrefix string

@description('教学资源标签。')
param tags object

var subnetName = 'snet-private-endpoints'

resource network 'Microsoft.Network/virtualNetworks@2025-01-01' = {
  name: 'vnet-${workloadName}'
  location: location
  tags: tags
  properties: {
    addressSpace: {
      addressPrefixes: [vnetAddressPrefix]
    }
    subnets: [
      {
        name: subnetName
        properties: {
          addressPrefix: endpointSubnetPrefix
          privateEndpointNetworkPolicies: 'Disabled'
        }
      }
    ]
  }
}

resource zone 'Microsoft.Network/privateDnsZones@2024-06-01' = {
  name: 'privatelink.servicebus.windows.net'
  location: 'global'
  tags: tags
}

resource link 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2024-06-01' = {
  parent: zone
  name: 'link-${workloadName}'
  location: 'global'
  properties: {
    registrationEnabled: false
    virtualNetwork: {
      id: network.id
    }
  }
}

resource endpoint 'Microsoft.Network/privateEndpoints@2025-01-01' = {
  name: 'pe-${workloadName}-eventhubs'
  location: location
  tags: tags
  properties: {
    subnet: {
      id: resourceId('Microsoft.Network/virtualNetworks/subnets', network.name, subnetName)
    }
    privateLinkServiceConnections: [
      {
        name: 'eventhubs-namespace'
        properties: {
          privateLinkServiceId: namespaceResourceId
          groupIds: ['namespace']
        }
      }
    ]
  }
}

resource dnsGroup 'Microsoft.Network/privateEndpoints/privateDnsZoneGroups@2025-01-01' = {
  parent: endpoint
  name: 'default'
  properties: {
    privateDnsZoneConfigs: [
      {
        name: 'eventhubs'
        properties: {
          privateDnsZoneId: zone.id
        }
      }
    ]
  }
}

output virtualNetworkId string = network.id
output privateEndpointId string = endpoint.id
