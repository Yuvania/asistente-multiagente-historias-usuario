import React from 'react';
import { TarjetaComponent } from '../Comun/TarjetaComponent';
import { TarjetaItemsAyudaComponent } from './TarjetaItemsAyudaComponent';
import { AgenteAyudaComponent } from './AgenteAyudaComponent';
import { FlujoAyudaComponent } from './FlujoAyudaComponent';
import { DiagramaArquitecturaComponent } from './DiagramaArquitecturaComponent';
import { TablaAyudaComponent } from './TablaAyudaComponent';
import {
  CAPA_ARQUITECTURA, CONEXION_ARQUITECTURA, FLUJO_CONSULTA, FLUJO_PRUEBAS, IA_ARQUITECTURA, MIGRACION_AZURE,
  NOTA_FLUJO_CONSULTA, NOTA_FLUJO_PRUEBAS, PRODUCCION_ARQUITECTURA, RESUMEN_ARQUITECTURA, TECNOLOGIAS,
} from '../../data/ayudaDocumentacion';

const ListaPunto = ({ lista }) => (
  <ul className="ayuda-item__puntos">
    {lista.map((texto) => <li key={texto}>{texto}</li>)}
  </ul>
);

const idGrupo = (id) => `ayuda-arquitectura-${id}`;

// Grupos de la sección, en orden: para leer poco y entender. El manual en PDF tiene el detalle de uso.
const LISTA_GRUPO = [
  {
    id: 'funciona',
    titulo: 'Cómo funciona',
    contenido: (
      <>
        <TarjetaComponent title="En un minuto">
          <ListaPunto lista={RESUMEN_ARQUITECTURA} />
        </TarjetaComponent>
        <TarjetaComponent title="Las tecnologías y cómo se hablan" subtitle="Todo corre en Microsoft Azure: un contenedor en Azure Container Apps y servicios de Azure">
          <DiagramaArquitecturaComponent />
          <h5 className="ayuda-item__titulo ayuda-item__titulo--aparte">Cómo se hablan</h5>
          <TablaAyudaComponent
            etiqueta="Cómo se comunican las tecnologías"
            claveFila="numero"
            columnas={[
              { titulo: 'N.º', clave: 'numero', className: 'ayuda-tabla__numero' },
              { titulo: 'De → a', clave: 'de' },
              { titulo: 'Cómo', clave: 'como' },
              { titulo: 'Para qué', clave: 'para' },
            ]}
            filas={CONEXION_ARQUITECTURA}
          />
        </TarjetaComponent>
        <FlujoAyudaComponent
          title="Cómo viaja una consulta entre los agentes"
          subtitle="Desde que usted envía el requerimiento hasta que ve el resultado"
          pasos={FLUJO_CONSULTA}
          nota={NOTA_FLUJO_CONSULTA}
        />
        <FlujoAyudaComponent
          title="Cómo funcionan las pruebas automatizadas"
          subtitle="Se ordenan desde la aplicación, pero todo corre en GitHub"
          pasos={FLUJO_PRUEBAS}
          nota={NOTA_FLUJO_PRUEBAS}
        />
      </>
    ),
  },
  { id: 'agentes', titulo: 'Los agentes', contenido: <AgenteAyudaComponent /> },
  {
    id: 'tecnologias',
    titulo: 'Tecnologías',
    contenido: (
      <>
        <TarjetaComponent title="Con qué está hecha" subtitle="Cada tecnología y para qué se usa">
          <TablaAyudaComponent
            etiqueta="Tecnologías y para qué se usa cada una"
            claveFila="tema"
            columnas={[
              { titulo: 'Para qué', clave: 'tema' },
              { titulo: 'Tecnología', clave: 'tecnologia' },
              { titulo: 'Qué hace', clave: 'hace' },
            ]}
            filas={TECNOLOGIAS}
          />
        </TarjetaComponent>
        <TarjetaComponent title="Antes y ahora" subtitle="Qué cambió al pasar el prototipo a Azure">
          <TablaAyudaComponent
            etiqueta="Servicios antes y ahora"
            claveFila="tema"
            columnas={[
              { titulo: 'Para qué', clave: 'tema' },
              { titulo: 'Antes', clave: 'antes', className: 'ayuda-migracion__antes' },
              { titulo: 'Ahora', clave: 'ahora' },
            ]}
            filas={MIGRACION_AZURE}
          />
        </TarjetaComponent>
      </>
    ),
  },
  {
    id: 'capas',
    titulo: 'Capas y producción',
    contenido: (
      <>
        <TarjetaItemsAyudaComponent title="Capas del sistema" subtitle="Cada capa tiene una responsabilidad" items={CAPA_ARQUITECTURA} />
        <TarjetaComponent title="Pensado para producción" subtitle="Lo que ya está resuelto aunque sea un prototipo">
          <ListaPunto lista={PRODUCCION_ARQUITECTURA} />
        </TarjetaComponent>
        <TarjetaComponent title="Preparado para programar con IA" subtitle="Para que otra persona o herramienta de IA mantenga la estructura y el diseño">
          <ListaPunto lista={IA_ARQUITECTURA} />
        </TarjetaComponent>
      </>
    ),
  },
];

const irAGrupo = (evento, id) => {
  evento.preventDefault();
  document.getElementById(idGrupo(id))?.scrollIntoView({ behavior: 'smooth', block: 'start' });
};

// Arquitectura: cómo funciona (con el diagrama de tecnologías), los agentes, las tecnologías y las capas.
export const ArquitecturaAyudaComponent = () => (
  <>
    <nav className="ayuda-indice" aria-label="Contenido de Arquitectura">
      <ul className="ayuda-indice__lista">
        {LISTA_GRUPO.map((grupo) => (
          <li key={grupo.id}>
            <a className="ayuda-indice__enlace" href={`#${idGrupo(grupo.id)}`} onClick={(evento) => irAGrupo(evento, grupo.id)}>
              {grupo.titulo}
            </a>
          </li>
        ))}
      </ul>
    </nav>
    {LISTA_GRUPO.map((grupo) => (
      <section key={grupo.id} id={idGrupo(grupo.id)} className="ayuda-grupo" aria-labelledby={`${idGrupo(grupo.id)}-titulo`}>
        <h2 id={`${idGrupo(grupo.id)}-titulo`} className="ayuda-grupo__titulo">{grupo.titulo}</h2>
        {grupo.contenido}
      </section>
    ))}
  </>
);
