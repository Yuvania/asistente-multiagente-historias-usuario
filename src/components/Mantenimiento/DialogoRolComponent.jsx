import React, { useState } from 'react';
import { ModalComponent } from '../Comun/ModalComponent';
import { CampoTextoComponent } from '../Comun/CampoTextoComponent';
import { BotonComponent } from '../Comun/BotonComponent';
import { AlertaComponent } from '../Comun/AlertaComponent';
import { mantenimientoApi } from '../../services/seguridadApi';

// Crear o editar un rol: solo el nombre. Al crearlo queda activo y sin acciones (se asignan desde la tabla).
export const DialogoRolComponent = ({ rol, onCerrar, onGuardado }) => {
  const [nombre, setNombre] = useState(rol?.nombre ?? '');
  const [error, setError] = useState('');
  const [guardando, setGuardando] = useState(false);

  const guardar = async () => {
    if (!nombre.trim()) {
      setError('Escriba el nombre del rol.');
      return;
    }
    setGuardando(true);
    setError('');
    try {
      const guardado = rol
        ? await mantenimientoApi.actualizarRol(rol.id, { nombre: nombre.trim() })
        : await mantenimientoApi.crearRol({ nombre: nombre.trim(), acciones: [] });
      await onGuardado(guardado, !rol);
    } catch (fallo) {
      console.error('No se pudo guardar el rol:', fallo);
      setError(fallo?.message || 'No se pudo guardar el rol.');
    } finally {
      setGuardando(false);
    }
  };

  return (
    <ModalComponent
      titulo={rol ? 'Editar rol' : 'Crear rol'}
      ancho="pequeno"
      onCerrar={onCerrar}
      comoFormulario
      onEnviar={guardar}
      pie={(
        <>
          <BotonComponent variant="secondary" onClick={onCerrar} disabled={guardando}>Cancelar</BotonComponent>
          <BotonComponent type="submit" variant="primary" disabled={guardando}>{guardando ? 'Guardando…' : 'Guardar'}</BotonComponent>
        </>
      )}
    >
      <CampoTextoComponent
        label="Nombre del rol"
        id="rol-nombre"
        required
        maxLength={80}
        value={nombre}
        onChange={(evento) => setNombre(evento.target.value)}
        hint={rol ? undefined : 'El rol queda activo y sin acciones; se le asignan con el ícono «Acciones del rol».'}
      />
      {error && <AlertaComponent type="danger" title="No se pudo guardar">{error}</AlertaComponent>}
    </ModalComponent>
  );
};
