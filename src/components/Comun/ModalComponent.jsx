import React, { useEffect, useId, useRef } from 'react';
import { X } from 'lucide-react';

/**
 * Ventana modal estándar: título, botón para cerrar, contenido y pie con los botones.
 * Se cierra con Escape o con la X; el foco entra al primer campo (o al primer botón) al abrirse.
 */
export const ModalComponent = ({ titulo, subtitulo, onCerrar, children, pie, ancho = 'mediano', comoFormulario, onEnviar }) => {
  const idTitulo = useId();
  const cuerpoRef = useRef(null);

  useEffect(() => {
    const primero = cuerpoRef.current?.querySelector('input, select, textarea, button');
    primero?.focus();
  }, []);

  useEffect(() => {
    const alPresionar = (evento) => {
      if (evento.key === 'Escape') onCerrar?.();
    };
    document.addEventListener('keydown', alPresionar);
    return () => document.removeEventListener('keydown', alPresionar);
  }, [onCerrar]);

  const Contenedor = comoFormulario ? 'form' : 'section';
  const propiedad = comoFormulario
    ? { onSubmit: (evento) => { evento.preventDefault(); onEnviar?.(); }, noValidate: true }
    : {};

  return (
    <div className="modal-backdrop" onClick={onCerrar}>
      <Contenedor
        className={`modal-content modal-estandar modal-estandar--${ancho}`}
        role="dialog"
        aria-modal="true"
        aria-labelledby={idTitulo}
        onClick={(evento) => evento.stopPropagation()}
        {...propiedad}
      >
        <header className="modal-estandar__encabezado">
          <div>
            <h2 id={idTitulo} className="modal-estandar__titulo">{titulo}</h2>
            {subtitulo && <p className="modal-estandar__subtitulo">{subtitulo}</p>}
          </div>
          <button type="button" className="modal-estandar__cerrar" aria-label="Cerrar" onClick={onCerrar}>
            <X size={18} aria-hidden="true" />
          </button>
        </header>
        <div className="modal-estandar__cuerpo" ref={cuerpoRef}>{children}</div>
        {pie && <footer className="modal-estandar__pie">{pie}</footer>}
      </Contenedor>
    </div>
  );
};

export default ModalComponent;
