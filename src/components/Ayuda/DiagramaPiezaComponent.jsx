import React from 'react';

// Piezas de los diagramas de la Ayuda (SVG). Los colores salen de las clases .diagrama__* (variables del tema).

export const Caja = ({ x, y, ancho, alto, titulo, detalle, variante = '' }) => (
  <g>
    <rect className={`diagrama__caja ${variante}`} x={x} y={y} width={ancho} height={alto} rx="8" />
    <text className="diagrama__titulo" x={x + ancho / 2} y={y + (detalle ? alto / 2 - 4 : alto / 2 + 5)} textAnchor="middle">{titulo}</text>
    {detalle && (
      <text className="diagrama__detalle" x={x + ancho / 2} y={y + alto / 2 + 15} textAnchor="middle">{detalle}</text>
    )}
  </g>
);

export const Grupo = ({ x, y, ancho, alto, titulo }) => (
  <g>
    <rect className="diagrama__grupo" x={x} y={y} width={ancho} height={alto} rx="12" />
    <text className="diagrama__grupo-titulo" x={x + 14} y={y + 20}>{titulo}</text>
  </g>
);

// Puntas de flecha; ``prefijo`` evita ids repetidos si hay dos diagramas en la misma página.
export const Punta = ({ prefijo }) => (
  <defs>
    <marker id={`${prefijo}-punta`} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">
      <path className="diagrama__punta" d="M0 0 L10 5 L0 10 z" />
    </marker>
    <marker id={`${prefijo}-punta-inicio`} viewBox="0 0 10 10" refX="1" refY="5" markerWidth="7" markerHeight="7" orient="auto">
      <path className="diagrama__punta" d="M10 0 L0 5 L10 10 z" />
    </marker>
  </defs>
);

// Flecha con su número en el medio; doble si la conversación va y vuelve.
export const Flecha = ({ prefijo, d, numero, nx, ny, doble = false }) => (
  <g>
    <path className="diagrama__flecha" d={d} markerEnd={`url(#${prefijo}-punta)`}
      markerStart={doble ? `url(#${prefijo}-punta-inicio)` : undefined} />
    {numero !== undefined && (
      <>
        <circle className="diagrama__numero" cx={nx} cy={ny} r="11" />
        <text className="diagrama__numero-texto" x={nx} y={ny + 4} textAnchor="middle">{numero}</text>
      </>
    )}
  </g>
);
