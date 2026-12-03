# Despliegue en Azure Container Apps

La aplicación (interfaz y backend) corre en **Azure Container Apps**. Las claves viven en **Azure Key Vault** y la aplicación las lee con su **identidad administrada**. **GitHub Actions** construye la imagen, la sube a **Azure Container Registry** y publica la versión. Entra a Azure por **OIDC** (credencial federada), así que GitHub no guarda ninguna clave.

```
push a main-azure → CI (pruebas, SQL Server, Bicep) → desplegar-azure.yml
   → imagen en Azure Container Registry → infra/azure/aplicacion.bicep → Azure Container Apps
                                                        ↑ claves desde Key Vault (identidad administrada)
```

| Pieza | Archivo | Quién la aplica |
|---|---|---|
| Base: Key Vault, Container Registry, entorno, identidades y roles | `infra/azure/base.bicep` | Una vez, `scripts/azure/preparar.sh` en Cloud Shell |
| La Container App (imagen, variables, referencias a Key Vault, escala) | `infra/azure/aplicacion.bicep` y `aplicacion.parametros.json` | GitHub Actions en cada versión |
| Claves | Key Vault (nunca en el repositorio ni en GitHub) | `scripts/azure/preparar.sh` |
| Despliegue | `.github/workflows/desplegar-azure.yml` (lo llama `feature003-ci.yml`) | Automático con cada push a `main-azure` |

## Primera vez (unos 30 minutos)

1. **Directiva de la suscripción.** En *Directiva › Asignaciones › solo-recursos-gratuitos › Editar asignación › Parámetros*, agregue a los tipos permitidos:
   - `Microsoft.App/managedEnvironments`
   - `Microsoft.App/containerApps`
   - `Microsoft.ContainerRegistry/registries`
   - `Microsoft.KeyVault/vaults`
   - `Microsoft.ManagedIdentity/userAssignedIdentities`

   La directiva tarda unos minutos en aplicarse.
2. **Presupuesto.** Súbalo a US$20 al mes, porque Container Registry Basic cuesta unos US$5.
3. **Azure Cloud Shell (Bash)**, con la cuenta Propietaria:
   ```bash
   git clone https://github.com/Yuvania/asistente-multiagente-historias-usuario.git
   cd asistente-multiagente-historias-usuario && git checkout main-azure
   bash scripts/azure/preparar.sh <grupo-de-recursos>
   ```
   - Toma solas las claves de Azure OpenAI, AI Search, Storage y Application Insights, y genera `SESION_SECRETO`.
   - Pide, sin mostrarlas, `DATABASE_URL`, el secreto de Entra ID, el token de Azure DevOps y el token de GitHub para las pruebas.
   - Agrega la nueva dirección de regreso en el registro de Entra ID.
   - Al final muestra las variables para GitHub.
4. **GitHub.**
   - En *Settings › Environments* cree el ambiente **`produccion`**.
   - En *Settings › Secrets and variables › Actions › Variables* agregue las 6 variables que mostró el script: `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `AZURE_GRUPO`, `ENTRA_CLIENT_ID` y `ENTRA_ADMIN_INICIAL_OID`. No son secretos.
5. **Primer despliegue.** En *Actions › Feature 003 CI*, abra la última ejecución de `main-azure` y elija **Re-run all jobs**. Al final, el resumen del job «desplegar-azure» muestra la dirección (`https://historias-de-usuario.<dominio>.centralus.azurecontainerapps.io`).
6. **Probar.** Entre con Microsoft, cree una HU y revise *Mantenimiento › Observabilidad*. La base de datos no cambia: su firewall ya permite los servicios de Azure.

Desde ahí, cada push a `main-azure` con las pruebas en verde se publica solo. Render puede seguir encendido como respaldo hasta que se decida apagarlo.

## Escala y costo

- **Réplicas mínimas 0 (por omisión):** cuando nadie la usa, la aplicación se apaga y no cobra. La primera visita después de unos minutos sin uso tarda en despertar (unos 20 a 40 segundos). Cada mes, las primeras 180.000 vCPU-segundos y 360.000 GiB-segundos son gratis: unas 50 horas de uso con 1 CPU y 2 GB.
- **Día de una presentación:** déjela siempre encendida y, al terminar, vuelva a 0. El despliegue automático respeta el valor que tenga.
  ```bash
  az containerapp update -g <grupo> -n historias-de-usuario --min-replicas 1   # encendida
  az containerapp update -g <grupo> -n historias-de-usuario --min-replicas 0   # vuelve a escalar a cero
  ```
- **Una sola réplica como máximo:** el flujo de los agentes y la revisión del código corren dentro del proceso.
- Log Analytics tiene un tope de 0,1 GB al día.

## Rotar claves

1. Regenere la clave en su servicio (Azure OpenAI, AI Search, Storage, SQL, Entra ID, Azure DevOps o GitHub).
2. En Cloud Shell ejecute `bash scripts/azure/preparar.sh <grupo> --reemplazar`. Toma de nuevo las claves de Azure y vuelve a pedir las que se escriben.
3. El script reinicia la aplicación para que use las claves nuevas. No hace falta desplegar.

## Si algo falla

| Síntoma | Qué revisar |
|---|---|
| El job «desplegar-azure» no aparece o se omite | Faltan las variables de GitHub o el ambiente `produccion` |
| `AADSTS700213` o no encuentra la credencial federada | El ambiente se llama distinto de `produccion`, el repositorio cambió de nombre o GitHub envía la identidad con id. inmutables (`repo:dueño@id/nombre@id:…`): vuelva a ejecutar el script, que registra los dos formatos |
| La revisión no arranca: «secret … not found» | Falta un secreto en Key Vault: vuelva a ejecutar el script |
| `RequestDisallowedByPolicy` | Falta un tipo en la directiva (paso 1) |
| No inicia sesión: «redirect URI mismatch» | La dirección de regreso no está en Entra ID (el script la agrega; revise *Registros de aplicaciones › Autenticación*) |
| Faltan datos (por ejemplo, un solo sistema y ninguna HU) | `DATABASE_URL` sin `/<base>` al final: SQL Server conecta a `master`. Corrija el secreto en Key Vault y ejecute el script (vuelve a leer las claves y reinicia). Después, borre las tablas que la aplicación creó en `master` |
| Lento al entrar | Estaba en cero y está despertando; para una presentación use 1 réplica mínima |

Los registros de la aplicación están en *Container Apps › historias-de-usuario › Supervisión › Secuencia de registro*, y las trazas siguen en Application Insights.

## Lo que falta para producción

- **Azure Pipelines** en lugar de GitHub Actions. Requiere la capacidad gratuita aprobada para la organización de Azure DevOps. Se reutilizan los mismos Bicep, Key Vault e identidades.
- **Conexión sin claves:** la identidad administrada entra directo a Azure OpenAI, AI Search, Storage y SQL, y las claves desaparecen de Key Vault.
- AI Search Basic (con garantía de servicio, SLA) y alertas de Azure Monitor.
