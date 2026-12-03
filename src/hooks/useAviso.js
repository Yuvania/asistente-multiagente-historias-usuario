import { useState } from 'react';
import { useLocation } from 'react-router-dom';

// Aviso de éxito de un listado: el que trae la navegación (por ejemplo, «Cambios guardados» al volver de Editar)
// o el que pone la propia pantalla después de una acción.
export const useAviso = () => {
  const ubicacion = useLocation();
  return useState(ubicacion.state?.aviso ?? '');
};
