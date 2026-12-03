import React, { useState } from 'react';
import { Download, FileText, FileType2, Trash2, Upload } from 'lucide-react';
import { AlertaComponent } from '../../Comun/AlertaComponent';
import { BotonComponent } from '../../Comun/BotonComponent';
import { BotonIconoComponent } from '../../Comun/BotonIconoComponent';
import { TarjetaComponent } from '../../Comun/TarjetaComponent';
import { InsigniaComponent } from '../../Comun/InsigniaEstadoComponent';
import { useConfirmacion } from '../../Comun/ConfirmacionComponent';
import { useSesion } from '../../Sesion/SesionContext';
import { ACCION } from '../../../config/acciones';
import { useDocumentosHistoria } from '../../../hooks/useDocumentosHistoria';
import { descargarPdf } from '../../../utils/exportarPdf';
import { descargarWord } from '../../../utils/exportarWord';
import { etiquetaHistoria } from '../../../utils/plantillaHu';
import { etiquetaRevision } from '../../../utils/revisiones';
import { TIPO_DOCUMENTO, formatoFecha, formatoTamano } from '../../../utils/documentosHu';
import { FormularioDocumentoComponent } from './FormularioDocumentoComponent';

// Pestaña «Documentos» del detalle: la HU generada (Word o PDF de la revisión vigente) y los documentos adjuntos.
// Un solo «Adjuntar documento» con su tipo (HU firmada, Adenda u Otro). Adjuntar a tiempo la firmada y las adendas es
// responsabilidad del Product Owner; las reglas (quién, cuándo y qué archivo) las valida el servidor.

// Firmada en verde y adenda en ámbar (las mismas insignias que en el listado); lo demás en gris.
const VARIANTE_TIPO = { firmada: 'firmada', adenda: 'adenda' };

const TEXTO_ADJUNTO = {
  firmada: 'Se adjuntó la HU firmada: la HU quedó firmada.',
  adenda: 'Se adjuntó la adenda y se guardó la lección aprendida. La HU sigue firmada.',
  otro: 'Se adjuntó el documento.',
};

