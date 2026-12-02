// Azure SQL Database para «Historias de Usuario»: servidor lógico + base en el plan Básico (DTU).
// Sale de la plantilla que generó el portal el 2 de diciembre de 2026, sin datos personales ni de la suscripción
// y sin las partes que no se usan (Defender, evaluación de vulnerabilidades, punto de conexión privado, ledger).
//
// Uso (Infraestructura):
//   az deployment group create -g <grupo> -f infra/azure/sql.bicep -p @infra/azure/sql.parametros.json \
//      -p administradorClave=<clave>      (la clave nunca va en el archivo de parámetros)

@description('Región. East US no tenía capacidad para SQL en la suscripción de prueba; se usó Central US.')
param ubicacion string = 'centralus'

@description('Nombre del servidor lógico (único en Azure): <nombre>.database.windows.net')
param servidorNombre string

@description('Nombre de la base de datos.')
param baseNombre string = 'historias-usuario'

@description('Usuario administrador de SQL.')
param administradorUsuario string

@secure()
@description('Clave del administrador de SQL. Se pasa al desplegar; luego vive solo en Key Vault o en el hospedaje.')
param administradorClave string

@description('Administrador de Microsoft Entra: correo o nombre que se muestra.')
param entraAdministradorNombre string

@description('Id. de objeto (OID) del administrador de Microsoft Entra.')
param entraAdministradorOid string

@description('Plan: Basic (5 DTU, 2 GB, US$4,99/mes) para el prototipo; Standard/S0 si hace falta más.')
@allowed(['Basic', 'Standard'])
param plan string = 'Basic'

@description('Nombre del SKU dentro del plan: Basic, S0, S1...')
param sku string = 'Basic'

@description('Tamaño máximo en bytes (2 GB en Basic).')
param tamanoMaximoBytes int = 2147483648

@description('IP pública de quien administra (vacío: no se agrega la regla).')
param ipAdministracion string = ''

@description('Permitir que los servicios de Azure se conecten (Render o Container Apps fuera de una red privada).')
param permitirServiciosAzure bool = true

resource servidor 'Microsoft.Sql/servers@2023-08-01' = {
  name: servidorNombre
  location: ubicacion
  properties: {
    version: '12.0'
    minimalTlsVersion: '1.2'
    publicNetworkAccess: 'Enabled'
    administratorLogin: administradorUsuario
    administratorLoginPassword: administradorClave
    administrators: {
      administratorType: 'ActiveDirectory'
      login: entraAdministradorNombre
      sid: entraAdministradorOid
      tenantId: subscription().tenantId
      azureADOnlyAuthentication: false
      principalType: 'User'
    }
  }
}

resource base 'Microsoft.Sql/servers/databases@2023-08-01' = {
  parent: servidor
  name: baseNombre
  location: ubicacion
  sku: {
    name: sku
    tier: plan
  }
  properties: {
    // Todo el texto de la aplicación es NVARCHAR: la intercalación no limita las tildes ni la «ñ».
    collation: 'SQL_Latin1_General_CP1_CI_AS'
    maxSizeBytes: tamanoMaximoBytes
    zoneRedundant: false
    requestedBackupStorageRedundancy: 'Local'
  }
}

resource reglaServiciosAzure 'Microsoft.Sql/servers/firewallRules@2023-08-01' = if (permitirServiciosAzure) {
  parent: servidor
  name: 'AllowAllWindowsAzureIps'
  properties: {
    startIpAddress: '0.0.0.0'
    endIpAddress: '0.0.0.0'
  }
}

resource reglaAdministracion 'Microsoft.Sql/servers/firewallRules@2023-08-01' = if (!empty(ipAdministracion)) {
  parent: servidor
  name: 'Administracion'
  properties: {
    startIpAddress: ipAdministracion
    endIpAddress: ipAdministracion
  }
}

@description('Servidor para DATABASE_URL: mssql://USUARIO:CLAVE@<este valor>:1433/<base>')
output servidorFqdn string = servidor.properties.fullyQualifiedDomainName
output baseNombre string = base.name
