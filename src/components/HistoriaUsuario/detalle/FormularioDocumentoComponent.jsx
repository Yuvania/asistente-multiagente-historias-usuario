import React, { useId, useState } from 'react';
import { Upload, X } from 'lucide-react';
import { AlertaComponent } from '../../Comun/AlertaComponent';
import { AreaTextoComponent } from '../../Comun/AreaTextoComponent';
import { BotonComponent } from '../../Comun/BotonComponent';
import { SelectorComponent } from '../../Comun/SelectorComponent';
import {
  ACEPTA_ARCHIVO, CATEGORIA_LECCION, TAMANO_MAXIMO_MB, validarAdenda, validarArchivo,
} from '../../../utils/documentosHu';

const TITULO = { firmada: 'Adjuntar la HU firmada', adenda: 'Adjuntar una adenda' };

// Formulario para adjuntar la HU firmada o una adenda. La adenda pide qué cambia y la lección aprendida
// (obligatoria): por qué fue necesaria, para que esa información quede para las próximas historias.
export const FormularioDocumentoComponent = ({ tipo, maximoMb = TAMANO_MAXIMO_MB, categorias = CATEGORIA_LECCION, onEnviar, onCancelar }) => {
  const id = useId();
  const [archivo, setArchivo] = useState(null);
  const [motivo, setMotivo] = useState('');
  const [leccion, setLeccion] = useState('');
  const [categoria, setCategoria] = useState('');
  const [error, setError] = useState({});
  const [errorServidor, setErrorServidor] = useState('');
  const [enviando, setEnviando] = useState(false);
  const esAdenda = tipo === 'adenda';

  const limpiar = (campo) => setError((actual) => ({ ...actual, [campo]: undefined }));

  const enviar = async (evento) => {
    evento.preventDefault();
    const errorArchivo = validarArchivo(archivo, maximoMb);
    const nuevo = { ...(esAdenda ? validarAdenda({ motivo, leccion, categoria }) : {}), ...(errorArchivo ? { archivo: errorArchivo } : {}) };
    setError(nuevo);
    setErrorServidor('');
    if (Object.keys(nuevo).length > 0) return;
    setEnviando(true);
    try {
      await onEnviar({ archivo, tipo, motivo: motivo.trim(), leccion: leccion.trim(), categoria });
    } catch (causa) {
      setErrorServidor(causa?.message || 'No se pudo adjuntar el documento.');
      setEnviando(false);
    }
  };

  return (
    <form className="documentos__formulario" aria-label={TITULO[tipo]} onSubmit={enviar} noValidate>
      <div className="documentos__formulario-encabezado">
        <h3>{TITULO[tipo]}</h3>
        <button type="button" className="documentos__cerrar" onClick={onCancelar} aria-label="Cerrar sin adjuntar">
          <X size={16} aria-hidden="true" />
        </button>
      </div>
      {esAdenda && (
        <p className="form-hint">
          Use una adenda solo para cambios de forma (por ejemplo, un nombre). Si cambia la funcionalidad, cree una HU nueva.
        </p>
      )}
      <div className="form-group">
        <label htmlFor={`${id}-archivo`}>
          Archivo<span className="required">*</span>
        </label>
        <input
          id={`${id}-archivo`}
          type="file"
          className="input"
          accept={ACEPTA_ARCHIVO}
          onChange={(evento) => { setArchivo(evento.target.files?.[0] ?? null); limpiar('archivo'); }}
        />
        <p className="form-hint">PDF, Word (.docx) o Excel (.xlsx), sin macros, de hasta {maximoMb} MB.</p>
        {error.archivo && <p className="form-hint documentos__error">{error.archivo}</p>}
      </div>
      {esAdenda && (
        <>
          <AreaTextoComponent
            id={`${id}-motivo`} label="Qué cambia la adenda" required rows={3} value={motivo} error={error.motivo}
            maxLength={2000} onChange={(evento) => { setMotivo(evento.target.value); limpiar('motivo'); }}
            hint="En palabras de negocio, sin datos personales."
          />
          <SelectorComponent
            id={`${id}-categoria`} label="Categoría de la lección" required value={categoria} error={error.categoria}
            onChange={(evento) => { setCategoria(evento.target.value); limpiar('categoria'); }}
            options={[{ value: '', label: 'Elija una categoría' }, ...categorias.map((valor) => ({ value: valor, label: valor }))]}
          />
          <AreaTextoComponent
            id={`${id}-leccion`} label="Lección aprendida" required rows={3} value={leccion} error={error.leccion}
            maxLength={500} onChange={(evento) => { setLeccion(evento.target.value); limpiar('leccion'); }}
            hint="¿Por qué fue necesaria la adenda? ¿Qué se debió preguntar o revisar antes de aprobar? Los agentes la usarán en las próximas historias."
          />
        </>
      )}
      {errorServidor && <AlertaComponent type="danger" title="No se pudo adjuntar">{errorServidor}</AlertaComponent>}
      <div className="documentos__formulario-acciones">
        <BotonComponent variant="secondary" onClick={onCancelar} disabled={enviando}>Cancelar</BotonComponent>
        <BotonComponent type="submit" variant="primary" icon={Upload} disabled={enviando}>
          {enviando ? 'Adjuntando…' : 'Adjuntar'}
        </BotonComponent>
      </div>
    </form>
  );
};
