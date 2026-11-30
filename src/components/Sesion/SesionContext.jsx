import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { sesionApi } from '../../services/seguridadApi';
import { EVENTO_SESION_VENCIDA, guardarToken, marcarSesionActiva } from '../../utils/sesion';
import { guardarNombreUsuario } from '../../utils/usuarioActual';

// Sesión por usuario: quién es la persona y qué acciones tiene. Sin seguridad activa en el backend
// (desarrollo local) todo está permitido. Fuera del proveedor (pruebas de componentes) también.
const SIN_SEGURIDAD = Object.freeze({
  cargando: false, seguridad: false, usuario: null, autenticacion: 'local', puede: () => true,
  entrar: async () => null, salir: () => {},
});
// Con Microsoft, el inicio de sesión es una navegación completa a esta dirección del backend.
export const RUTA_ENTRAR_MICROSOFT = '/api/analista/sesion/entrar';
const SesionContext = createContext(SIN_SEGURIDAD);

export const SesionProvider = ({ children }) => {
  // En las pruebas la aplicación se muestra de una vez (la sesión responde sin seguridad).
  const [estado, setEstado] = useState({
    cargando: import.meta.env.MODE !== 'test', seguridad: false, usuario: null, autenticacion: 'local', error: '',
  });

  const aplicar = useCallback((respuesta) => {
    const usuario = respuesta?.usuario ?? null;
    // El nombre de la sesión es el que queda como «Creado por» y «Modificado por».
    if (usuario?.nombre) guardarNombreUsuario(usuario.nombre);
    marcarSesionActiva(Boolean(usuario));
    setEstado({
      cargando: false, seguridad: Boolean(respuesta?.seguridad), usuario,
      autenticacion: respuesta?.autenticacion === 'entra' ? 'entra' : 'local', error: '',
    });
  }, []);

  const cargar = useCallback(async () => {
    try {
      aplicar(await sesionApi.leer());
    } catch (error) {
      console.error('No se pudo leer la sesión:', error);
      // Sin backend (o un backend anterior sin seguridad) la aplicación sigue como antes.
      setEstado({ cargando: false, seguridad: false, usuario: null, autenticacion: 'local', error: '' });
    }
  }, [aplicar]);

  useEffect(() => {
    cargar();
    const alVencer = () => {
      guardarToken('');
      marcarSesionActiva(false);
      setEstado((actual) => ({ ...actual, usuario: null, error: 'Su sesión venció. Inicie sesión de nuevo.' }));
    };
    window.addEventListener(EVENTO_SESION_VENCIDA, alVencer);
    return () => window.removeEventListener(EVENTO_SESION_VENCIDA, alVencer);
  }, [cargar]);

  const entrar = useCallback(async (usuario, clave) => {
    const respuesta = await sesionApi.iniciar(usuario, clave);
    guardarToken(respuesta.token);
    aplicar(respuesta);
    return respuesta.usuario;
  }, [aplicar]);

  const salir = useCallback(async () => {
    let salidaUrl = null;
    try {
      // El servidor invalida todas las sesiones de la persona (también un token copiado).
      salidaUrl = (await sesionApi.salir())?.salida_url ?? null;
    } catch (error) {
      console.error('No se pudo cerrar la sesión en el servidor:', error);
    }
    guardarToken('');
    guardarNombreUsuario('');
    marcarSesionActiva(false);
    setEstado((actual) => ({ ...actual, usuario: null, error: '' }));
    // Con Microsoft se cierra también la sesión allá; luego vuelve al inicio de la aplicación.
    if (salidaUrl) window.location.assign(salidaUrl);
  }, []);

  const valor = useMemo(() => {
    const lista = new Set(estado.usuario?.acciones ?? []);
    // accion: un código o una lista (basta con tener una de ellas).
    const puede = (accion) => !estado.seguridad || !accion
      || (Array.isArray(accion) ? accion.some((codigo) => lista.has(codigo)) : lista.has(accion));
    return { ...estado, puede, entrar, salir };
  }, [estado, entrar, salir]);

  return <SesionContext.Provider value={valor}>{children}</SesionContext.Provider>;
};

export const useSesion = () => useContext(SesionContext);

// Muestra su contenido solo si la persona tiene la acción. Uso: <Permitido accion={ACCION.HISTORIA_CREAR}>…</Permitido>
export const Permitido = ({ accion, children, sino = null }) => (useSesion().puede(accion) ? children : sino);
