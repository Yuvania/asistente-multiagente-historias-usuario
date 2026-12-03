// Base de «Historias de Usuario» en Azure Container Apps. Se despliega UNA vez, con permisos de Propietario,
// desde scripts/azure/preparar.sh. Crea lo que no cambia con cada versión de la aplicación:
//   - Key Vault (con RBAC): guarda las claves; nadie las escribe en el repositorio ni en GitHub.
//   - Azure Container Registry (Basic): guarda la imagen de la aplicación.
//   - Log Analytics + entorno de Container Apps (plan de consumo, puede escalar a cero).
//   - Identidad de la aplicación: lee las claves de Key Vault y descarga la imagen.
//   - Identidad de despliegue: GitHub Actions entra a Azure con ella por OIDC (credencial federada, sin clave)
//     y solo desde el ambiente «produccion» del repositorio.
// La Container App la crea y actualiza infra/azure/aplicacion.bicep en cada despliegue.

@description('Región. Central US, junto a la base de datos.')
param ubicacion string = 'centralus'

@description('Repositorio de GitHub que despliega (propietario/nombre).')
param githubRepositorio string

@description('Ambiente de GitHub Actions autorizado para desplegar.')
param githubAmbiente string = 'produccion'

@description('Id. numérico de la cuenta dueña del repositorio en GitHub. Algunos repositorios envían la identidad con los id. inmutables (repo:dueño@id/nombre@id:...). Vacío para omitir.')
param githubPropietarioId string = ''

@description('Id. numérico del repositorio en GitHub (ver githubPropietarioId).')
param githubRepositorioId string = ''

@description('Id. de objeto de quien administra las claves (recibe «Key Vault Secrets Officer»). Vacío para omitir.')
param administradoraOid string = ''

@description('Tope diario de registros en Log Analytics (GB) para no gastar de más.')
param topeRegistroGb string = '0.1'

var sufijo = take(uniqueString(resourceGroup().id), 8)
var nombre = {
  almacenClave: 'kv-hu-${sufijo}'
  registro: 'acrhu${sufijo}'
  registroLog: 'log-historias-${sufijo}'
  entorno: 'cae-historias'
  identidadAplicacion: 'id-historias-aplicacion'
  identidadDespliegue: 'id-historias-despliegue'
}

// Roles integrados de Azure (identificadores fijos).
var rol = {
  acrPull: '7f951dda-4ed3-4680-a7ca-43fe172d538d'
  acrPush: '8311e382-0749-4cb8-b61a-304f252e45ec'
  lectorClave: '4633458b-17de-408a-b874-0445c86b69e6' // Key Vault Secrets User
  administradorClave: 'b86a8fe4-44ce-4948-aee5-eccb2c155cd7' // Key Vault Secrets Officer
  colaborador: 'b24988ac-6180-42a0-ab88-20f7382dd24c' // Contributor
}

resource identidadAplicacion 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: nombre.identidadAplicacion
  location: ubicacion
}

resource identidadDespliegue 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: nombre.identidadDespliegue
  location: ubicacion
}

resource credencialGithub 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = {
  parent: identidadDespliegue
  name: 'github-${githubAmbiente}'
  properties: {
    issuer: 'https://token.actions.githubusercontent.com'
    subject: 'repo:${githubRepositorio}:environment:${githubAmbiente}'
    audiences: ['api://AzureADTokenExchange']
  }
}

// Misma identidad con los id. inmutables de GitHub. Las credenciales de una identidad se crean de a una.
var partesRepositorio = split(githubRepositorio, '/')
resource credencialGithubInmutable 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = if (!empty(githubPropietarioId) && !empty(githubRepositorioId)) {
  parent: identidadDespliegue
  name: 'github-${githubAmbiente}-id'
  dependsOn: [credencialGithub]
  properties: {
    issuer: 'https://token.actions.githubusercontent.com'
    subject: 'repo:${partesRepositorio[0]}@${githubPropietarioId}/${partesRepositorio[1]}@${githubRepositorioId}:environment:${githubAmbiente}'
    audiences: ['api://AzureADTokenExchange']
  }
}

resource almacenClave 'Microsoft.KeyVault/vaults@2023-07-01' = {
  name: nombre.almacenClave
  location: ubicacion
  properties: {
    tenantId: tenant().tenantId
    sku: { family: 'A', name: 'standard' }
    enableRbacAuthorization: true
    enableSoftDelete: true
    softDeleteRetentionInDays: 7
    publicNetworkAccess: 'Enabled'
  }
}

resource registro 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: nombre.registro
  location: ubicacion
  sku: { name: 'Basic' }
  properties: {
    adminUserEnabled: false
  }
}

resource registroLog 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: nombre.registroLog
  location: ubicacion
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: 30
    workspaceCapping: { dailyQuotaGb: json(topeRegistroGb) }
  }
}

resource entorno 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: nombre.entorno
  location: ubicacion
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: registroLog.properties.customerId
        sharedKey: registroLog.listKeys().primarySharedKey
      }
    }
    workloadProfiles: [
      { name: 'Consumption', workloadProfileType: 'Consumption' }
    ]
  }
}

// La aplicación: lee las claves y descarga la imagen. Nada más.
resource aplicacionLeeClave 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(almacenClave.id, identidadAplicacion.id, rol.lectorClave)
  scope: almacenClave
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', rol.lectorClave)
    principalId: identidadAplicacion.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource aplicacionDescargaImagen 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(registro.id, identidadAplicacion.id, rol.acrPull)
  scope: registro
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', rol.acrPull)
    principalId: identidadAplicacion.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

// El despliegue: sube la imagen y actualiza la Container App del grupo. No puede asignar roles ni leer claves.
resource desplieguePublicaImagen 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(registro.id, identidadDespliegue.id, rol.acrPush)
  scope: registro
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', rol.acrPush)
    principalId: identidadDespliegue.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource despliegueColabora 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(resourceGroup().id, identidadDespliegue.id, rol.colaborador)
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', rol.colaborador)
    principalId: identidadDespliegue.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

// Quien administra puede cargar y rotar las claves en Key Vault.
resource administradoraCargaClave 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (!empty(administradoraOid)) {
  name: guid(almacenClave.id, administradoraOid, rol.administradorClave)
  scope: almacenClave
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', rol.administradorClave)
    principalId: administradoraOid
    principalType: 'User'
  }
}

output almacenClave string = almacenClave.name
output registro string = registro.name
output entorno string = entorno.name
output dominioEntorno string = entorno.properties.defaultDomain
output identidadDespliegueClientId string = identidadDespliegue.properties.clientId
