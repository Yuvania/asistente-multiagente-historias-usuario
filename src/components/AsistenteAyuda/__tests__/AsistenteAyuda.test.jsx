import React from 'react';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { AsistenteAyudaComponent } from '../AsistenteAyudaComponent';
import { AyudaComponent } from '../../Ayuda/AyudaComponent';
import { buscarPregunta } from '../../../data/ayudaChat';

const abrir = async (user) => {
  render(<AsistenteAyudaComponent />);
  await user.click(screen.getByRole('button', { name: 'Abrir chat de ayuda' }));
  return screen.getByRole('dialog', { name: 'Chat de ayuda' });
};

describe('chat de ayuda sin modelo', () => {
  it('abre con preguntas sugeridas y responde con texto fijo y pasos', async () => {
    const user = userEvent.setup();
    const panel = await abrir(user);
    await user.click(within(panel).getByRole('button', { name: '¿Cómo creo una historia?' }));
    const registro = within(panel).getByRole('log');
    expect(within(registro).getAllByRole('listitem').length).toBeGreaterThanOrEqual(5);
    expect(registro).toHaveTextContent(/presione «Crear»/);
  });

  it('explica que el código no es el identificador técnico', async () => {
    const user = userEvent.setup();
    const panel = await abrir(user);
    await user.click(within(panel).getByRole('button', { name: '¿Qué es el código de la HU?' }));
    expect(within(panel).getByRole('log')).toHaveTextContent(/HU-CODIGO-001/);
    expect(within(panel).getByRole('log')).toHaveTextContent(/GUID/);
  });

  it('busca por palabra clave y avisa cuando no entiende', async () => {
    const user = userEvent.setup();
    const panel = await abrir(user);
    await user.type(within(panel).getByLabelText('Escriba una palabra clave'), 'criterios');
    await user.click(within(panel).getByRole('button', { name: 'Enviar' }));
    expect(within(panel).getByRole('log')).toHaveTextContent(/Dado que/);
    await user.type(within(panel).getByLabelText('Escriba una palabra clave'), 'zzzz qqqq');
    await user.click(within(panel).getByRole('button', { name: 'Enviar' }));
    expect(within(panel).getByRole('log')).toHaveTextContent(/No tengo una respuesta fija/);
    expect(buscarPregunta('')).toBeNull();
  });

  it('se cierra desde el botón de cierre', async () => {
    const user = userEvent.setup();
    const panel = await abrir(user);
    await user.click(within(panel).getByRole('button', { name: 'Cerrar chat de ayuda' }));
    expect(screen.queryByRole('dialog', { name: 'Chat de ayuda' })).not.toBeInTheDocument();
  });
});

