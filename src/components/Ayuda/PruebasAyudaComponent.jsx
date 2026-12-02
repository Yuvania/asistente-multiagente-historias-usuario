import React from 'react';
import { TarjetaComponent } from '../Comun/TarjetaComponent';
import { TablaAyudaComponent } from './TablaAyudaComponent';
import { Caja, Flecha as FlechaBase, Grupo, Punta } from './DiagramaPiezaComponent';
import { PASO_PRUEBAS, PLAYWRIGHT_Y_MCP, PUNTO_PRUEBAS } from '../../data/ayudaDocumentacion';

const P = 'pruebas';
const Flecha = (props) => <FlechaBase prefijo={P} {...props} />;

// Diagrama de las pruebas automatizadas: se ordenan desde la aplicación y todo corre en GitHub Actions.
const DiagramaPruebas = () => (
  <figure className="ayuda-diagrama">
    <div className="ayuda-diagrama__lienzo">
      <svg viewBox="0 0 1000 600" role="img" aria-labelledby="pruebas-titulo" aria-describedby="pruebas-descripcion">
        <title id="pruebas-titulo">Cómo corren las pruebas automatizadas</title>
        <desc id="pruebas-descripcion">
          La persona ordena la ejecución desde la aplicación; la API arranca un workflow en GitHub Actions. Ahí
          Playwright recorre la aplicación en un navegador real. Si un caso falla, el Agente de Pruebas usa Playwright
          MCP para revisar la aplicación y Azure OpenAI para explicar la causa. El tablero muestra el resultado.
        </desc>
        <Punta prefijo={P} />

        <Caja x={20} y={60} ancho={135} alto={70} titulo="Persona" detalle="elige qué probar" variante="diagrama__caja--persona" />

        <Grupo x={185} y={25} ancho={260} alto={200} titulo="Container Apps · aplicación en vivo" />
        <Caja x={205} y={55} ancho={220} alto={65} titulo="Aplicación" detalle="Mantenimiento › Pruebas" />
        <Caja x={205} y={150} ancho={220} alto={60} titulo="API" detalle="no corre las pruebas" />

        <Grupo x={185} y={265} ancho={555} alto={240} titulo="GitHub Actions · una máquina por ejecución" />
        <Caja x={205} y={300} ancho={220} alto={80} titulo="Playwright" detalle="casos e2e · web, tablet, móvil" />
        <Caja x={475} y={300} ancho={245} alto={80} titulo="Aplicación en Docker" detalle="misma imagen · API simulada" />
        <Caja x={205} y={415} ancho={220} alto={70} titulo="Agente de Pruebas" detalle="solo si un caso falla" variante="diagrama__caja--agente" />
        <Caja x={475} y={415} ancho={245} alto={70} titulo="Playwright MCP" detalle="navegador · solo lectura y navegación" variante="diagrama__caja--agente" />

        <Caja x={205} y={530} ancho={220} alto={55} titulo="Azure OpenAI" detalle="explica la causa" variante="diagrama__caja--azure" />
        <Caja x={770} y={300} ancho={210} alto={80} titulo="Evidencias en GitHub" detalle="captura · video · traza" variante="diagrama__caja--externo" />

        <Flecha d="M155 90 H203" numero={1} nx={179} ny={90} />
        <Flecha d="M315 122 V148" />
        <Flecha d="M315 212 V263" numero={2} nx={340} ny={240} />
        <Flecha d="M427 340 H473" numero={3} nx={450} ny={340} />
        <Flecha d="M427 450 H473" numero={4} nx={450} ny={450} doble />
        <Flecha d="M597 413 V382" numero={5} nx={622} ny={398} />
        <Flecha d="M315 487 V528" numero={6} nx={340} ny={507} />
        <Flecha d="M722 340 H768" numero={7} nx={745} ny={322} />
        <Flecha d="M875 298 V180 H427" numero={8} nx={650} ny={180} />
      </svg>
    </div>
    <figcaption className="ayuda-diagrama__nota">Cada número es un paso de la lista de abajo. En el celular, deslice el diagrama a los lados.</figcaption>
  </figure>
);

// Pruebas automatizadas: un diagrama, los pasos numerados y la diferencia entre Playwright y Playwright MCP.
export const PruebasAyudaComponent = () => (
  <>
    <TarjetaComponent title="Pruebas automatizadas con Playwright" subtitle="Se ordenan desde la aplicación, pero todo corre en GitHub">
      <DiagramaPruebas />
      <ol className="ayuda-item__puntos ayuda-pasos-numerados">
        {PASO_PRUEBAS.map((texto) => <li key={texto}>{texto}</li>)}
      </ol>
    </TarjetaComponent>
    <TarjetaComponent title="Playwright y Playwright MCP" subtitle="Se llaman parecido, pero hacen cosas distintas">
      <TablaAyudaComponent
        etiqueta="Playwright y Playwright MCP"
        claveFila="que"
        columnas={[
          { titulo: 'Qué es', clave: 'que' },
          { titulo: 'Quién lo usa', clave: 'quien' },
          { titulo: 'Para qué', clave: 'para' },
        ]}
        filas={PLAYWRIGHT_Y_MCP}
      />
      <ul className="ayuda-item__puntos">
        {PUNTO_PRUEBAS.map((texto) => <li key={texto}>{texto}</li>)}
      </ul>
    </TarjetaComponent>
  </>
);
