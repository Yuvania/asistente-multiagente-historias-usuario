import { describe, expect, it } from 'vitest';
import { PROFUNDIDAD_MAXIMA_MENU, listaGrupoMenu, listaOpcionMenu, listaRuta, rutaDeMigas } from '../rutas';
import { ACCION } from '../acciones';

// Barandas del registro único de pantallas (ver docs/arquitectura.md, skill «agregar-ruta»).
describe('registro de pantallas', () => {
  it('cada ruta es única y tiene componente', () => {
    const ruta = listaRuta.map((entrada) => entrada.ruta);
    expect(new Set(ruta).size).toBe(ruta.length);
    listaRuta.forEach((entrada) => expect(typeof entrada.componente).toBe('function'));
  });

  it('el menú sale del registro, en orden y sin órdenes repetidos', () => {
    const listaOpcion = listaOpcionMenu();
    expect(listaOpcion.map((opcion) => opcion.etiqueta)).toEqual(['Inicio', 'Notificaciones', 'Historias de usuario', 'Seguridad', 'Mantenimiento', 'Ayuda']);
    expect(new Set(listaOpcion.map((opcion) => opcion.orden)).size).toBe(listaOpcion.length);
    listaOpcion.forEach((opcion) => {
      expect(opcion.titulo).toBeTruthy();
      expect(opcion.icono).toBeTruthy();
    });
  });

  it('Seguridad agrupa usuarios y roles; Mantenimiento, sistemas, pruebas, consumo y observabilidad; solo lo permitido', () => {
    const listaGrupo = listaOpcionMenu().filter((opcion) => opcion.tipo === 'grupo');
    expect(listaGrupo.map((grupo) => [grupo.etiqueta, grupo.listaOpcion.map((opcion) => opcion.etiqueta)])).toEqual([
      ['Seguridad', ['Usuarios', 'Roles y acciones', 'Bitácora de seguridad']],
      ['Mantenimiento', ['Sistemas', 'Pruebas automatizadas', 'Consumo del modelo', 'Observabilidad']],
    ]);
    const soloPruebas = listaOpcionMenu((accion) => !accion || accion === ACCION.PRUEBA_VER);
    expect(soloPruebas.filter((opcion) => opcion.tipo === 'grupo').map((grupo) => [grupo.etiqueta, grupo.listaOpcion.length]))
      .toEqual([['Mantenimiento', 1]]);
    const sinNada = listaOpcionMenu((accion) => !accion);
    expect(sinNada.some((opcion) => opcion.tipo === 'grupo')).toBe(false);
  });

  it('en móvil la barra inferior lleva Inicio, Notificaciones e Historias; el resto va en «Más»', () => {
    expect(listaOpcionMenu().filter((opcion) => opcion.barraMovil).map((opcion) => opcion.corta)).toEqual(['Inicio', 'Avisos', 'Historias']);
  });

  it('la ruta de migas sale del grupo y de la opción del menú', () => {
    expect(rutaDeMigas('/mantenimiento/pruebas')).toEqual({
      grupo: 'Mantenimiento', opcion: { etiqueta: 'Pruebas automatizadas', destino: '/mantenimiento/pruebas' }, esPrincipal: true,
    });
    expect(rutaDeMigas('/mantenimiento/pruebas/abc').esPrincipal).toBe(false);
    expect(rutaDeMigas('/mantenimiento/observabilidad').opcion.etiqueta).toBe('Observabilidad');
    expect(rutaDeMigas('/seguridad/roles')).toMatchObject({ grupo: 'Seguridad', opcion: { etiqueta: 'Roles y acciones' } });
    expect(rutaDeMigas('/historias')).toBeNull();
  });

  // Regla de arquitectura: el menú tiene como máximo 2 niveles (grupo › opción). No relajar esta prueba:
  // si una pantalla nueva no cabe, va suelta o dentro de un grupo existente (docs/arquitectura.md).
  it('el menú no pasa de 2 niveles: grupo › opción', () => {
    expect(PROFUNDIDAD_MAXIMA_MENU).toBe(2);
    const idGrupo = new Set(listaGrupoMenu.map((grupo) => grupo.id));
    // Un grupo no tiene secciones ni subgrupos: solo su nombre, ícono, orden y título.
    listaGrupoMenu.forEach((grupo) => {
      expect(Object.keys(grupo).sort()).toEqual(['etiqueta', 'icono', 'id', 'orden', 'titulo']);
    });
    listaRuta.filter((entrada) => entrada.menu).forEach((entrada) => {
      const { menu } = entrada;
      expect(menu.subgrupo ?? menu.listaOpcion ?? menu.hijos ?? menu.seccion).toBeUndefined();
      if (menu.grupo) expect(idGrupo.has(menu.grupo)).toBe(true);
    });
    listaOpcionMenu().forEach((opcion) => {
      const nivel = opcion.tipo === 'grupo' ? 1 + Math.max(...opcion.listaOpcion.map((item) => (item.tipo === 'grupo' ? 2 : 1))) : 1;
      expect(nivel).toBeLessThanOrEqual(PROFUNDIDAD_MAXIMA_MENU);
    });
    expect(Object.keys(rutaDeMigas('/mantenimiento/observabilidad')).sort()).toEqual(['esPrincipal', 'grupo', 'opcion']);
  });
});
