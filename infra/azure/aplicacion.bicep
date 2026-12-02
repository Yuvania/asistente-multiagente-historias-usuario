// Container App de «Historias de Usuario». La despliega GitHub Actions (.github/workflows/desplegar-azure.yml)
// en cada versión, con la imagen nueva. Requiere infra/azure/base.bicep y las claves cargadas en Key Vault
// (scripts/azure/preparar.sh).
//
// Las claves NO pasan por aquí: la Container App las lee de Key Vault con su identidad administrada y las entrega
// a la aplicación como variables de entorno (mismos nombres que en Render, sin cambiar el código).

@description('Región. Central US, junto a la base de datos.')
param ubicacion string = 'centralus'

@description('Nombre de la Container App (también es el inicio de su dirección).')
param nombreAplicacion string = 'historias-de-usuario'

@description('Imagen a publicar: <registro>.azurecr.io/historias-de-usuario:<commit>.')
param imagen string

@description('Réplicas mínimas: 0 escala a cero cuando nadie la usa (gratis, despierta en unos segundos); 1 siempre encendida.')
@allowed([0, 1])
param replicasMinimas int = 0

@description('Nombre del recurso de Azure OpenAI (en este grupo).')
param openaiNombre string

@description('Nombre del servicio de Azure AI Search (en este grupo).')
param busquedaNombre string

@description('Nombre de la cuenta de almacenamiento de los documentos.')
param almacenamientoNombre string

@description('Id. de aplicación (cliente) del registro de Entra ID que usa el inicio de sesión.')
param entraClientId string

@description('Id. de objeto de la persona que entra como primer Administrador.')
param entraAdminInicialOid string

@description('Repositorio y rama que usa el tablero «Pruebas automatizadas».')
param githubRepositorio string
param githubRama string = 'main-azure'

@description('Valores sin secreto de la aplicación (los mismos de Render).')
param modeloPrincipal string = 'gpt-5.4-mini'
param modeloLiviano string = 'gpt-4.1-mini'
param modeloPrecioUsd string = '{"gpt-5.4-mini": {"input": 0.825, "output": 4.95, "cache": {"read": 0.0825}}, "gpt-4.1-mini": {"input": 0.40, "output": 1.60, "cache": {"read": 0.10}}}'
param presupuestoHistoriaUsd string = '1'
param presupuestoMensualUsd string = '5'
param sistemaRevisionDias string = '15'

// Mismos nombres que crea base.bicep.
var sufijo = take(uniqueString(resourceGroup().id), 8)
var nombre = {
  almacenClave: 'kv-hu-${sufijo}'
  registro: 'acrhu${sufijo}'
  entorno: 'cae-historias'
  identidadAplicacion: 'id-historias-aplicacion'
}

resource entorno 'Microsoft.App/managedEnvironments@2024-03-01' existing = {
  name: nombre.entorno
}

resource identidadAplicacion 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' existing = {
  name: nombre.identidadAplicacion
}

resource registro 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: nombre.registro
}

resource openai 'Microsoft.CognitiveServices/accounts@2023-05-01' existing = {
  name: openaiNombre
}

var urlAplicacion = 'https://${nombreAplicacion}.${entorno.properties.defaultDomain}'
var urlAlmacenClave = 'https://${nombre.almacenClave}${environment().suffixes.keyvaultDns}/secrets'

// Variable de entorno ← secreto de Key Vault (el nombre del secreto es el de la variable en minúsculas y con guiones).
var listaClave = [
  { variable: 'AZURE_OPENAI_API_KEY', secreto: 'azure-openai-api-key' }
  { variable: 'AZURE_SEARCH_API_KEY', secreto: 'azure-search-api-key' }
  { variable: 'AZURE_STORAGE_KEY', secreto: 'azure-storage-key' }
  { variable: 'APPLICATIONINSIGHTS_CONNECTION_STRING', secreto: 'applicationinsights-connection-string' }
  { variable: 'DATABASE_URL', secreto: 'database-url' }
  { variable: 'ENTRA_CLIENT_SECRET', secreto: 'entra-client-secret' }
  { variable: 'SESION_SECRETO', secreto: 'sesion-secreto' }
  { variable: 'REPOSITORIO_TOKEN_AZURE_DEVOPS', secreto: 'repositorio-token-azure-devops' }
  { variable: 'GITHUB_PRUEBAS_TOKEN', secreto: 'github-pruebas-token' }
]

