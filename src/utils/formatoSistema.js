// Textos de la pantalla Sistemas, sin React (con pruebas en __tests__).

export const ETIQUETA_TIPO = Object.freeze({ regla: 'Reglas vigentes', glosario: 'Glosario', modulo: 'Mapa de módulos' });

export const ESTADO_FUENTE = Object.freeze({
  aprobada: { texto: 'Aprobada', variante: 'aprobada' },
  por_revisar: { texto: 'Por revisar', variante: 'en_analisis' },
  cambio: { texto: 'Cambió en el código', variante: 'pendiente' },
  descartada: { texto: 'Descartada', variante: 'borrador' },
});

export function estadoSistema(sistema) {
  if (!sistema?.aparece_en_hu) {
    const total = Object.values(sistema?.resumen ?? {}).reduce((suma, tipo) => suma + (tipo?.total ?? 0), 0);
    return total ? { texto: 'Fuentes por revisar', variante: 'pendiente' } : { texto: 'Sin fuentes', variante: 'borrador' };
  }
  return { texto: 'Activo', variante: 'aprobada' };
}

// «39 términos · 20 reglas · 8 módulos»: lo aprobado de cada tipo (o «Sin fuentes aprobadas»).
export function textoFuente(resumen = {}) {
  const parte = [
    [resumen.glosario?.aprobadas ?? 0, 'término', 'términos'],
    [resumen.regla?.aprobadas ?? 0, 'regla', 'reglas'],
    [resumen.modulo?.aprobadas ?? 0, 'módulo', 'módulos'],
  ].filter(([cantidad]) => cantidad > 0).map(([cantidad, uno, varios]) => `${cantidad} ${cantidad === 1 ? uno : varios}`);
  return parte.length ? parte.join(' · ') : 'Sin fuentes aprobadas';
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
