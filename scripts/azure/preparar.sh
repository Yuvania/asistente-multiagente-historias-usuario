#!/usr/bin/env bash
# Prepara Azure para publicar «Historias de Usuario» en Azure Container Apps. Se ejecuta en Azure Cloud Shell (Bash),
# desde la raíz del repositorio, con una cuenta Propietaria del grupo de recursos:
#
#   bash scripts/azure/preparar.sh <grupo>                 primera vez (o para volver a aplicar la base)
#   bash scripts/azure/preparar.sh <grupo> --reemplazar    después de rotar claves: vuelve a pedir las que se escriben
#
# Qué hace (se puede repetir sin romper nada):
#   1. Despliega infra/azure/base.bicep: Key Vault, Container Registry, entorno, identidades y roles.
#   2. Carga las claves en Key Vault. Las de Azure (OpenAI, AI Search, Storage, Application Insights) las toma
#      sola de cada recurso; las demás las pide sin mostrarlas en pantalla. Nunca las escribe en archivos.
#   3. Agrega la dirección de regreso de la Container App al registro de Entra ID.
#   4. Muestra las variables (no secretas) que van en GitHub › Settings › Secrets and variables › Actions › Variables.
#   5. Si la aplicación ya existe, la reinicia para que tome las claves nuevas.
set -euo pipefail

GRUPO="${1:?Uso: bash scripts/azure/preparar.sh <grupo> [--reemplazar]}"
REEMPLAZAR="${2:-}"
PARAMETROS="infra/azure/aplicacion.parametros.json"
APLICACION="historias-de-usuario"
REGISTRO_ENTRA="historias-de-usuario"

[[ -f infra/azure/base.bicep && -f "$PARAMETROS" ]] || { echo "Ejecútelo desde la raíz del repositorio."; exit 1; }
az config set extension.use_dynamic_install=yes_without_prompt --only-show-errors >/dev/null

paso() { printf '\n== %s\n' "$1"; }
parametro() { jq -r ".parameters.$1.value" "$PARAMETROS"; }

paso "1/5 Cuenta y suscripción"
SUSCRIPCION="$(az account show --query id -o tsv)"
INQUILINO="$(az account show --query tenantId -o tsv)"
YO="$(az ad signed-in-user show --query id -o tsv)"
REPOSITORIO="$(parametro githubRepositorio)"
echo "Suscripción: $(az account show --query name -o tsv) · grupo: $GRUPO · repositorio: $REPOSITORIO"
for proveedor in Microsoft.App Microsoft.ContainerRegistry Microsoft.KeyVault Microsoft.ManagedIdentity Microsoft.OperationalInsights; do
  az provider register --namespace "$proveedor" --wait -o none
done
echo "Proveedores de recursos registrados."

paso "2/5 Base: Key Vault, Container Registry, entorno e identidades (tarda unos minutos)"
# GitHub puede enviar la identidad con los id. inmutables de la cuenta y del repositorio: se registran los dos formatos.
DATOS_REPOSITORIO="$(curl -fsS "https://api.github.com/repos/$REPOSITORIO" || true)"
PROPIETARIO_ID="$(jq -r '.owner.id // empty' <<<"$DATOS_REPOSITORIO" 2>/dev/null || true)"
REPOSITORIO_ID="$(jq -r '.id // empty' <<<"$DATOS_REPOSITORIO" 2>/dev/null || true)"
[[ -n "$REPOSITORIO_ID" ]] || echo "  (No se leyeron los id. del repositorio en GitHub: solo se registra el formato clásico.)"
az deployment group create -g "$GRUPO" -n historias-base -f infra/azure/base.bicep \
  -p githubRepositorio="$REPOSITORIO" administradoraOid="$YO" \
     githubPropietarioId="$PROPIETARIO_ID" githubRepositorioId="$REPOSITORIO_ID" -o none
salida() { az deployment group show -g "$GRUPO" -n historias-base --query "properties.outputs.$1.value" -o tsv; }
ALMACEN="$(salida almacenClave)"
DOMINIO="$(salida dominioEntorno)"
CLIENTE_DESPLIEGUE="$(salida identidadDespliegueClientId)"
URL="https://$APLICACION.$DOMINIO"
echo "Key Vault: $ALMACEN · registro: $(salida registro) · dirección futura: $URL"

paso "3/5 Claves en Key Vault"
existe() { az keyvault secret show --vault-name "$ALMACEN" -n "$1" --query id -o tsv >/dev/null 2>&1; }
guardar() {
  # El permiso recién asignado puede tardar unos minutos en aplicarse: se reintenta.
  local nombre="$1" valor="$2" intento
  [[ -n "$valor" ]] || { echo "  ✗ $nombre: no se obtuvo el valor (revise el nombre del recurso en $PARAMETROS)."; exit 1; }
  for intento in 1 2 3 4 5 6 7 8 9 10; do
    if az keyvault secret set --vault-name "$ALMACEN" -n "$nombre" --value "$valor" -o none 2>/dev/null; then
      echo "  ✓ $nombre"; return 0
    fi
    echo "  … esperando el permiso sobre Key Vault ($intento/10)"; sleep 20
  done
  echo "  ✗ No se pudo guardar $nombre. Revise que su cuenta tenga «Key Vault Secrets Officer»."; exit 1
}
pedir() {
  local nombre="$1" descripcion="$2" patron="${3:-.}" valor=""
  if existe "$nombre" && [[ "$REEMPLAZAR" != "--reemplazar" ]]; then echo "  = $nombre (ya existe)"; return 0; fi
  while true; do
    read -rsp "  $descripcion: " valor; echo
    [[ -n "$valor" && "$valor" =~ $patron ]] && break
    echo "  ✗ El valor no tiene el formato esperado. Intente de nuevo."
  done
  guardar "$nombre" "$valor"
}

