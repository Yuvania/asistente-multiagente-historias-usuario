# Repositorios privados (Azure DevOps y GitHub)

Cada sistema se registra en **Mantenimiento › Sistemas** solo con el enlace de su repositorio. Si el repositorio es privado, la aplicación necesita una **credencial de solo lectura por proveedor** (una para Azure DevOps y otra para GitHub, no una por sistema). La credencial nunca va en el enlace, en la base ni en la copia del código: se guarda como secreto (Render o Key Vault) y se le pasa a git como encabezado, solo para ese dominio.

## Azure DevOps: subir un proyecto (por ejemplo, el del restaurante)

No tiene costo: los primeros 5 usuarios del plan Basic son gratis e incluyen repositorios Git privados ilimitados.

1. Entre a <https://dev.azure.com> con la cuenta de la organización y cree una **organización** (si no tiene) y un **proyecto** con visibilidad **privada**.
2. En **Repos › Files** copie el enlace de clonado (HTTPS) y suba el código desde su máquina:
   ```bash
   git remote add origin https://dev.azure.com/<organizacion>/<proyecto>/_git/<repositorio>
   git push -u origin main
   ```
3. Elija **una** de estas dos formas de darle acceso de lectura a la aplicación:

| | Opción A — identidad de Entra ID (recomendada) | Opción B — token personal (PAT) |
|---|---|---|
| Qué es | La misma aplicación de Entra ID que usa el inicio de sesión | Un token creado por una persona |
| Ventaja | No hay token que vencer ni rotar a mano | Más rápido de configurar |
| En Azure DevOps | **Organization settings › Users › Add users**: agregue la aplicación (su nombre en Entra ID) con nivel **Basic** y permiso de **Reader** en el proyecto. La organización debe estar conectada al mismo directorio de Entra ID (**Organization settings › Microsoft Entra**). | **User settings › Personal access tokens › New token**: alcance **Code (Read)**, solo la organización necesaria y un vencimiento corto |
| En Render | `REPOSITORIO_AZURE_DEVOPS_CON_ENTRA=true` (usa `ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID` y `ENTRA_CLIENT_SECRET`, que ya existen) | `REPOSITORIO_TOKEN_AZURE_DEVOPS=<token>` |

4. En **Mantenimiento › Sistemas › Crear**, pegue el enlace tal como lo copia Azure DevOps (si trae `organizacion@` al inicio, la aplicación lo quita sola).

## GitHub

Cree un token *fine-grained* en **Settings › Developer settings › Fine-grained tokens** con acceso **solo** a los repositorios necesarios y permiso **Contents: Read-only**. Guárdelo en Render como `REPOSITORIO_TOKEN_GITHUB`.

## Si algo falla

- La lista de sistemas muestra **«Sin acceso al código»** y el detalle explica el motivo, por ejemplo «falta la credencial de Azure DevOps» o «la credencial no tiene permiso de lectura o venció».
- **Mantenimiento › Observabilidad** muestra la alerta «sistema(s) sin acceso a su código».
- Mientras tanto la HU se puede crear: el Asesor Técnico lo anota como pendiente técnico.
- Al corregir la credencial, el aviso desaparece solo en la siguiente lectura del código. La próxima revisión automática (al arrancar, cada 6 horas se comprueba qué sistemas toca) lo vuelve a intentar.
