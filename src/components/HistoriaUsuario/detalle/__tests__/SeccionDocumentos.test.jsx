import React from 'react';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { SeccionDocumentosComponent } from '../SeccionDocumentosComponent';
import { documentosApi } from '../../../../services/documentosApi';
import { estadoVisible, formatoTamano, validarAdenda, validarArchivo } from '../../../../utils/documentosHu';

const HISTORIA = { id: 'h-1', number: 'HU-POL-RES-001', title: 'Fecha de vencimiento ficticia', status: 'aprobada', revision: 2 };
const LISTA_BASE = {
  documentos: [], resumen: { firmada: false, firmada_en: null, adendas: 0 }, almacenamiento_configurado: true,
  tamano_maximo_mb: 10, formatos: [], categorias_leccion: ['Reglas de negocio', 'Datos requeridos'],
};
const FIRMADA = {
  id: 'd-1', tipo: 'firmada', revision: 2, nombre: 'HU firmada.pdf', formato: 'PDF', extension: '.pdf', tamano: 2048,
  motivo: null, leccion: null, subido_por: 'Product Owner de prueba', subido_en: '2030-01-02T10:00:00Z',
};
const archivo = (nombre, contenido = 'x') => new File([contenido], nombre);

describe('Documentos de la HU', () => {
  beforeEach(() => {
    vi.mocked(documentosApi.listar).mockResolvedValue(LISTA_BASE);
    vi.mocked(documentosApi.subir).mockClear();
  });

  it('un solo «Adjuntar documento»: se elige el tipo y la HU firmada se adjunta', async () => {
    const usuario = userEvent.setup();
    render(<SeccionDocumentosComponent story={HISTORIA} editable />);
    // La HU generada (Word o PDF de la revisión vigente) siempre se puede descargar.
    const tabla = await screen.findByRole('table', { name: 'Documentos de la HU' });
    expect(within(tabla).getByText('HU generada')).toBeInTheDocument();
    expect(within(tabla).getByText('Rev. 2')).toBeInTheDocument();
    expect(screen.queryByText(/falta la HU firmada/)).not.toBeInTheDocument();

    await usuario.click(await screen.findByRole('button', { name: 'Adjuntar documento' }));
    const formulario = screen.getByRole('dialog', { name: 'Adjuntar documento' });
    await usuario.click(within(formulario).getByRole('button', { name: 'Adjuntar' }));
    expect(within(formulario).getByText('Elija el tipo de documento.')).toBeInTheDocument();
    expect(within(formulario).getByText('Elija un archivo.')).toBeInTheDocument();
    expect(documentosApi.subir).not.toHaveBeenCalled();

    await usuario.selectOptions(within(formulario).getByLabelText(/Tipo de documento/), 'firmada');
    await usuario.upload(within(formulario).getByLabelText(/Archivo/), archivo('HU firmada.pdf'));
    await usuario.click(within(formulario).getByRole('button', { name: 'Adjuntar' }));
    expect(documentosApi.subir).toHaveBeenCalledWith('h-1', expect.objectContaining({ tipo: 'firmada' }));
    expect(await screen.findByText(/la HU quedó firmada/)).toBeInTheDocument();
  });

  it('«Otro» lleva una descripción opcional y se ve en la tabla con su tipo', async () => {
    const usuario = userEvent.setup();
    const MINUTA = { ...FIRMADA, id: 'd-2', tipo: 'otro', nombre: 'Minuta.pdf', motivo: 'Minuta con Negocio' };
    vi.mocked(documentosApi.listar).mockResolvedValue({ ...LISTA_BASE, documentos: [MINUTA] });
    render(<SeccionDocumentosComponent story={{ ...HISTORIA, status: 'borrador' }} editable />);
    const tabla = await screen.findByRole('table', { name: 'Documentos de la HU' });
    expect(within(tabla).getByText('Otro')).toBeInTheDocument();
    expect(within(tabla).getByText('Minuta con Negocio')).toBeInTheDocument();

    await usuario.click(screen.getByRole('button', { name: 'Adjuntar documento' }));
    const formulario = screen.getByRole('dialog', { name: 'Adjuntar documento' });
    await usuario.selectOptions(within(formulario).getByLabelText(/Tipo de documento/), 'otro');
    await usuario.upload(within(formulario).getByLabelText(/Archivo/), archivo('Correo.pdf'));
    await usuario.type(within(formulario).getByLabelText(/Descripción/), 'Correo de Negocio');
    await usuario.click(within(formulario).getByRole('button', { name: 'Adjuntar' }));
    expect(documentosApi.subir).toHaveBeenCalledWith('h-1', expect.objectContaining({ tipo: 'otro', descripcion: 'Correo de Negocio' }));
  });

  it('la adenda pide la lección obligatoria', async () => {
    const usuario = userEvent.setup();
    vi.mocked(documentosApi.listar).mockResolvedValue({
      ...LISTA_BASE, documentos: [FIRMADA], resumen: { firmada: true, firmada_en: '2030-01-02T10:00:00Z', adendas: 0 },
    });
    render(<SeccionDocumentosComponent story={{ ...HISTORIA, documentos: { firmada: true } }} editable />);
    expect(await screen.findByText('HU firmada.pdf')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Crear HU nueva' })).not.toBeInTheDocument();

    await usuario.click(screen.getByRole('button', { name: 'Adjuntar documento' }));
    const formulario = screen.getByRole('dialog', { name: 'Adjuntar documento' });
    await usuario.selectOptions(within(formulario).getByLabelText(/Tipo de documento/), 'adenda');
    await usuario.upload(within(formulario).getByLabelText(/Archivo/), archivo('Adenda.docx'));
    await usuario.type(within(formulario).getByLabelText(/Qué cambia/), 'Se corrige el nombre de la pantalla.');
    await usuario.click(within(formulario).getByRole('button', { name: 'Adjuntar' }));
    expect(within(formulario).getByText(/lección aprendida es obligatoria/)).toBeInTheDocument();
    expect(documentosApi.subir).not.toHaveBeenCalled();

    await usuario.selectOptions(within(formulario).getByLabelText(/Categoría/), 'Datos requeridos');
    await usuario.type(within(formulario).getByLabelText(/Lección aprendida/), 'Confirmar el nombre exacto de cada pantalla.');
    await usuario.click(within(formulario).getByRole('button', { name: 'Adjuntar' }));
    expect(documentosApi.subir).toHaveBeenCalledWith('h-1', expect.objectContaining({
      tipo: 'adenda', categoria: 'Datos requeridos', leccion: 'Confirmar el nombre exacto de cada pantalla.',
    }));
  });

  it('en Ver solo se consulta: descarga, pero no adjunta ni elimina', async () => {
    const usuario = userEvent.setup();
    vi.mocked(documentosApi.listar).mockResolvedValue({ ...LISTA_BASE, documentos: [FIRMADA], resumen: { firmada: true, adendas: 0 } });
    render(<SeccionDocumentosComponent story={HISTORIA} />);
    await usuario.click(await screen.findByRole('button', { name: 'Descargar HU firmada.pdf' }));
    expect(documentosApi.descargar).toHaveBeenCalledWith('h-1', FIRMADA);
    expect(screen.queryByRole('button', { name: 'Adjuntar documento' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Eliminar HU firmada.pdf' })).not.toBeInTheDocument();
  });

  it('sin almacenamiento configurado lo explica y no ofrece adjuntar', async () => {
    vi.mocked(documentosApi.listar).mockResolvedValue({ ...LISTA_BASE, almacenamiento_configurado: false });
    render(<SeccionDocumentosComponent story={HISTORIA} editable />);
    expect(await screen.findByText('No se pueden adjuntar documentos')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Adjuntar documento' })).not.toBeInTheDocument();
  });
});

describe('reglas de los documentos en pantalla', () => {
  it('solo PDF, Word y Excel, sin macros y hasta el máximo', () => {
    expect(validarArchivo(archivo('HU.pdf'))).toBe('');
    expect(validarArchivo(archivo('Datos.XLSX'))).toBe('');
    expect(validarArchivo(archivo('HU.docm'))).toMatch(/macros/);
    expect(validarArchivo(archivo('HU.doc'))).toMatch(/antiguo/);
    expect(validarArchivo(archivo('foto.png'))).toMatch(/Solo se aceptan/);
    expect(validarArchivo(archivo('HU.pdf', 'x'.repeat(2 * 1024 * 1024)), 1)).toMatch(/más de 1 MB/);
  });

  it('la adenda exige qué cambia, la lección y su categoría', () => {
    expect(Object.keys(validarAdenda({}))).toEqual(['motivo', 'leccion', 'categoria']);
    expect(validarAdenda({ motivo: 'Cambio de nombre.', leccion: 'Confirmar nombres antes.', categoria: 'Validaciones' })).toEqual({});
  });

  it('el estado visible es «firmada» cuando la HU tiene su documento firmado', () => {
    expect(estadoVisible({ status: 'aprobada' })).toBe('aprobada');
    expect(estadoVisible({ status: 'aprobada', documentos: { firmada: true } })).toBe('firmada');
    expect(formatoTamano(2048)).toBe('2 KB');
    expect(formatoTamano(1.5 * 1024 * 1024)).toBe('1,5 MB');
  });
});
