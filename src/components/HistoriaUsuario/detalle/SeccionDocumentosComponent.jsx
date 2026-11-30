import React, { useState } from 'react';
import { Download, FilePlus2, FileSignature, FileText, FileType2, Trash2 } from 'lucide-react';
import { AlertaComponent } from '../../Comun/AlertaComponent';
import { BotonComponent } from '../../Comun/BotonComponent';
import { BotonIconoComponent } from '../../Comun/BotonIconoComponent';
import { TarjetaComponent } from '../../Comun/TarjetaComponent';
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

// Pestaña «Documentos» del detalle: la HU generada (Word o PDF de la revisión vigente), la HU firmada y sus adendas.
// Aquí se adjuntan y se descargan; las reglas (quién, cuándo y qué archivo) las valida el servidor.
export const SeccionDocumentosComponent = ({ story, onCrearHuNueva }) => {
  const { puede } = useSesion();
  const confirmar = useConfirmacion();
  const { datos, cargando, error, subir, eliminar, descargar } = useDocumentosHistoria(story.id);
  const [formulario, setFormulario] = useState(null);
  const [mensaje, setMensaje] = useState(null);

  const lista = datos?.documentos ?? [];
  const resumen = datos?.resumen ?? { firmada: false, adendas: 0 };
  const configurado = datos?.almacenamiento_configurado !== false;
  const aprobada = story.status === 'aprobada';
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
    setFormulario(null);
    setMensaje({ tipo: 'success', texto: envio.tipo === 'firmada' ? 'Se adjuntó la HU firmada: la HU quedó firmada.' : 'Se adjuntó la adenda y se guardó la lección aprendida.' });
  };

  const quitar = async (documento) => {
    const esFirmada = documento.tipo === 'firmada';
    const ok = await confirmar({
      titulo: `Eliminar ${TIPO_DOCUMENTO[documento.tipo].toLowerCase()}`,
      mensaje: esFirmada
        ? `Se eliminará «${documento.nombre}» y la HU volverá a estar aprobada sin firmar. Queda registrado quién lo eliminó.`
        : `Se eliminará «${documento.nombre}». La lección aprendida se conserva. Queda registrado quién lo eliminó.`,
      textoConfirmar: 'Eliminar',
      peligro: true,
    });
    if (ok) await accion(() => eliminar(documento), 'Se eliminó el documento.');
  };

  return (
    <div className="documentos">
      {!aprobada && (
        <AlertaComponent type="info" title="La HU todavía no está aprobada">
          La HU firmada se adjunta cuando el Product Owner la apruebe. Mientras tanto puede descargar la HU generada.
        </AlertaComponent>
      )}
      {aprobada && !resumen.firmada && (
        <AlertaComponent type="warning" title="Aprobada, falta la HU firmada">
          Descargue la HU, fírmela fuera de la aplicación y adjúntela aquí. Al adjuntarla, la HU queda firmada y ya no admite revisiones.
        </AlertaComponent>
      )}
      {resumen.firmada && (
        <AlertaComponent type="success" title={`HU firmada${resumen.firmada_en ? ` el ${formatoFecha(resumen.firmada_en)}` : ''}`}>
          Ya no admite revisiones ni ediciones. Si cambia la funcionalidad, cree una HU nueva; si el cambio es solo de forma, adjunte una adenda.
        </AlertaComponent>
      )}
      {datos && !configurado && (
        <AlertaComponent type="warning" title="No se pueden adjuntar documentos">
          El almacenamiento de documentos no está configurado. Avise a quien administra la aplicación.
        </AlertaComponent>
      )}
      {error && <AlertaComponent type="danger" title="No se pudieron consultar los documentos">{error}</AlertaComponent>}
      {mensaje && <AlertaComponent type={mensaje.tipo}>{mensaje.texto}</AlertaComponent>}

      {!formulario && (
        <div className="documentos__acciones">
          {aprobada && !resumen.firmada && puedeAdjuntar && (
            <BotonComponent variant="primary" icon={FileSignature} onClick={() => setFormulario('firmada')}>Adjuntar HU firmada</BotonComponent>
          )}
          {resumen.firmada && puedeAdjuntar && (
            <BotonComponent variant="secondary" icon={FilePlus2} onClick={() => setFormulario('adenda')}>Adjuntar adenda</BotonComponent>
          )}
          {resumen.firmada && puede(ACCION.HISTORIA_CREAR) && (
            <BotonComponent variant="secondary" icon={FileText} onClick={onCrearHuNueva}>Crear HU nueva</BotonComponent>
          )}
        </div>
      )}
      {formulario && (
        <FormularioDocumentoComponent
          tipo={formulario}
          maximoMb={datos?.tamano_maximo_mb}
          categorias={datos?.categorias_leccion}
          onEnviar={enviar}
          onCancelar={() => setFormulario(null)}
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
                <td data-etiqueta="Tipo">HU generada</td>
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
                  </td>
                  <td data-etiqueta="Tipo">{TIPO_DOCUMENTO[documento.tipo] ?? documento.tipo}</td>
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