# Las de Azure se leen del recurso: si se regeneran en el portal, basta con volver a ejecutar el script.
guardar azure-openai-api-key "$(az cognitiveservices account keys list --only-show-errors -g "$GRUPO" -n "$(parametro openaiNombre)" --query key1 -o tsv)"
guardar azure-search-api-key "$(az search admin-key show --only-show-errors -g "$GRUPO" --service-name "$(parametro busquedaNombre)" --query primaryKey -o tsv)"
guardar azure-storage-key "$(az storage account keys list --only-show-errors -g "$GRUPO" -n "$(parametro almacenamientoNombre)" --query '[0].value' -o tsv)"
guardar applicationinsights-connection-string "$(az monitor app-insights component show --only-show-errors -g "$GRUPO" --query '[0].connectionString' -o tsv)"

if ! existe sesion-secreto || [[ "$REEMPLAZAR" == "--reemplazar" ]]; then
  guardar sesion-secreto "$(openssl rand -hex 32)"
else
  echo "  = sesion-secreto (ya existe)"
fi

# Debe terminar en /<base>: sin ella, SQL Server conecta a «master» y la aplicación crea ahí sus tablas.
pedir database-url "DATABASE_URL completa (mssql://usuario:clave@servidor:1433/base)" '^mssql://[^:]+:.+@[^/]+:[0-9]+/[A-Za-z0-9_-]+$'
pedir entra-client-secret "Secreto de cliente de Entra ID (ENTRA_CLIENT_SECRET)"
pedir repositorio-token-azure-devops "Token de Azure DevOps con Code › Read (REPOSITORIO_TOKEN_AZURE_DEVOPS)"
pedir github-pruebas-token "Token de GitHub para las pruebas automatizadas (GITHUB_PRUEBAS_TOKEN)"

paso "4/5 Inicio de sesión: dirección de regreso en Entra ID"
CALLBACK="$URL/api/analista/sesion/callback"
ENTRA_CLIENT_ID="$(az ad app list --display-name "$REGISTRO_ENTRA" --query '[0].appId' -o tsv)"
if [[ -z "$ENTRA_CLIENT_ID" ]]; then
  echo "  No se encontró el registro «$REGISTRO_ENTRA». Agregue a mano esta dirección (Web): $CALLBACK"
else
  mapfile -t LISTA_REDIRECCION < <(az ad app show --id "$ENTRA_CLIENT_ID" --query 'web.redirectUris[]' -o tsv)
  if printf '%s\n' "${LISTA_REDIRECCION[@]}" | grep -qxF "$CALLBACK"; then
    echo "  = ya estaba registrada"
  else
    az ad app update --id "$ENTRA_CLIENT_ID" --web-redirect-uris "${LISTA_REDIRECCION[@]}" "$CALLBACK"
    echo "  ✓ agregada: $CALLBACK"
  fi
fi

paso "5/5 Variables para GitHub (no son secretas)"
read -rp "  Id. de objeto del primer Administrador (ENTRA_ADMIN_INICIAL_OID, el mismo de Render): " ADMIN_OID
cat <<FIN

  En GitHub › Settings › Environments › New environment, cree «produccion».
  Luego, en GitHub › Settings › Secrets and variables › Actions › Variables › New repository variable:

    AZURE_CLIENT_ID          $CLIENTE_DESPLIEGUE
    AZURE_TENANT_ID          $INQUILINO
    AZURE_SUBSCRIPTION_ID    $SUSCRIPCION
    AZURE_GRUPO              $GRUPO
    ENTRA_CLIENT_ID          ${ENTRA_CLIENT_ID:-<Id. de aplicación del registro de Entra>}
    ENTRA_ADMIN_INICIAL_OID  $ADMIN_OID

  Después: cada push a main-azure con las pruebas en verde se publica solo. Para publicar sin cambios,
  GitHub › Actions › «Feature 003 CI» › última ejecución de main-azure › Re-run all jobs.
  La aplicación quedará en: $URL
FIN

if az containerapp show -g "$GRUPO" -n "$APLICACION" -o none 2>/dev/null; then
  # Container Apps guarda el valor de Key Vault hasta 30 minutos: se vuelven a declarar las referencias para que
  # lea las versiones nuevas ya, y se reinicia.
  IDENTIDAD="$(az identity show -g "$GRUPO" -n id-historias-aplicacion --query id -o tsv)"
  LISTA_REFERENCIA=()
  for secreto in azure-openai-api-key azure-search-api-key azure-storage-key applicationinsights-connection-string \
                 database-url entra-client-secret sesion-secreto repositorio-token-azure-devops github-pruebas-token; do
    LISTA_REFERENCIA+=("$secreto=keyvaultref:https://$ALMACEN.vault.azure.net/secrets/$secreto,identityref:$IDENTIDAD")
  done
  az containerapp secret set -g "$GRUPO" -n "$APLICACION" --secrets "${LISTA_REFERENCIA[@]}" -o none --only-show-errors
  REVISION="$(az containerapp show -g "$GRUPO" -n "$APLICACION" --query properties.latestRevisionName -o tsv)"
  az containerapp revision restart -g "$GRUPO" -n "$APLICACION" --revision "$REVISION" -o none
  echo "  ✓ La aplicación leyó las claves nuevas de Key Vault y se reinició."
fi