export const SeccionDocumentosComponent = ({ story, onCrearHuNueva }) => {
  const { puede } = useSesion();
  const confirmar = useConfirmacion();
  const { datos, cargando, error, subir, eliminar, descargar } = useDocumentosHistoria(story.id);
  const [adjuntando, setAdjuntando] = useState(false);
  const [mensaje, setMensaje] = useState(null);

  const lista = datos?.documentos ?? [];
  const resumen = datos?.resumen ?? { firmada: false, adendas: 0 };
  const configurado = datos?.almacenamiento_configurado !== false;
  const puedeAdjuntar = puede(ACCION.HISTORIA_DOCUMENTO_ADJUNTAR) && configurado;
  const puedeEliminar = puede(ACCION.HISTORIA_DOCUMENTO_ELIMINAR);

  const accion = async (tarea, texto) => {
    setMensaje(null);
    try {
      await tarea();
      if (texto) setMensaje({ tipo: 'success', texto });
    } catch (causa) {
      setMensaje({ tipo: 'danger', texto: causa?.message || 'No se pudo completar la acción.' });
    }
  };

  const enviar = async (envio) => {
    await subir(envio);
    setAdjuntando(false);
    setMensaje({ tipo: 'success', texto: TEXTO_ADJUNTO[envio.tipo] });
  };

  const quitar = async (documento) => {
    const efecto = {
      firmada: ' y la HU volverá a estar Aprobada',
      adenda: '. La lección aprendida se conserva',
    }[documento.tipo] ?? '';
    const ok = await confirmar({
      titulo: `Eliminar ${(TIPO_DOCUMENTO[documento.tipo] ?? 'documento').toLowerCase()}`,
      mensaje: `Se eliminará «${documento.nombre}»${efecto}. Queda registrado quién lo eliminó.`,
      textoConfirmar: 'Eliminar',
      peligro: true,
    });
    if (ok) await accion(() => eliminar(documento), 'Se eliminó el documento.');
  };

  return (
    <div className="documentos">
      {datos && !configurado && (
        <AlertaComponent type="warning" title="No se pueden adjuntar documentos">
          El almacenamiento de documentos no está configurado. Avise a quien administra la aplicación.
        </AlertaComponent>
      )}
      {error && <AlertaComponent type="danger" title="No se pudieron consultar los documentos">{error}</AlertaComponent>}
      {mensaje && <AlertaComponent type={mensaje.tipo}>{mensaje.texto}</AlertaComponent>}

      <div className="documentos__acciones">
        {puedeAdjuntar && (
          <BotonComponent variant="primary" icon={Upload} onClick={() => { setMensaje(null); setAdjuntando(true); }}>
            Adjuntar documento
          </BotonComponent>
        )}
        {resumen.firmada && puede(ACCION.HISTORIA_CREAR) && (
          <BotonComponent variant="secondary" icon={FileText} onClick={onCrearHuNueva}>Crear HU nueva</BotonComponent>
        )}
      </div>
      {adjuntando && (
        <FormularioDocumentoComponent
          maximoMb={datos?.tamano_maximo_mb}
          categorias={datos?.categorias_leccion}
          onEnviar={enviar}
          onCancelar={() => setAdjuntando(false)}
        />
      )}

      <TarjetaComponent title="Documentos de la HU" subtitle="La HU generada se arma al descargarla con la revisión vigente">
        <div className="documentos__tabla-contenedor">
          <table className="documentos__tabla" aria-label="Documentos de la HU">
            <thead>
              <tr><th scope="col">Documento</th><th scope="col">Tipo</th><th scope="col">Revisión</th><th scope="col">Subido</th><th scope="col"><span className="sr-only">Acciones</span></th></tr>
            </thead>
            <tbody>
              <tr>
                <td data-etiqueta="Documento">{etiquetaHistoria(story)} — {story.title}</td>
                <td data-etiqueta="Tipo"><InsigniaComponent variant="borrador">HU generada</InsigniaComponent></td>
                <td data-etiqueta="Revisión">{etiquetaRevision(story)}</td>
                <td data-etiqueta="Subido">Se arma al descargar</td>
                <td className="documentos__celda-botones">
                  <div className="documentos__botones">
                    <BotonComponent size="sm" variant="secondary" icon={FileType2} onClick={() => accion(() => descargarWord(story))}>Word</BotonComponent>
                    <BotonComponent size="sm" variant="secondary" icon={FileText} onClick={() => accion(() => descargarPdf(story))}>PDF</BotonComponent>
                  </div>
                </td>
              </tr>
              {lista.map((documento) => (
                <tr key={documento.id}>
                  <td data-etiqueta="Documento">
                    <span className="documentos__nombre">{documento.nombre}</span>
                    <span className="documentos__dato">{documento.formato} · {formatoTamano(documento.tamano)}</span>
                    {documento.tipo === 'adenda' && (
                      <span className="documentos__adenda">
                        <span><strong>Qué cambia:</strong> {documento.motivo}</span>
                        <span><strong>Lección aprendida:</strong> {documento.leccion}</span>
                      </span>
                    )}
                    {documento.tipo === 'otro' && documento.motivo && <span className="documentos__dato">{documento.motivo}</span>}
                  </td>
                  <td data-etiqueta="Tipo">
                    <InsigniaComponent variant={VARIANTE_TIPO[documento.tipo] ?? 'borrador'}>
                      {TIPO_DOCUMENTO[documento.tipo] ?? documento.tipo}
                    </InsigniaComponent>
                  </td>
                  <td data-etiqueta="Revisión">Rev. {documento.revision}</td>
                  <td data-etiqueta="Subido">{documento.subido_por || 'Sin identificar'} · {formatoFecha(documento.subido_en)}</td>
                  <td className="documentos__celda-botones">
                    <div className="documentos__botones">
                      <BotonIconoComponent icon={Download} etiqueta={`Descargar ${documento.nombre}`} onClick={() => accion(() => descargar(documento))} />
                      {puedeEliminar && (
                        <BotonIconoComponent icon={Trash2} variant="danger" etiqueta={`Eliminar ${documento.nombre}`} onClick={() => quitar(documento)} />
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {cargando && !datos && <p className="form-hint">Consultando los documentos…</p>}
      </TarjetaComponent>
    </div>
  );
};
