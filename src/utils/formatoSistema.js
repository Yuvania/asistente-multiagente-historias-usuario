// Textos de la pantalla Sistemas, sin React (con pruebas en __tests__).

export const ETIQUETA_TIPO = Object.freeze({ glosario: 'Glosario', regla: 'Reglas' });

// Nombre de la columna principal en cada pestaña.
export const NOMBRE_COLUMNA = Object.freeze({ glosario: 'Término', regla: 'Regla' });

// El sistema queda activo al registrarlo: sus fuentes se generan del código y la persona las ajusta si hace falta.
export function estadoSistema(sistema) {
  return sistema?.aparece_en_hu === false
    ? { texto: 'Inactivo', variante: 'borrador' }
    : { texto: 'Activo', variante: 'aprobada' };
}

// «39 términos · 20 reglas» (o «Sin fuentes»).
export function textoFuente(resumen = {}) {
  const parte = [
    [resumen.glosario?.total ?? 0, 'término', 'términos'],
    [resumen.regla?.total ?? 0, 'regla', 'reglas'],
  ].filter(([cantidad]) => cantidad > 0).map(([cantidad, uno, varios]) => `${cantidad} ${cantidad === 1 ? uno : varios}`);
  return parte.length ? parte.join(' · ') : 'Sin fuentes';
}

// «Última: 2 dic 2026 · próxima: 17 dic 2026 (cada 15 días)». Se revisa sola, para todos los sistemas.
const fechaCorta = (valor) => new Date(valor).toLocaleDateString('es-CR', { day: 'numeric', month: 'short', year: 'numeric' });

export function textoRevisionAutomatica(sistema = {}) {
  const dia = sistema.revision_dia ?? 15;
  const cada = `cada ${Number.isInteger(dia) ? dia : String(dia).replace('.', ',')} ${dia === 1 ? 'día' : 'días'}`;
  if (!sistema.revisado_en) return `Pendiente: se hará en las próximas horas (${cada}).`;
  return `Última: ${fechaCorta(sistema.revisado_en)} · próxima: ${fechaCorta(sistema.proxima_revision)} (${cada}).`;
}

// Resultado de la lectura del código al crear el sistema: «3 nuevas · 2 actualizadas · 1 quitada» (lo agregado a mano no se toca).
export function textoRevision(revision = {}) {
  const parte = [
    [revision.nuevas ?? 0, 'nueva', 'nuevas'],
    [revision.actualizadas ?? 0, 'actualizada', 'actualizadas'],
    [revision.quitadas ?? 0, 'quitada', 'quitadas'],
  ].filter(([cantidad]) => cantidad > 0).map(([cantidad, uno, varios]) => `${cantidad} ${cantidad === 1 ? uno : varios}`);
  return parte.length
    ? `${parte.join(' · ')}. Lo que usted agregó o editó no se modificó.`
    : 'No hubo cambios. Lo que usted agregó o editó no se modificó.';
}

// Valida la dirección del repositorio como el backend: https, sin usuario ni clave y sin parámetros.
export function validarRepositorio(url) {
  const texto = String(url ?? '').trim();
  if (!texto) return 'Indique el repositorio de código del sistema.';
  let partes;
  try {
    partes = new URL(texto);
  } catch {
    return 'Escriba una dirección completa, por ejemplo https://dev.azure.com/organizacion/proyecto/_git/sistema.';
  }
  if (partes.protocol !== 'https:') return 'El repositorio debe indicarse con una dirección https.';
  // «https://organizacion@dev.azure.com/...» (como lo copia Azure DevOps) se acepta: el servidor quita el usuario.
  // Una clave nunca: el acceso a un repositorio privado lo da la credencial del proveedor, no la dirección.
  if (partes.password) return 'La dirección no debe incluir una clave.';
  if (partes.search || partes.hash) return 'La dirección no debe incluir parámetros.';
  return '';
}

// HU de un sistema: «3 historias (1 aprobada) · 1 en proceso» o «Ninguna». Un sistema con HU no se elimina.
export function textoHu(hu = {}) {
  const historias = hu.historias ?? 0;
  const aprobada = hu.aprobada ?? 0;
  const enProceso = hu.en_proceso ?? 0;
  const parte = [];
  if (historias) {
    parte.push(`${historias} ${historias === 1 ? 'historia' : 'historias'}${aprobada ? ` (${aprobada} ${aprobada === 1 ? 'aprobada' : 'aprobadas'})` : ''}`);
  }
  if (enProceso) parte.push(`${enProceso} en proceso`);
  return parte.length ? parte.join(' · ') : 'Ninguna';
}