var listaVariableClave = [for clave in listaClave: { name: clave.variable, secretRef: clave.secreto }]

var listaValor = [
  { name: 'APP_URL', value: urlAplicacion }
  { name: 'ENTRA_URL_BASE', value: urlAplicacion }
  { name: 'ANALISTA_PUBLICO', value: '1' }
  { name: 'ANALISTA_MCP_TRANSPORTE', value: 'memoria' }
  { name: 'ANALISTA_TURN_TIMEOUT_SECONDS', value: '300' }
  { name: 'AUTENTICACION', value: 'entra' }
  { name: 'ENTRA_TENANT_ID', value: tenant().tenantId }
  { name: 'ENTRA_CLIENT_ID', value: entraClientId }
  { name: 'ENTRA_ADMIN_INICIAL_OID', value: entraAdminInicialOid }
  { name: 'AZURE_OPENAI_AUTENTICACION', value: 'clave' }
  { name: 'AZURE_OPENAI_ENDPOINT', value: openai.properties.endpoint }
  { name: 'AZURE_OPENAI_MODELO', value: modeloPrincipal }
  { name: 'AZURE_OPENAI_MODELO_LIVIANO', value: modeloLiviano }
  { name: 'MODELO_PRECIO_USD', value: modeloPrecioUsd }
  { name: 'PRESUPUESTO_HISTORIA_USD', value: presupuestoHistoriaUsd }
  { name: 'PRESUPUESTO_MENSUAL_USD', value: presupuestoMensualUsd }
  { name: 'AZURE_SEARCH_ENDPOINT', value: 'https://${busquedaNombre}.search.windows.net' }
  { name: 'AZURE_STORAGE_ACCOUNT', value: almacenamientoNombre }
  { name: 'SISTEMA_REVISION_DIAS', value: sistemaRevisionDias }
  { name: 'GITHUB_PRUEBAS_REPOSITORIO', value: githubRepositorio }
  { name: 'GITHUB_PRUEBAS_RAMA', value: githubRama }
]

resource aplicacion 'Microsoft.App/containerApps@2024-03-01' = {
  name: nombreAplicacion
  location: ubicacion
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: { '${identidadAplicacion.id}': {} }
  }
  properties: {
    environmentId: entorno.id
    workloadProfileName: 'Consumption'
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: {
        external: true
        targetPort: 10000
        transport: 'auto'
        allowInsecure: false
      }
      registries: [
        { server: registro.properties.loginServer, identity: identidadAplicacion.id }
      ]
      secrets: [for clave in listaClave: {
        name: clave.secreto
        keyVaultUrl: '${urlAlmacenClave}/${clave.secreto}'
        identity: identidadAplicacion.id
      }]
    }
    template: {
      containers: [
        {
          name: 'aplicacion'
          image: imagen
          // Igual que el plan de Render (1 CPU y 2 GB).
          resources: { cpu: json('1.0'), memory: '2Gi' }
          env: concat(listaValor, listaVariableClave)
          probes: [
            {
              type: 'Startup'
              httpGet: { path: '/healthz', port: 10000 }
              initialDelaySeconds: 5
              periodSeconds: 5
              failureThreshold: 36 // hasta 3 minutos para arrancar
            }
            {
              type: 'Liveness'
              httpGet: { path: '/healthz', port: 10000 }
              periodSeconds: 30
              failureThreshold: 3
            }
          ]
        }
      ]
      scale: {
        minReplicas: replicasMinimas
        // Una sola réplica: el flujo de los agentes y la revisión del código corren dentro del proceso.
        maxReplicas: 1
        rules: [
          { name: 'http', http: { metadata: { concurrentRequests: '50' } } }
        ]
      }
    }
  }
}

output url string = urlAplicacion
output urlCallback string = '${urlAplicacion}/api/analista/sesion/callback'
