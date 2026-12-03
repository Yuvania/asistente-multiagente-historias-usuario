import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { Eye, Pencil, PlusCircle } from 'lucide-react';
import { CampoTextoComponent } from '../Comun/CampoTextoComponent';
import { SelectorComponent } from '../Comun/SelectorComponent';
import { BotonComponent } from '../Comun/BotonComponent';
import { BotonIconoComponent } from '../Comun/BotonIconoComponent';
import { AlertaComponent } from '../Comun/AlertaComponent';
import { InsigniaComponent } from '../Comun/InsigniaEstadoComponent';
import { FiltroBusquedaComponent } from '../Comun/FiltroBusquedaComponent';
import { TablaPaginadaComponent } from '../Comun/TablaPaginadaComponent';
import { usePaginacionLocal } from '../../hooks/usePaginacionLocal';
import { mantenimientoApi } from '../../services/seguridadApi';
import { useSesion } from '../Sesion/SesionContext';
import { ACCION } from '../../config/acciones';
import { normalizarTexto } from '../../utils/paginacionHistoria';

const SIN_ROL = '__sin_rol__';
const FILTRO_VACIO = Object.freeze({ texto: '', rol: '', estado: '' });
const OPCION_ESTADO = [
  { value: '', label: 'Todos' }, { value: 'activo', label: 'Activo' }, { value: 'inactivo', label: 'Inactivo' },
];

// Usuarios: filtros y tabla paginada con Acciones primero. Ver (ojo) y Editar (lápiz) abren su propia pantalla;
// aquí solo se lista, no se mezcla con el formulario.
export const UsuariosMantenimientoComponent = ({ listaRol }) => {
  const { puede, autenticacion } = useSesion();
  const navegar = useNavigate();
  const ubicacion = useLocation();
  // Con Microsoft las personas se dan de alta solas al primer ingreso: no se crean aquí.
  const conMicrosoft = autenticacion === 'entra';
  const editable = puede(ACCION.USUARIO_ADMINISTRAR);
  const [listaUsuario, setListaUsuario] = useState([]);
  const [borrador, setBorrador] = useState(FILTRO_VACIO);
  const [filtro, setFiltro] = useState(FILTRO_VACIO);
  const [error, setError] = useState('');
  const aviso = ubicacion.state?.aviso ?? '';

  const cargar = useCallback(async () => {
    try {
      setListaUsuario(await mantenimientoApi.listarUsuario());
    } catch (fallo) {
      console.error('No se pudieron cargar los usuarios:', fallo);
      setError(fallo?.message || 'No se pudieron cargar los usuarios.');
    }
  }, []);

  useEffect(() => { cargar(); }, [cargar]);

  const filtrada = useMemo(() => listaUsuario.filter((item) => {
    const texto = normalizarTexto(filtro.texto);
    if (texto && !normalizarTexto(`${item.nombre} ${item.usuario}`).includes(texto)) return false;
    if (filtro.rol === SIN_ROL && item.roles.length) return false;
    if (filtro.rol && filtro.rol !== SIN_ROL && !item.roles.some((rol) => rol.id === filtro.rol)) return false;
    if (filtro.estado === 'activo') return item.activo;
    if (filtro.estado === 'inactivo') return !item.activo;
    return true;
  }), [listaUsuario, filtro]);
  const pagina = usePaginacionLocal(filtrada);

  const opcionRol = [
    { value: '', label: 'Todos' },
    { value: SIN_ROL, label: 'Sin roles' },
    ...listaRol.map((rol) => ({ value: rol.id, label: rol.nombre })),
  ];

  const columnas = [
    {
      titulo: 'Acciones',
      className: 'tabla-paginada__acciones',
      render: (item) => {
        const ruta = `/seguridad/usuarios/${encodeURIComponent(item.id)}`;
        return (
          <div className="acciones-historia">
            <BotonIconoComponent icon={Eye} etiqueta={`Ver a ${item.nombre}`} onClick={() => navegar(ruta)} />
            {editable && <BotonIconoComponent icon={Pencil} etiqueta={`Editar a ${item.nombre}`} onClick={() => navegar(`${ruta}/editar`)} />}
          </div>
        );
      },
    },
    { titulo: 'Nombre', clave: 'nombre' },
    { titulo: 'Usuario', clave: 'usuario', className: 'mantenimiento__secundario' },
    {
      titulo: 'Roles',
      render: (item) => (item.roles.length
        ? item.roles.map((rol) => <span key={rol.id} className="mantenimiento__chip">{rol.nombre}</span>)
        : <InsigniaComponent variant="pendiente">Sin roles</InsigniaComponent>),
    },
    {
      titulo: 'Estado',
      render: (item) => (item.activo
        ? <InsigniaComponent variant="aprobada">Activo</InsigniaComponent>
        : <InsigniaComponent variant="borrador">Inactivo</InsigniaComponent>),
    },
  ];

  return (
    <div className="mantenimiento">
      {editable && !conMicrosoft && (
        <div className="mantenimiento__crear">
          <BotonComponent variant="primary" icon={PlusCircle} onClick={() => navegar('/seguridad/usuarios/nuevo')}>Crear</BotonComponent>
        </div>
      )}
      {conMicrosoft && (
        <p className="form-hint">
          Las personas aparecen aquí la primera vez que inician sesión con Microsoft, sin roles. Asígneles sus roles;
          la contraseña y la verificación en dos pasos las administra Microsoft.
        </p>
      )}
      {aviso && <AlertaComponent type="success" title="Listo">{aviso}</AlertaComponent>}
      {error && <AlertaComponent type="danger" title="No se pudo completar">{error}</AlertaComponent>}

      <FiltroBusquedaComponent
        etiqueta="Filtros de usuarios"
        onBuscar={() => setFiltro({ ...borrador })}
        onLimpiar={() => { setBorrador(FILTRO_VACIO); setFiltro(FILTRO_VACIO); }}
      >
        <CampoTextoComponent label="Nombre o usuario" id="filtro-usuario-texto" value={borrador.texto} maxLength={120}
          placeholder="Parte del nombre o del usuario" onChange={(evento) => setBorrador({ ...borrador, texto: evento.target.value })} />
        <SelectorComponent label="Rol" id="filtro-usuario-rol" value={borrador.rol} options={opcionRol}
          onChange={(evento) => setBorrador({ ...borrador, rol: evento.target.value })} />
        <SelectorComponent label="Estado" id="filtro-usuario-estado" value={borrador.estado} options={OPCION_ESTADO}
          onChange={(evento) => setBorrador({ ...borrador, estado: evento.target.value })} />
      </FiltroBusquedaComponent>

      <TablaPaginadaComponent
        etiqueta="Usuarios"
        columnas={columnas}
        registros={pagina.registros}
        paginaInfo={pagina.paginaInfo}
        onCambiarPagina={pagina.cambiarPagina}
        onCambiarCantidad={pagina.cambiarCantidad}
        mensajeVacio="No hay usuarios que coincidan con los filtros."
      />
    </div>
  );
};
