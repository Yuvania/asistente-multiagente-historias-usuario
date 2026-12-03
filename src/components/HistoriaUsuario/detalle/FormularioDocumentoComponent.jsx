import React, { useId, useState } from 'react';
import { Upload } from 'lucide-react';
import { AlertaComponent } from '../../Comun/AlertaComponent';
import { AreaTextoComponent } from '../../Comun/AreaTextoComponent';
import { BotonComponent } from '../../Comun/BotonComponent';
import { CampoArchivoComponent } from '../../Comun/CampoArchivoComponent';
import { CampoTextoComponent } from '../../Comun/CampoTextoComponent';
import { ModalComponent } from '../../Comun/ModalComponent';
import { SelectorComponent } from '../../Comun/SelectorComponent';
import {
  ACEPTA_ARCHIVO, CATEGORIA_LECCION, OPCION_TIPO_DOCUMENTO, TAMANO_MAXIMO_MB, validarAdenda, validarArchivo,
} from '../../../utils/documentosHu';

const AYUDA_TIPO = {
  firmada: 'La HU aprobada pasa a «Firmada» y ya no admite revisiones.',
  adenda: 'Solo para cambios de forma sobre una HU firmada (la HU sigue firmada). Si cambia la funcionalidad, cree una HU nueva.',
  otro: 'Minuta, correo de Negocio, anexo… No cambia el estado de la HU.',
};

// «Adjuntar documento» (una fila de la tabla de Documentos, en un modal): el tipo, el archivo y lo que pide cada tipo.
// La adenda pide qué cambia y la lección aprendida (obligatoria), que los agentes usan en las próximas historias.
export const FormularioDocumentoComponent = ({ maximoMb = TAMANO_MAXIMO_MB, categorias = CATEGORIA_LECCION, onEnviar, onCancelar }) => {
  const id = useId();
  // Sin tipo elegido de antemano: la HU firmada cierra la HU, así que se elige a conciencia.
  const [tipo, setTipo] = useState('');
  const [archivo, setArchivo] = useState(null);
  const [dato, setDato] = useState({ descripcion: '', motivo: '', leccion: '', categoria: '' });
  const [error, setError] = useState({});
  const [errorServidor, setErrorServidor] = useState('');
  const [enviando, setEnviando] = useState(false);
  const esAdenda = tipo === 'adenda';

  const cambiar = (campo) => (evento) => {
    setDato((actual) => ({ ...actual, [campo]: evento.target.value }));
    setError((actual) => ({ ...actual, [campo]: undefined }));
  };

  const enviar = async () => {
    const errorArchivo = validarArchivo(archivo, maximoMb);
    const nuevo = {
      ...(tipo ? {} : { tipo: 'Elija el tipo de documento.' }),
      ...(esAdenda ? validarAdenda(dato) : {}),
      ...(errorArchivo ? { archivo: errorArchivo } : {}),
    };
    setError(nuevo);
    setErrorServidor('');
    if (Object.keys(nuevo).length > 0) return;
    setEnviando(true);
    try {
      await onEnviar({
        archivo, tipo, motivo: dato.motivo.trim(), leccion: dato.leccion.trim(), categoria: dato.categoria,
        descripcion: dato.descripcion.trim(),
      });
    } catch (causa) {
      console.warn('No se pudo adjuntar el documento', causa?.message);
      setErrorServidor(causa?.message || 'No se pudo adjuntar el documento.');
      setEnviando(false);
    }
  };

  return (
    <ModalComponent
      titulo="Adjuntar documento"
      ancho="pequeno"
      onCerrar={onCancelar}
      comoFormulario
      onEnviar={enviar}
      pie={(
        <>
          <BotonComponent variant="secondary" onClick={onCancelar} disabled={enviando}>Cancelar</BotonComponent>
          <BotonComponent type="submit" variant="primary" icon={Upload} disabled={enviando}>
            {enviando ? 'Adjuntando…' : 'Adjuntar'}
          </BotonComponent>
        </>
      )}
    >
      <SelectorComponent id={`${id}-tipo`} label="Tipo de documento" required value={tipo} error={error.tipo}
        options={[{ value: '', label: 'Elija el tipo' }, ...OPCION_TIPO_DOCUMENTO]} hint={AYUDA_TIPO[tipo]}
        onChange={(evento) => { setTipo(evento.target.value); setError((actual) => ({ ...actual, tipo: undefined })); }} />
      <CampoArchivoComponent id={`${id}-archivo`} required accept={ACEPTA_ARCHIVO} error={error.archivo}
        hint={`PDF, Word (.docx) o Excel (.xlsx), sin macros, de hasta ${maximoMb} MB.`}
        onArchivo={(elegido) => { setArchivo(elegido); setError((actual) => ({ ...actual, archivo: undefined })); }} />
      {tipo === 'otro' && (
        <CampoTextoComponent id={`${id}-descripcion`} label="Descripción" maxLength={300} value={dato.descripcion}
          onChange={cambiar('descripcion')} placeholder="Minuta de la reunión con Negocio del 2 de diciembre"
          hint="Opcional. Ayuda a reconocer el documento en la tabla." />
      )}
      {esAdenda && (
        <>
          <AreaTextoComponent id={`${id}-motivo`} label="Qué cambia la adenda" required rows={3} value={dato.motivo}
            error={error.motivo} maxLength={2000} onChange={cambiar('motivo')} hint="En palabras de negocio, sin datos personales." />
          <SelectorComponent id={`${id}-categoria`} label="Categoría de la lección" required value={dato.categoria}
            error={error.categoria} onChange={cambiar('categoria')}
            options={[{ value: '', label: 'Elija una categoría' }, ...categorias.map((valor) => ({ value: valor, label: valor }))]} />
          <AreaTextoComponent id={`${id}-leccion`} label="Lección aprendida" required rows={3} value={dato.leccion}
            error={error.leccion} maxLength={500} onChange={cambiar('leccion')}
            hint="¿Por qué fue necesaria la adenda? ¿Qué se debió preguntar o revisar antes de aprobar? Los agentes la usarán en las próximas historias." />
        </>
      )}
      {errorServidor && <AlertaComponent type="danger" title="No se pudo adjuntar">{errorServidor}</AlertaComponent>}
    </ModalComponent>
  );
};
