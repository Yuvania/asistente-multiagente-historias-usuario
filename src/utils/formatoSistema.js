// Textos de la pantalla Sistemas, sin React (con pruebas en __tests__).

export const ETIQUETA_TIPO = Object.freeze({ glosario: 'Glosario', regla: 'Reglas', modulo: 'Módulos' });

// Nombre de la columna principal en cada pestaña.
export const NOMBRE_COLUMNA = Object.freeze({ glosario: 'Término', regla: 'Regla', modulo: 'Módulo' });

// El sistema queda activo al registrarlo: sus fuentes se generan del código y la persona las ajusta si hace falta.
export function estadoSistema(sistema) {
  return sistema?.aparece_en_hu === false
    ? { texto: 'Inactivo', variante: 'borrador' }
    : { texto: 'Activo', variante: 'aprobada' };
}

// «39 términos · 20 reglas · 8 módulos» (o «Sin fuentes»).
export function textoFuente(resumen = {}) {
  const parte = [
    [resumen.glosario?.total ?? 0, 'término', 'términos'],
    [resumen.regla?.total ?? 0, 'regla', 'reglas'],
    [resumen.modulo?.total ?? 0, 'módulo', 'módulos'],
  ].filter(([cantidad]) => cantidad > 0).map(([cantidad, uno, varios]) => `${cantidad} ${cantidad === 1 ? uno : varios}`);
  return parte.length ? parte.join(' · ') : 'Sin fuentes';
}

// Resultado de «Revisar el código»: «3 nuevas · 2 actualizadas · 1 quitada» (lo agregado a mano no se toca).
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
  if (partes.username || partes.password) return 'La dirección no debe incluir usuario ni clave.';
  if (partes.search || partes.hash) return 'La dirección no debe incluir parámetros.';
  return '';
}
