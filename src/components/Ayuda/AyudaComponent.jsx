import React from 'react';
import { TituloPaginaComponent } from '../Comun/TituloPaginaComponent';
import { SeccionesConPestanasComponent } from '../HistoriaUsuario/detalle/SeccionesConPestanasComponent';
import { EjemploHuAyudaComponent } from './EjemploHuAyudaComponent';
import { EquipoAyudaComponent } from './EquipoAyudaComponent';
import { ArquitecturaAyudaComponent } from './ArquitecturaAyudaComponent';
import { GobernanzaAyudaComponent } from './GobernanzaAyudaComponent';
import { PruebasAyudaComponent } from './PruebasAyudaComponent';

// Lo de uso diario (pasos del asistente, acciones sobre una HU, lo que falta definir y el diseño) está en el
// manual de usuario en PDF; aquí queda lo que explica el sistema.
const SECCIONES = [
  { id: 'arquitectura', titulo: 'Arquitectura', contenido: <ArquitecturaAyudaComponent /> },
  { id: 'ejemplo', titulo: 'Ejemplo de HU generada', contenido: <EjemploHuAyudaComponent /> },
  // Documento de gobernanza de la IA: fichas de los agentes, política de uso, baja confianza y amenazas.
  { id: 'gobernanza', titulo: 'Gobernanza', contenido: <GobernanzaAyudaComponent /> },
  { id: 'pruebas', titulo: 'Pruebas automatizadas', contenido: <PruebasAyudaComponent /> },
  { id: 'equipo', titulo: 'Equipo', contenido: <EquipoAyudaComponent /> },
];

export const AyudaComponent = () => (
  <div>
    <TituloPaginaComponent
      title="Centro de Ayuda y Documentación"
      description="Cómo funciona el sistema de Historias de Usuario. Para dudas puntuales, use el chat de ayuda (botón «¿Cómo se usa?», abajo a la derecha)."
    />
    <SeccionesConPestanasComponent etiqueta="Secciones de la ayuda" inicial="arquitectura" secciones={SECCIONES} />
  </div>
);
