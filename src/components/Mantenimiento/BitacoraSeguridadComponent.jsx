import React, { useEffect, useState } from 'react';
import { mantenimientoApi } from '../../services/seguridadApi';
import { AlertaComponent } from '../Comun/AlertaComponent';

// Qué significa cada evento de la bitácora, en palabras de la persona.
export const EVENTO_SEGURIDAD = Object.freeze({
  usuario_alta: 'Usuario creado',
  usuario_roles: 'Roles cambiados',
  usuario_estado: 'Usuario activado o desactivado',
  usuario_baja: 'Usuario eliminado',
  usuario_clave: 'Contraseña cambiada',
  usuario_nombre: 'Nombre cambiado',
  rol_alta: 'Rol creado',
  rol_cambio: 'Rol cambiado',
  rol_baja: 'Rol eliminado',
  bitacora_reiniciada: 'Bitácora reiniciada',
  contenido_bloqueado: 'Texto bloqueado por el filtro de Azure',
  dato_sensible_solicitado: 'Pedido de datos sensibles en una historia',
});

const fecha = (valor) => {
  try {
    return new Intl.DateTimeFormat('es-CR', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(valor));
  } catch (error) {
    console.error('No se pudo mostrar la fecha de la bitácora:', error);
    return valor;
  }
};

// Seguridad › Bitácora: quién cambió qué en usuarios, roles y acciones. Solo se lee: no se edita ni se borra.
export const BitacoraSeguridadComponent = () => {
  const [lista, setLista] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    const control = new AbortController();
    mantenimientoApi.listarBitacora({ signal: control.signal }).then(setLista).catch((fallo) => {
      if (control.signal.aborted) return;
      console.error('No se pudo cargar la bitácora de seguridad:', fallo);
      setError(fallo?.message || 'No se pudo cargar la bitácora de seguridad.');
      setLista([]);
    });
    return () => control.abort();
  }, []);

  if (error) return <AlertaComponent type="danger" title="No se pudo cargar">{error}</AlertaComponent>;
  if (lista === null) return <p className="form-hint">Consultando la bitácora…</p>;
  return (
    <div className="mantenimiento__tabla-envoltura">
      <table className="mantenimiento__tabla" aria-label="Bitácora de seguridad">
        <thead>
          <tr><th>Fecha</th><th>Quién</th><th>Qué</th><th>Sobre</th><th>Detalle</th></tr>
        </thead>
        <tbody>
          {lista.length === 0 && <tr><td colSpan={5} className="form-hint">Todavía no hay cambios registrados.</td></tr>}
          {lista.map((item) => (
            <tr key={item.id}>
              <td className="mantenimiento__secundario">{fecha(item.fecha)}</td>
              <td>{item.autor}</td>
              <td>{EVENTO_SEGURIDAD[item.evento] ?? item.evento}</td>
              <td>{item.objetivo}</td>
              <td className="mantenimiento__secundario">{item.detalle}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};