describe('página de Ayuda', () => {
  it('abre en Arquitectura: diagrama de tecnologías, cómo se hablan, agentes y tecnologías en tablas', async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><AyudaComponent /></MemoryRouter>);
    // Lo de uso diario va al manual en PDF: ya no hay pestañas de pasos, acciones ni pendientes.
    expect(screen.getAllByRole('tab').map((tab) => tab.textContent.replace(/^\d+\.\s*/, '')))
      .toEqual(['Arquitectura', 'Ejemplo de HU generada', 'Gobernanza', 'Pruebas automatizadas', 'Equipo']);
    const panel = screen.getByRole('tabpanel');
    const indice = within(panel).getByRole('navigation', { name: 'Contenido de Arquitectura' });
    expect(within(indice).getAllByRole('link').map((enlace) => enlace.textContent))
      .toEqual(['Cómo funciona', 'Los agentes', 'Tecnologías', 'Capas y producción']);

    // El diagrama de tecnologías y la tabla que explica cada número.
    expect(within(panel).getByRole('img', { name: 'Tecnologías del sistema y cómo se comunican' })).toBeInTheDocument();
    const conexion = within(panel).getByRole('table', { name: 'Cómo se comunican las tecnologías' });
    expect(within(conexion).getAllByRole('row')).toHaveLength(14);
    expect(within(conexion).getByText('Container Apps → Key Vault')).toBeInTheDocument();
    expect(within(conexion).getByText('Agente → Azure OpenAI')).toBeInTheDocument();
    expect(within(conexion).getByText(/Glosario, reglas, HU y código del sistema de la HU/)).toBeInTheDocument();

    const consulta = within(panel).getByText('Cómo viaja una consulta entre los agentes').closest('.card');
    ['Agente y su MCP', 'Fuentes', 'Azure OpenAI'].forEach((quien) => {
      expect(within(consulta).getByText(quien)).toBeInTheDocument();
    });
    expect(within(consulta).getAllByText('LangGraph')).toHaveLength(2);
    expect(within(consulta).getByText(/solo en el sistema de la HU/)).toBeInTheDocument();

    const pruebas = within(panel).getByText('Cómo funcionan las pruebas automatizadas').closest('.card');
    ['Conexión con GitHub', 'GitHub Actions', 'Playwright', 'Playwright MCP y Agente de Pruebas'].forEach((quien) => {
      expect(within(pruebas).getByText(quien)).toBeInTheDocument();
    });

    // Los agentes, en dos tablas cortas; el Asesor revisa el repositorio de cada sistema (con un ejemplo).
    const agentes = within(panel).getByRole('table', { name: 'Qué hace cada agente' });
    ['Agente Analista', 'Asesor Técnico', 'Redactor-Revisor', 'Gestor de Cambios', 'Agente de Pruebas'].forEach((agente) => {
      expect(within(agentes).getByRole('rowheader', { name: agente })).toBeInTheDocument();
    });
    expect(within(agentes).getByText(/sistema-matricula-demo/)).toBeInTheDocument();
    const propiedad = within(panel).getByRole('table', { name: 'Por qué son agentes' });
    ['Autonomía', 'Razonamiento', 'Herramientas', 'Memoria', 'Límites'].forEach((titulo) => {
      expect(within(propiedad).getByRole('rowheader', { name: titulo })).toBeInTheDocument();
    });

    // Tecnologías en una tabla: todo lo que hace el sistema.
    const tecnologia = within(panel).getByRole('table', { name: 'Tecnologías y para qué se usa cada una' });
    ['Model router', 'Observabilidad', 'Trazabilidad', 'Datos', 'Tope de gasto', 'Confiable', 'RAG', 'MCP'].forEach((tema) => {
      expect(within(tecnologia).getByRole('rowheader', { name: tema })).toBeInTheDocument();
    });
    expect(within(tecnologia).getByText('Azure SQL')).toBeInTheDocument();

    // Antes y ahora: cada servicio reemplazado con el de Azure que lo sustituye.
    const migracion = within(panel).getByRole('table', { name: 'Servicios antes y ahora' });
    [['Pinecone', /Azure AI Search/], ['Langfuse', /Application Insights/], [/Backblaze B2/, /Azure Blob Storage/], ['TiDB Cloud', 'Azure SQL']]
      .forEach(([antes, ahora]) => {
        const fila = within(migracion).getByText(antes).closest('tr');
        expect(within(fila).getByText(ahora)).toBeInTheDocument();
      });

    ['Capas del sistema', 'Pensado para producción', 'Preparado para programar con IA'].forEach((titulo) => {
      expect(within(panel).getByText(titulo)).toBeInTheDocument();
    });
    // Al manual: diseño, cómo se hace un cambio y el repositorio de pruebas.
    ['Paleta de colores', 'Cómo se hace un cambio', 'Repositorio de pruebas del Asesor Técnico', 'Qué hace cada opción del menú']
      .forEach((titulo) => expect(within(panel).queryByText(titulo)).not.toBeInTheDocument());

    // Pruebas automatizadas: diagrama, pasos numerados y la diferencia entre Playwright y Playwright MCP.
    await user.click(screen.getByRole('tab', { name: /Pruebas automatizadas/ }));
    const pruebasTab = screen.getByRole('tabpanel');
    expect(within(pruebasTab).getByRole('img', { name: 'Cómo corren las pruebas automatizadas' })).toBeInTheDocument();
    expect(within(pruebasTab).getAllByRole('listitem').length).toBeGreaterThanOrEqual(8);
    const playwright = within(pruebasTab).getByRole('table', { name: 'Playwright y Playwright MCP' });
    expect(within(playwright).getByRole('rowheader', { name: 'Playwright MCP' })).toBeInTheDocument();
    expect(within(playwright).getByText('Agente de Pruebas')).toBeInTheDocument();
    expect(within(pruebasTab).queryByText('Configuración (una sola vez)')).not.toBeInTheDocument();

    await user.click(screen.getByRole('tab', { name: /Ejemplo de HU generada/ }));
    expect(screen.getByRole('img', { name: /historia de usuario generada/i })).toBeInTheDocument();

    // Gobernanza: el documento con la ficha de cada agente, la política de uso, la baja confianza y las amenazas.
    await user.click(screen.getByRole('tab', { name: /Gobernanza/ }));
    const gobernanza = screen.getByRole('tabpanel');
    expect(within(within(gobernanza).getByRole('navigation', { name: 'Contenido de Gobernanza' })).getAllByRole('link')
      .map((enlace) => enlace.textContent))
      .toEqual(['Principio', 'Fichas de los agentes', 'Política de uso', 'Baja confianza', 'Amenazas', 'Quién decide']);
    ['Agente Analista', 'Asesor Técnico', 'Redactor-Revisor', 'Gestor de Cambios', 'Agente de Pruebas'].forEach((agente) => {
      expect(within(gobernanza).getByText(agente)).toBeInTheDocument();
    });
    ['Lo pueden hacer solos', 'Necesitan a una persona', 'Está prohibido', 'Inyección de instrucciones (prompt injection)',
      'Cadena de suministro de MCP', '3. Alerta a la persona responsable'].forEach((titulo) => {
      expect(within(gobernanza).getByRole('heading', { name: titulo })).toBeInTheDocument();
    });

    await user.click(screen.getByRole('tab', { name: /Equipo/ }));
    const nombres = screen.getAllByRole('listitem').map((item) => item.textContent);
    expect(nombres).toEqual(['Allam Fernandez', 'Gilberth Monge', 'Yuvania Castillo']);
  });

  it('no mantiene secciones antiguas de la Ayuda', () => {
    render(<MemoryRouter><AyudaComponent /></MemoryRouter>);
    expect(screen.queryByText(/Edición mediante Accordion/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Preguntas Frecuentes/)).not.toBeInTheDocument();
  });
});
