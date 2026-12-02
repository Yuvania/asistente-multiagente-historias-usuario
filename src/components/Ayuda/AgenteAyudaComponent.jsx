import React from 'react';
import { TarjetaComponent } from '../Comun/TarjetaComponent';
import { TablaAyudaComponent } from './TablaAyudaComponent';
import { AGENTES, PROPIEDAD_AGENTE } from '../../data/ayudaDocumentacion';

// Los agentes en dos tablas cortas: qué hace cada uno y por qué son agentes.
export const AgenteAyudaComponent = () => (
  <>
    <TarjetaComponent title="Los agentes" subtitle="Cuatro en el flujo de HU y el Agente de Pruebas. Todo lo que consultan es del sistema de la HU">
      <TablaAyudaComponent
        etiqueta="Qué hace cada agente"
        claveFila="nombre"
        columnas={[
          { titulo: 'Agente', clave: 'nombre' },
          { titulo: 'Qué hace', clave: 'hace' },
          { titulo: 'Qué consulta', clave: 'consulta' },
        ]}
        filas={AGENTES}
      />
    </TarjetaComponent>
    <TarjetaComponent title="Por qué son agentes" subtitle="Lo que cumplen todos">
      <TablaAyudaComponent
        etiqueta="Por qué son agentes"
        claveFila="titulo"
        columnas={[{ titulo: 'Propiedad', clave: 'titulo' }, { titulo: 'Cómo lo cumple', clave: 'texto' }]}
        filas={PROPIEDAD_AGENTE}
      />
    </TarjetaComponent>
  </>
);
