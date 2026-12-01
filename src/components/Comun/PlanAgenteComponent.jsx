import { rotuloHerramienta } from '../../data/rotulosPregunta';

/**
 * Muestra cómo trabajó un agente: qué decidió consultar en cada ronda, por qué,
 * y si pidió criterio al Asesor Técnico. Solo describe el plan; no muestra resultados.
 */
export function PlanAgenteComponent({ plan = [], titulo = 'Cómo trabajó el agente', className = '' }) {
  if (!Array.isArray(plan) || plan.length === 0) return null;
  return (
    <details className={`desplegable plan-agente ${className}`.trim()}>
      <summary>{titulo}</summary>
      <div className="desplegable__cuerpo">
        {plan.map((paso) => (
          <div key={paso.ronda} className="plan-agente__ronda">
            <p>
              <strong>Ronda {paso.ronda}</strong>
              {paso.origen === 'predeterminado' ? ' (consulta completa del sistema)' : ''}
              {paso.razonamiento ? `: ${paso.razonamiento}` : ''}
            </p>
            {paso.consultas.length > 0 ? (
              <ul aria-label={`Consultas de la ronda ${paso.ronda}`}>
                {paso.consultas.map((item, indice) => (
                  <li key={`${item.herramienta}-${indice}`}>
                    {rotuloHerramienta(item.herramienta)}: «{item.consulta}»
                  </li>
                ))}
              </ul>
            ) : (
              <p>No consideró necesario consultar más fuentes.</p>
            )}
            {paso.asesor_consultado && <p>Consultó al Asesor Técnico.</p>}
          </div>
        ))}
      </div>
    </details>
  );
}

export default PlanAgenteComponent;
