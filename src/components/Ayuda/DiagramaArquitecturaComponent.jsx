import React from 'react';

// Diagrama de las tecnologías y cómo se hablan. Cada número es una fila de la tabla «Cómo se hablan».
// Las flechas son rectas y no se cruzan: cada pieza de la aplicación habla con los servicios de su misma fila.
// Colores solo con variables del tema (marca «Ciruela corporativa»), así se ve igual en modo claro y oscuro.

const Caja = ({ x, y, ancho, alto, titulo, detalle, variante = '' }) => (
  <g>
    <rect className={`diagrama__caja ${variante}`} x={x} y={y} width={ancho} height={alto} rx="8" />
    <text className="diagrama__titulo" x={x + ancho / 2} y={y + (detalle ? alto / 2 - 4 : alto / 2 + 5)} textAnchor="middle">{titulo}</text>
    {detalle && (
      <text className="diagrama__detalle" x={x + ancho / 2} y={y + alto / 2 + 15} textAnchor="middle">{detalle}</text>
    )}
  </g>
);

const Grupo = ({ x, y, ancho, alto, titulo }) => (
  <g>
    <rect className="diagrama__grupo" x={x} y={y} width={ancho} height={alto} rx="12" />
    <text className="diagrama__grupo-titulo" x={x + 14} y={y + 20}>{titulo}</text>
  </g>
);

// Flecha con su número en el medio; doble si la conversación va y vuelve.
const Flecha = ({ d, numero, nx, ny, doble = false }) => (
  <g>
    <path className="diagrama__flecha" d={d} markerEnd="url(#diagrama-punta)" markerStart={doble ? 'url(#diagrama-punta-inicio)' : undefined} />
    <circle className="diagrama__numero" cx={nx} cy={ny} r="11" />
    <text className="diagrama__numero-texto" x={nx} y={ny + 4} textAnchor="middle">{numero}</text>
  </g>
);

export const DiagramaArquitecturaComponent = () => (
  <figure className="ayuda-diagrama">
    <div className="ayuda-diagrama__lienzo">
      <svg viewBox="0 0 1000 720" role="img" aria-labelledby="diagrama-titulo" aria-describedby="diagrama-descripcion">
        <title id="diagrama-titulo">Tecnologías del sistema y cómo se comunican</title>
        <desc id="diagrama-descripcion">
          Las personas usan la aplicación web. La aplicación, la API, LangGraph y los agentes con sus servidores MCP
          corren en un contenedor en Render. La API habla con Entra ID, Azure SQL y Blob Storage; LangGraph envía las
          trazas a Application Insights; los agentes usan Azure OpenAI, Azure AI Search, Azure SQL y el repositorio de
          código del sistema. GitHub Actions prueba y publica cada cambio.
        </desc>
        <defs>
          <marker id="diagrama-punta" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">
            <path className="diagrama__punta" d="M0 0 L10 5 L0 10 z" />
          </marker>
          <marker id="diagrama-punta-inicio" viewBox="0 0 10 10" refX="1" refY="5" markerWidth="7" markerHeight="7" orient="auto">
            <path className="diagrama__punta" d="M10 0 L0 5 L10 10 z" />
          </marker>
        </defs>

        {/* Personas */}
        <Caja x={20} y={55} ancho={135} alto={80} titulo="Personas" detalle="Negocio · PO · analista" variante="diagrama__caja--persona" />

        {/* Aplicación: un contenedor Docker en Render */}
        <Grupo x={185} y={20} ancho={360} alto={590} titulo="Render · contenedor Docker" />
        <Caja x={205} y={55} ancho={320} alto={70} titulo="Aplicación web" detalle="React 18 · Vite" />
        <Caja x={205} y={165} ancho={320} alto={80} titulo="API" detalle="Python · FastAPI" />
        <Caja x={205} y={285} ancho={320} alto={70} titulo="Orquestación" detalle="LangGraph · pausas para las personas" />
        <rect className="diagrama__grupo diagrama__grupo--interno" x={205} y={395} width={320} height={195} rx="10" />
        <text className="diagrama__grupo-titulo" x={219} y={415}>Agentes · cada uno con su servidor MCP</text>
        <Caja x={220} y={428} ancho={140} alto={70} titulo="Analista" detalle="+ MCP" variante="diagrama__caja--agente" />
        <Caja x={370} y={428} ancho={140} alto={70} titulo="Asesor Técnico" detalle="+ MCP" variante="diagrama__caja--agente" />
        <Caja x={220} y={508} ancho={140} alto={70} titulo="Redactor-Revisor" detalle="+ MCP" variante="diagrama__caja--agente" />
        <Caja x={370} y={508} ancho={140} alto={70} titulo="Gestor de Cambios" detalle="+ MCP" variante="diagrama__caja--agente" />

        {/* Servicios: Microsoft Azure y el repositorio de cada sistema */}
        <Grupo x={585} y={20} ancho={400} alto={590} titulo="Microsoft Azure y repositorios" />
        <Caja x={600} y={55} ancho={370} alto={70} titulo="Microsoft Entra ID" detalle="inicio de sesión" variante="diagrama__caja--azure" />
        <Caja x={600} y={155} ancho={370} alto={45} titulo="Azure SQL · HU, flujos, sistemas y consumo" variante="diagrama__caja--azure" />
        <Caja x={600} y={210} ancho={370} alto={45} titulo="Blob Storage · Word y PDF" variante="diagrama__caja--azure" />
        <Caja x={600} y={285} ancho={370} alto={70} titulo="Application Insights" detalle="trazas · tokens · costo" variante="diagrama__caja--azure" />
        <Caja x={600} y={398} ancho={370} alto={52} titulo="Azure OpenAI" detalle="model router · tope de gasto" variante="diagrama__caja--azure" />
        <Caja x={600} y={463} ancho={370} alto={52} titulo="Azure AI Search (RAG)" detalle="estándares · checklist · lecciones" variante="diagrama__caja--azure" />
        <Caja x={600} y={528} ancho={370} alto={60} titulo="Azure SQL y repositorio del sistema" detalle="glosario, reglas, HU y código · solo lectura" variante="diagrama__caja--azure" />

        {/* GitHub Actions: prueba y publica */}
        <Caja x={185} y={650} ancho={800} alto={50} titulo="GitHub Actions · pruebas en cada cambio y despliegue automático a Render" variante="diagrama__caja--externo" />

        <Flecha d="M155 95 H203" numero={1} nx={179} ny={95} />
        <Flecha d="M525 90 H598" numero={2} nx={562} ny={90} />
        <Flecha d="M365 127 V163" numero={3} nx={390} ny={145} doble />
        <Flecha d="M525 178 H598" numero={4} nx={562} ny={178} />
        <Flecha d="M525 232 H598" numero={5} nx={562} ny={232} />
        <Flecha d="M365 247 V283" numero={6} nx={390} ny={265} doble />
        <Flecha d="M525 320 H598" numero={7} nx={562} ny={320} />
        <Flecha d="M365 357 V393" numero={8} nx={390} ny={375} doble />
        <Flecha d="M525 424 H598" numero={9} nx={562} ny={424} />
        <Flecha d="M525 489 H598" numero={10} nx={562} ny={489} />
        <Flecha d="M525 558 H598" numero={11} nx={562} ny={558} />
        <Flecha d="M365 648 V612" numero={12} nx={390} ny={630} />
      </svg>
    </div>
    <figcaption className="ayuda-diagrama__nota">Cada número se explica en la tabla «Cómo se hablan». En el celular, deslice el diagrama a los lados.</figcaption>
  </figure>
);

export default DiagramaArquitecturaComponent;
