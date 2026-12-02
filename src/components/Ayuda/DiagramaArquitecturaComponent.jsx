import React from 'react';
import { Caja, Flecha as FlechaBase, Grupo, Punta } from './DiagramaPiezaComponent';

// Diagrama de las tecnologías y cómo se hablan. Cada número es una fila de la tabla «Cómo se hablan».
// Las flechas son rectas y no se cruzan: cada pieza de la aplicación habla con los servicios de su misma fila.
// Colores solo con variables del tema (marca «Ciruela corporativa»), así se ve igual en modo claro y oscuro.

const P = 'arquitectura';
const Flecha = (props) => <FlechaBase prefijo={P} {...props} />;

export const DiagramaArquitecturaComponent = () => (
  <figure className="ayuda-diagrama">
    <div className="ayuda-diagrama__lienzo">
      <svg viewBox="0 0 1000 720" role="img" aria-labelledby="diagrama-titulo" aria-describedby="diagrama-descripcion">
        <title id="diagrama-titulo">Tecnologías del sistema y cómo se comunican</title>
        <desc id="diagrama-descripcion">
          Las personas usan la aplicación web. La aplicación, la API, LangGraph y los agentes con sus servidores MCP
          corren en un contenedor en Azure Container Apps, que lee las claves de Key Vault con su identidad
          administrada. La API habla con Entra ID, Azure SQL y Blob Storage; LangGraph envía las trazas a Application
          Insights; los agentes usan Azure OpenAI, Azure AI Search, Azure SQL y el repositorio de código del sistema.
          GitHub Actions prueba cada cambio y lo publica en Azure.
        </desc>
        <Punta prefijo={P} />

        {/* Personas */}
        <Caja x={20} y={55} ancho={135} alto={80} titulo="Personas" detalle="Negocio · PO · analista" variante="diagrama__caja--persona" />

        {/* Aplicación: un contenedor Docker en Azure Container Apps */}
        <Grupo x={185} y={20} ancho={360} alto={590} titulo="Azure Container Apps · contenedor Docker" />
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
        <Caja x={600} y={55} ancho={370} alto={45} titulo="Microsoft Entra ID · inicio de sesión" variante="diagrama__caja--azure" />
        <Caja x={600} y={106} ancho={370} alto={42} titulo="Key Vault · claves (identidad administrada)" variante="diagrama__caja--azure" />
        <Caja x={600} y={155} ancho={370} alto={45} titulo="Azure SQL · HU, flujos, sistemas y consumo" variante="diagrama__caja--azure" />
        <Caja x={600} y={210} ancho={370} alto={45} titulo="Blob Storage · Word y PDF" variante="diagrama__caja--azure" />
        <Caja x={600} y={285} ancho={370} alto={70} titulo="Application Insights" detalle="trazas · tokens · costo" variante="diagrama__caja--azure" />
        <Caja x={600} y={398} ancho={370} alto={52} titulo="Azure OpenAI" detalle="model router · tope de gasto" variante="diagrama__caja--azure" />
        <Caja x={600} y={463} ancho={370} alto={52} titulo="Azure AI Search (RAG)" detalle="estándares · checklist · lecciones" variante="diagrama__caja--azure" />
        <Caja x={600} y={528} ancho={370} alto={60} titulo="Azure SQL y repositorio del sistema" detalle="glosario, reglas, HU y código · solo lectura" variante="diagrama__caja--azure" />

        {/* GitHub Actions: prueba y publica */}
        <Caja x={185} y={650} ancho={800} alto={50} titulo="GitHub Actions · prueba cada cambio y lo publica en Azure (OIDC, sin clave)" variante="diagrama__caja--externo" />

        <Flecha d="M155 95 H203" numero={1} nx={179} ny={95} />
        <Flecha d="M525 78 H598" numero={2} nx={562} ny={78} />
        <Flecha d="M545 127 H598" numero={13} nx={572} ny={127} />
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
