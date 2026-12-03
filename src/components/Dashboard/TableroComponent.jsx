import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { TituloPaginaComponent } from '../Comun/TituloPaginaComponent';
import { EVENTO_SINCRONIZADO, getStoredStories } from '../../utils/storage';
import { PlusCircle, CheckCircle2, Clock, HelpCircle, ShieldAlert } from 'lucide-react';
import { TarjetaComponent } from '../Comun/TarjetaComponent';
import { UltimasHistoriasComponent } from './UltimasHistoriasComponent';
import { usePendientes } from '../../hooks/usePendientes';
import { EstadoVacioComponent } from '../Comun/EstadoVacioComponent';
import { useSesion } from '../Sesion/SesionContext';
import { ACCION } from '../../config/acciones';

export const TableroComponent = () => {
  const navigate = useNavigate();
  const [stories, setStories] = useState([]);
  const { por_decidir: porDecidir } = usePendientes();
  const { puede, usuario, seguridad } = useSesion();
  // Sin ningún rol no hay nada que mostrar: se explica qué hacer en vez de un panel vacío.
  const sinRol = Boolean(seguridad && usuario && (usuario.acciones ?? []).length === 0);
  const puedeVer = puede(ACCION.HISTORIA_VER);

  useEffect(() => {
    const refrescar = () => setStories(getStoredStories());
    refrescar();
    window.addEventListener(EVENTO_SINCRONIZADO, refrescar);
    return () => window.removeEventListener(EVENTO_SINCRONIZADO, refrescar);
  }, []);

  const reviewedCount = stories.filter(s => s.status === 'revisada' || s.status === 'aprobada').length;
  const inAnalysisCount = stories.filter(s => s.status === 'en_analisis' || s.status === 'borrador').length;
  const pendingCount = stories.filter(s => s.status === 'pendiente_de_informacion').length;

  const titulo = (
    <TituloPaginaComponent
      title="Panel de Historias de Usuario"
      description="Seguimiento de las historias del equipo, de la minuta a la aprobación."
    />
  );

  if (sinRol) {
    return (
      <div>
        {titulo}
        <EstadoVacioComponent
          icon={ShieldAlert}
          title="Su usuario todavía no tiene un rol"
          description="Pida a una persona administradora que le asigne uno en Seguridad › Usuarios. Mientras tanto, puede consultar la Ayuda."
        />
      </div>
    );
  }

  return (
    <div>
      {titulo}

      {porDecidir.length > 0 && (
        <section className="tablero-pendiente" aria-label="Espera su decisión">
          <span className="pendientes__punto" aria-hidden="true" />
          <p>
            <strong>{porDecidir.length === 1 ? '1 historia espera su decisión' : `${porDecidir.length} historias esperan su decisión`}</strong>
            {porDecidir.length === 1 ? ` · ${porDecidir[0].titulo}` : ''}
          </p>
          <button type="button" className="btn btn--secondary btn--sm" onClick={() => navigate('/notificaciones')}>Ver notificaciones</button>
        </section>
      )}

      {/* Bienvenida sobria: superficie, borde fino y una sola acción principal (marca Ciruela corporativa). */}
      <section className="tablero-bienvenida" aria-labelledby="tablero-bienvenida-titulo">
        <div>
          <h2 id="tablero-bienvenida-titulo" className="tablero-bienvenida__titulo">
            Historias de usuario claras y aprobadas antes del desarrollo
          </h2>
          <p className="tablero-bienvenida__texto">
            Cree una historia a partir de una minuta o un requerimiento.
          </p>
        </div>
        {puede(ACCION.HISTORIA_CREAR) && (
          <button type="button" className="btn btn--primary" onClick={() => navigate('/historias/nueva')}>
            <PlusCircle size={18} />
            Nueva historia
          </button>
        )}
      </section>

      {puedeVer && (<>
      <div className="grid-3">
        <TarjetaComponent title="Aprobadas">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginTop: '0.5rem' }}>
            <div style={{ width: '40px', height: '40px', borderRadius: '50%', backgroundColor: 'var(--color-success-light)', color: 'var(--color-success-text)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <CheckCircle2 size={22} />
            </div>
            <span style={{ fontSize: '1.75rem', fontWeight: '600', letterSpacing: '-0.02em', color: 'var(--color-text-primary)' }}>{reviewedCount}</span>
          </div>
        </TarjetaComponent>

        <TarjetaComponent title="En análisis">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginTop: '0.5rem' }}>
            <div style={{ width: '40px', height: '40px', borderRadius: '50%', backgroundColor: 'var(--color-secondary-light)', color: 'var(--color-secondary-text)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <Clock size={22} />
            </div>
            <span style={{ fontSize: '1.75rem', fontWeight: '600', letterSpacing: '-0.02em', color: 'var(--color-text-primary)' }}>{inAnalysisCount}</span>
          </div>
        </TarjetaComponent>

        <TarjetaComponent title="Pendientes de respuesta de Negocio">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginTop: '0.5rem' }}>
            <div style={{ width: '40px', height: '40px', borderRadius: '50%', backgroundColor: 'var(--color-warning-light)', color: 'var(--color-warning-text)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <HelpCircle size={22} />
            </div>
            <span style={{ fontSize: '1.75rem', fontWeight: '600', letterSpacing: '-0.02em', color: 'var(--color-text-primary)' }}>{pendingCount}</span>
          </div>
        </TarjetaComponent>
      </div>

      <div style={{ marginTop: '1.5rem' }}>
        <UltimasHistoriasComponent stories={stories} onVer={(id) => navigate(`/historias/${id}`)} onVerTodas={() => navigate('/historias')} />
      </div>
      </>)}
    </div>
  );
};
