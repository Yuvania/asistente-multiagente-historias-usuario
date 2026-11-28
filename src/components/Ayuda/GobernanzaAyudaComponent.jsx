import React from 'react';
import { TarjetaComponent } from '../Comun/TarjetaComponent';
import { TarjetaItemsAyudaComponent } from './TarjetaItemsAyudaComponent';
import {
  AMENAZA, ESCALADO_CONFIANZA, FICHA_AGENTE, FICHA_COMUN, GOBIERNO, POLITICA_USO, PRINCIPIO_GOBERNANZA,
} from '../../data/ayudaGobernanza';

// Ayuda › Gobernanza: el documento de gobernanza de la IA (fichas de los agentes, política de uso aceptable,
// escalado por baja confianza, mapa de amenazas y quién decide). Los textos están en src/data/ayudaGobernanza.js.
const idGrupo = (id) => `ayuda-gobernanza-${id}`;

const ListaPunto = ({ lista }) => (
  <ul className="ayuda-item__puntos">
    {lista.map((texto) => <li key={texto}>{texto}</li>)}
  </ul>
);

const Dato = ({ titulo, children }) => (
  <p className="ayuda-item__texto"><strong>{titulo}:</strong> {children}</p>
);

// Ficha de un agente (Model Card): propósito, qué hace solo, qué necesita una persona, qué tiene prohibido y sus datos.
const FichaAgente = ({ ficha }) => (
  <TarjetaComponent title={ficha.nombre} subtitle={ficha.proposito}>
    <div className="ayuda-lista">
      <div className="ayuda-item">
        <h5 className="ayuda-item__titulo">Hace solo</h5>
        <ListaPunto lista={ficha.solo} />
      </div>
      <div className="ayuda-item">
        <h5 className="ayuda-item__titulo">Necesita a una persona</h5>
        <ListaPunto lista={ficha.persona} />
      </div>
      <div className="ayuda-item">
        <h5 className="ayuda-item__titulo">Tiene prohibido</h5>
        <ListaPunto lista={ficha.prohibido} />
      </div>
      <div className="ayuda-item">
        <Dato titulo="Herramientas">{ficha.herramientas}</Dato>
        <Dato titulo="Modelo">{ficha.modelo}</Dato>
        <Dato titulo="Umbral de confianza">{ficha.umbral}</Dato>
        <Dato titulo="Métricas">{ficha.metricas}</Dato>
        <Dato titulo="Riesgo conocido">{ficha.riesgos}</Dato>
      </div>
    </div>
  </TarjetaComponent>
);

const LISTA_GRUPO = [
  {
    id: 'principio',
    titulo: 'Principio',
    contenido: (
      <TarjetaComponent title="Cómo se gobierna la IA en este proyecto" subtitle={PRINCIPIO_GOBERNANZA.cita}>
        <ListaPunto lista={PRINCIPIO_GOBERNANZA.puntos} />
      </TarjetaComponent>
    ),
  },
  {
    id: 'fichas',
    titulo: 'Fichas de los agentes',
    contenido: (
      <>
        <TarjetaItemsAyudaComponent
          title="Fichas de los agentes (Model Cards)"
          subtitle="Lo común a todos; abajo, la ficha de cada uno"
          items={FICHA_COMUN}
        />
        {FICHA_AGENTE.map((ficha) => <FichaAgente key={ficha.nombre} ficha={ficha} />)}
      </>
    ),
  },
  {
    id: 'politica',
    titulo: 'Política de uso',
    contenido: (
      <TarjetaItemsAyudaComponent
        title="Política de uso aceptable de los agentes"
        subtitle="Qué pueden hacer solos, qué necesita a una persona y qué está prohibido"
        items={POLITICA_USO}
      />
    ),
  },
  {
    id: 'confianza',
    titulo: 'Baja confianza',
    contenido: (
      <TarjetaItemsAyudaComponent
        title="Escalado por baja confianza"
        subtitle="Un agente que reconoce sus límites y pasa el caso a una persona es más confiable que uno que siempre responde"
        items={ESCALADO_CONFIANZA}
      />
    ),
  },
  {
    id: 'amenazas',
    titulo: 'Amenazas',
    contenido: (
      <TarjetaItemsAyudaComponent
        title="Mapa de amenazas"
        subtitle="Qué podría salir mal y cómo se evita"
        items={AMENAZA}
      />
    ),
  },
  {
    id: 'gobierno',
    titulo: 'Quién decide',
    contenido: <TarjetaItemsAyudaComponent title="Quién decide" subtitle="Las personas y las revisiones" items={GOBIERNO} />,
  },
];

const irAGrupo = (evento, id) => {
  evento.preventDefault();
  document.getElementById(idGrupo(id))?.scrollIntoView({ behavior: 'smooth', block: 'start' });
};

export const GobernanzaAyudaComponent = () => (
  <>
    <nav className="ayuda-indice" aria-label="Contenido de Gobernanza">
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
